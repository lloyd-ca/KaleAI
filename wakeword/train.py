# train.py - trains Kale's wake word model and exports it as kale.onnx.
#
# Input: 16 frames x 96 numbers = 1.28 s of openWakeWord sound features.
# Model: a small neural network (1536 -> 64 -> 64 -> 1), written in plain numpy.
# Negatives: sound-alikes ("Kyle", "Gail", "scale"), everyday speech, and a
# slice of the ACAV100M dataset (2,000 hours of real-world audio features).
# Scored on voices it never trained on, and on 10.7 hours of real audio to
# count false alarms per hour.
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
CLIPS, NEG = HERE / "clips", HERE / "neg"
rng = np.random.default_rng(0)


def embed(name):
    """Clips (N, 32000) int16 -> features (N, 16, 96), cached."""
    cache = CLIPS / f"{name}_features.npy"
    if cache.exists():
        return np.load(cache)
    from openwakeword.utils import AudioFeatures
    clips = np.load(CLIPS / f"{name}.npy")
    feats = AudioFeatures(inference_framework="onnx").embed_clips(clips, batch_size=128)[:, -16:, :]
    np.save(cache, feats.astype(np.float32))
    return feats.astype(np.float32)


def acav_parts():
    """The downloaded pieces of ACAV100M (real-world audio features), read from
    disk as needed rather than loaded into memory (they're ~3 GB)."""
    parts = []
    path = NEG / "acav_part.npy"
    with open(path, "rb") as f:
        f.read(8)
        offset = 10 + int.from_bytes(f.read(2), "little")
    rows = (path.stat().st_size - offset) // (16 * 96 * 2)
    parts.append(np.memmap(path, dtype=np.float16, mode="r", offset=offset, shape=(rows, 16, 96)))
    for extra in sorted(NEG.glob("acav_rows_*.f16")):
        rows = extra.stat().st_size // (16 * 96 * 2)
        parts.append(np.memmap(extra, dtype=np.float16, mode="r", shape=(rows, 16, 96)))
    return parts


class Pool:
    """Random batches from several memory-mapped arrays as if they were one."""

    def __init__(self, parts):
        self.parts = parts
        self.sizes = np.cumsum([0] + [len(p) for p in parts])

    def __len__(self):
        return int(self.sizes[-1])

    def take(self, idx):
        idx = np.sort(idx)
        out = []
        for i, p in enumerate(self.parts):
            mine = idx[(idx >= self.sizes[i]) & (idx < self.sizes[i + 1])] - self.sizes[i]
            if len(mine):
                out.append(np.asarray(p[mine], dtype=np.float32))
        return np.concatenate(out)

    def sample(self, n):
        return self.take(rng.integers(0, len(self), n))


def hardest(params, pool, keep=40_000, chunk=50_000):
    """Scores every real-world window and keeps the ones the model finds most Kale-like."""
    scores = np.concatenate([predict(params, pool.take(np.arange(i, min(i + chunk, len(pool)))))
                             for i in range(0, len(pool), chunk)])
    top = np.argsort(scores)[-keep:]
    print(f"  mined {keep} hardest of {len(pool)}: scores {scores[top].min():.3f}-{scores[top].max():.3f}", flush=True)
    return pool.take(top)


# --- the model -----------------------------------------------------------------

def init(sizes):
    # trained in 64-bit numbers: 32-bit ones hit a slow mode once the errors get tiny
    return [(rng.normal(0, np.sqrt(2 / a), (a, b)), np.zeros(b)) for a, b in zip(sizes[:-1], sizes[1:])]


def forward(params, x):
    acts = [x.reshape(len(x), -1).astype(params[0][0].dtype)]
    for i, (w, b) in enumerate(params):
        z = acts[-1] @ w + b
        acts.append(np.maximum(z, 0) if i < len(params) - 1 else 1 / (1 + np.exp(-np.clip(z, -30, 30))))
    return acts


def predict(params, x, batch=8192):
    return np.concatenate([forward(params, x[i:i + batch])[-1][:, 0] for i in range(0, len(x), batch)])


def train(params, pos, sources, steps, batch=1024, lr=1e-3):
    """Adam. `sources` = [(negative set, share of each batch)]; positives fill the rest."""
    m = [(np.zeros_like(w), np.zeros_like(b)) for w, b in params]
    v = [(np.zeros_like(w), np.zeros_like(b)) for w, b in params]
    n_pos = batch - sum(int(batch * share) for _, share in sources)
    for step in range(1, steps + 1):
        parts = [pos[rng.integers(0, len(pos), n_pos)]]
        for negs, share in sources:
            n = int(batch * share)
            parts.append(negs.sample(n) if isinstance(negs, Pool) else negs[rng.integers(0, len(negs), n)])
        x = np.concatenate(parts)
        y = np.concatenate([np.ones(n_pos), np.zeros(len(x) - n_pos)])[:, None]
        weight = np.ones_like(y)
        acts = forward(params, x)
        grad = (acts[-1] - y) * weight / len(x)         # d(BCE)/d(logit)
        lr_now = lr * (0.1 if step > steps * 0.75 else 1.0)
        for i in reversed(range(len(params))):
            w, b = params[i]
            gw, gb = acts[i].T @ grad + 1e-4 * w, grad.sum(0)
            if i > 0:
                grad = (grad @ w.T) * (acts[i] > 0)
            for j, (g, p) in enumerate(((gw, w), (gb, b))):
                m[i][j][...] = 0.9 * m[i][j] + 0.1 * g
                v[i][j][...] = 0.999 * v[i][j] + 0.001 * g * g
                mhat, vhat = m[i][j] / (1 - 0.9 ** step), v[i][j] / (1 - 0.999 ** step)
                p -= lr_now * mhat / (np.sqrt(vhat) + 1e-8)
        if step % 1000 == 0:
            import time as _t
            print(f"  ({_t.strftime('%H:%M:%S')})", end="")
            loss = -np.mean(weight * (y * np.log(acts[-1] + 1e-7) + (1 - y) * np.log(1 - acts[-1] + 1e-7)))
            print(f"  step {step}: loss {loss:.4f}", flush=True)
    return params


def false_alarms_per_hour(params, frames, threshold, cooldown=25):
    """Slides the model over 10.7 h of real audio, like Kale does live."""
    windows = np.lib.stride_tricks.sliding_window_view(frames, (16, 96))[:, 0]
    scores = predict(params, windows)
    count = 0
    hits = np.where(scores >= threshold)[0]
    last = -10 ** 9
    for h in hits:
        if h - last > cooldown:
            count += 1
            last = h
    hours = len(frames) * 0.08 / 3600
    return count / hours, scores


def export(params, path):
    import onnx
    from onnx import TensorProto, helper, numpy_helper
    nodes = [helper.make_node("Reshape", ["input", "shape"], ["h0"])]
    inits = [numpy_helper.from_array(np.array([-1, 16 * 96], np.int64), "shape")]
    for i, (w, b) in enumerate(params):
        inits += [numpy_helper.from_array(w.astype(np.float32), f"w{i}"),
                  numpy_helper.from_array(b.astype(np.float32), f"b{i}")]
        out = f"z{i}"
        nodes.append(helper.make_node("Gemm", [f"h{i}", f"w{i}", f"b{i}"], [out]))
        last = i == len(params) - 1
        nodes.append(helper.make_node("Sigmoid" if last else "Relu", [out], ["output" if last else f"h{i + 1}"]))
    graph = helper.make_graph(
        nodes, "kale_wakeword",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, ["batch", 16, 96])],
        [helper.make_tensor_value_info("output", TensorProto.FLOAT, ["batch", 1])], inits)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)], producer_name="kale")
    model.ir_version = 8
    onnx.checker.check_model(model)
    onnx.save(model, path)


if __name__ == "__main__":
    print("features...", flush=True)
    pos, alike, speech = embed("train_pos"), embed("train_alike"), embed("train_speech")
    acav = Pool([np.array(p) for p in acav_parts()])  # into memory (~3 GB) so training is fast
    t_pos, t_alike, t_speech = embed("test_pos"), embed("test_alike"), embed("test_speech")
    validation = np.load(NEG / "validation.npy").astype(np.float32)
    print(f"train: {len(pos)} Kale, {len(alike)} sound-alikes, {len(speech)} speech, {len(acav)} real-world | "
          f"test: {len(t_pos)} Kale from unseen voices", flush=True)

    params = init([16 * 96, 128, 64, 1])
    print("round 1", flush=True)
    params = train(params, pos, [(alike, 0.15), (speech, 0.10), (acav, 0.50)], steps=6000)
    np.save(HERE / "params_round1.npy", np.array(params, dtype=object), allow_pickle=True)
    for rnd in (2, 3):  # hard negative mining: learn from what fooled it
        print(f"round {rnd}", flush=True)
        hard = hardest(params, acav)
        params = train(params, pos, [(alike, 0.15), (speech, 0.05), (hard, 0.25), (acav, 0.35)], steps=3000, lr=5e-4)
        np.save(HERE / f"params_round{rnd}.npy", np.array(params, dtype=object), allow_pickle=True)

    test_scores = {"pos": predict(params, t_pos), "alike": predict(params, t_alike), "speech": predict(params, t_speech)}
    voices = np.array(json.load(open(CLIPS / "test_voices.json"))["pos"])
    results = []
    for th in (0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98):
        fa_hour, _ = false_alarms_per_hour(params, validation, th)
        row = {"threshold": th, "recall": float((test_scores["pos"] >= th).mean()),
               "soundalike_false": float((test_scores["alike"] >= th).mean()),
               "speech_false": float((test_scores["speech"] >= th).mean()), "false_per_hour": fa_hour}
        results.append(row)
        print(f"threshold {th}: hears Kale {row['recall']:.1%} | fooled by sound-alikes {row['soundalike_false']:.1%}"
              f" | by other speech {row['speech_false']:.1%} | false alarms {fa_hour:.2f}/hour", flush=True)
    best = max((r for r in results if r["false_per_hour"] <= 0.5 and r["soundalike_false"] <= 0.05),
               key=lambda r: r["recall"], default=results[-1])
    print(f"\nchosen threshold {best['threshold']} - how often it hears Kale, per unseen voice:")
    for v in sorted(set(voices)):
        hit = (test_scores["pos"][voices == v] >= best["threshold"]).mean()
        print(f"   {v:42} {hit:.1%}  ({(voices == v).sum()} clips)")
    np.save(HERE / "test_pos_scores.npy", test_scores["pos"])
    json.dump(results, open(HERE / "results.json", "w"), indent=1)
    export(params, str(HERE / "kale.onnx"))
    print("saved kale.onnx", flush=True)
