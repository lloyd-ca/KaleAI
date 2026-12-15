# make_clips.py - makes training/test audio for the "Kale" wake word.
# Many synthetic voices (British + American, 1,000+ speakers) say "Kale" phrases
# (positives) and sound-alikes / everyday speech (negatives), then each clip is
# roughed up like a real room: echo, a cheap mic, background noise, random volume.
import json
import random
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

VOICES = Path(__file__).parent / "voices"
OUT = Path(__file__).parent / "clips"
R = 16000
CLIP = 32000  # 2 s -> exactly 16 feature frames

OPENERS = ["yo", "hey", "oi", "wait", "right", "okay", "alright", "so", "ey up", "hiya", "now then", ""]
FOLLOW = ["what time is it", "open firefox", "what have I got tomorrow", "turn it up", "close this tab",
          "play some music", "what's the weather", "remind me about rugby", "skip this song", "what's the date"]
SOUNDALIKES = ["Kyle", "Gail", "Cal", "Carl", "Kay", "okay", "you okay", "call", "cool", "kill", "scale", "pale",
               "sale", "tale", "whale", "fail", "mail", "rail", "male", "cable", "Kate", "cake", "kettle", "Kayla",
               "Yale", "Dale", "Dave", "Kelly", "Caleb", "Cole", "coal", "goal", "school", "keel", "kale's mum",
               "hey Jay", "yo mate", "hey you", "wait a sec", "hey Siri", "okay Google", "Alexa", "kayak", "Kev",
               "quail", "jail", "nail", "hail", "Gale", "Kai", "Keith", "Claire", "clay", "Carol", "hey Cal", "yo Kyle",
               "oi Kev", "wait Kate", "hey Gail", "right Cole", "Kyle's here", "a kale crisp"]
SENTENCES = [l.strip() for l in open(Path(__file__).parent / "sentences.txt") if l.strip()]

# speakers held back for testing (never trained on)
TEST_VOICES = {"en_GB-alan-medium", "en_GB-northern_english_male-medium"}
HELD_OUT = {"en_GB-vctk-medium": set(range(94, 109)), "en_US-libritts_r-medium": set(range(850, 904)),
            "en_GB-aru-medium": {10, 11}, "en_GB-semaine-medium": {3}}


def speakers(name, split):
    info = json.load(open(VOICES / f"{name}.onnx.json"))
    n = info.get("num_speakers", 1)
    if n == 1:
        return [None] if (name in TEST_VOICES) == (split == "test") else []
    held = HELD_OUT.get(name, set())
    pool = [s for s in range(n) if (s in held) == (split == "test")]
    return pool


def roughen(audio, rng):
    """Make clean synthetic speech sound like a real room and a laptop mic."""
    if rng.random() < 0.8:  # room echo
        rt60, drr = rng.uniform(0.15, 0.8), rng.uniform(0, 12)
        t = np.arange(int(rt60 * R)) / R
        rir = rng.normal(0, 1, len(t)) * np.exp(-t * 6.9 / rt60) * 10 ** (-drr / 20)
        rir[0] = 1.0
        audio = fftconvolve(audio, rir)[: len(audio) + int(0.2 * R)]
    lo, hi = rng.uniform(60, 300), rng.uniform(3400, 7500)  # laptop mic
    audio = sosfilt(butter(2, [lo, hi], btype="band", fs=R, output="sos"), audio)
    return audio / (np.abs(audio).max() + 1e-9)


def background(rng, n, negatives_speech=None):
    kind = rng.choice(["white", "pink", "brown", "babble", "quiet"], p=[0.2, 0.25, 0.15, 0.2, 0.2])
    if kind == "babble" and negatives_speech is not None:
        noise = negatives_speech(n)
    elif kind == "quiet":
        noise = rng.normal(0, 1, n)
        return noise / np.abs(noise).max() * 0.003
    else:
        white = rng.normal(0, 1, n)
        if kind == "white":
            noise = white
        else:
            spec = np.fft.rfft(white)
            f = np.arange(len(spec)) + 1
            spec /= np.sqrt(f) if kind == "pink" else f
            noise = np.fft.irfft(spec, n)
    return noise / (np.abs(noise).max() + 1e-9)


def place(speech, rng, end_at, n=CLIP, bg_speech=None):
    """Put speech in a 2 s clip so it ends at sample `end_at`, over background noise."""
    out = np.zeros(n)
    start = end_at - len(speech)
    s0 = max(0, -start)
    out[max(0, start):end_at] = speech[s0:s0 + (end_at - max(0, start))]
    snr = rng.uniform(3, 30)
    noise = background(rng, n, bg_speech)
    sig_rms = np.sqrt(np.mean(speech ** 2)) + 1e-9
    out += noise * sig_rms / (np.sqrt(np.mean(noise ** 2)) + 1e-9) / 10 ** (snr / 20)
    out *= 10 ** (rng.uniform(-24, -1) / 20) / (np.abs(out).max() + 1e-9)
    return (np.clip(out, -1, 1) * 32767).astype(np.int16)


def trim(audio, rel=0.02):
    keep = np.where(np.abs(audio) > rel * np.abs(audio).max())[0]
    return audio[keep[0]: keep[-1] + 1] if len(keep) else audio


_cache = {}


def say(voice_name, speaker, text, rng):
    from piper_tts import PiperVoice, SynthesisConfig
    if voice_name not in _cache:
        _cache[voice_name] = PiperVoice.load(VOICES / f"{voice_name}.onnx")
    v = _cache[voice_name]
    cfg = SynthesisConfig(speaker_id=speaker, length_scale=rng.uniform(0.75, 1.3),
                          noise_scale=rng.uniform(0.4, 1.0), noise_w_scale=rng.uniform(0.5, 1.0))
    chunks = list(v.synthesize(text, syn_config=cfg))
    audio = np.concatenate([c.audio_float_array for c in chunks])
    return trim(resample_poly(audio, R, chunks[0].sample_rate))


def job(args):
    kind, split, voice_name, speaker, seed = args
    rng = np.random.default_rng(seed)
    random.seed(seed)
    bg = lambda n: np.resize(say(voice_name, speaker, random.choice(SENTENCES), rng), n)
    if kind == "pos":
        opener = random.choice(OPENERS)
        text = (f"{opener}, Kale" if opener and rng.random() < 0.4 else f"{opener} Kale").strip(" ,")
        punct = random.choice([",", ".", "?", "!"])
        clean = say(voice_name, speaker, text + punct, rng)
        name = roughen(clean, rng)          # has a bit of room echo after it
        name_end = len(clean)               # where "Kale" itself stops
        speech = name
        if rng.random() < 0.5:  # carries on talking after "Kale"
            more = roughen(say(voice_name, speaker, random.choice(FOLLOW), rng), rng)
            start_more = name_end + int(rng.uniform(0.02, 0.2) * R)
            speech = np.zeros(max(len(name), start_more + len(more)))
            speech[:len(name)] += name
            speech[start_more:start_more + len(more)] += more
        # the window ends 0-0.3 s after "Kale" finishes
        end_at = CLIP - int(rng.uniform(0.0, 0.3) * R)
        cut = name_end + (CLIP - end_at)
        speech = speech[:cut] if cut <= len(speech) else np.concatenate([speech, np.zeros(cut - len(speech))])
        return kind, voice_name, place(speech, rng, CLIP, bg_speech=bg if rng.random() < 0.3 else None)
    if kind == "alike":
        opener = random.choice(OPENERS) if rng.random() < 0.5 else ""
        text = f"{opener} {random.choice(SOUNDALIKES)}".strip() + random.choice([",", ".", "?", "!"])
    else:
        text = random.choice(SENTENCES)
    speech = roughen(say(voice_name, speaker, text, rng), rng)
    end_at = CLIP - int(rng.uniform(0.0, 0.4) * R)
    if len(speech) > end_at and rng.random() < 0.6:  # a random slice of a long sentence
        start = int(rng.integers(0, len(speech) - end_at + 1))
        speech = speech[start:start + end_at]
    return kind, voice_name, place(speech, rng, end_at, bg_speech=bg if rng.random() < 0.3 else None)


def plan(split, counts, seed0):
    voices = sorted(p.stem for p in VOICES.glob("*.onnx"))
    pool = [(v, s) for v in voices for s in speakers(v, split)]
    # share of clips per voice pack (mostly British, so it's used to UK accents)
    share = {"en_GB-vctk-medium": 35, "en_US-libritts_r-medium": 30, "en_GB-aru-medium": 9,
             "en_GB-semaine-medium": 4, "en_GB-northern_english_male-medium": 15, "en_GB-alan-medium": 10}
    slots = {}
    for v, _ in pool:
        slots[v] = slots.get(v, 0) + 1
    weights = np.array([share.get(v, 5.5) / slots[v] for v, _ in pool])
    weights /= weights.sum()
    rng = np.random.default_rng(seed0)
    jobs = []
    for kind, n in counts.items():
        for i in range(n):
            v, s = pool[rng.choice(len(pool), p=weights)]
            jobs.append((kind, split, v, s, seed0 * 1_000_000 + len(jobs)))
    return jobs


if __name__ == "__main__":
    split = sys.argv[1]
    counts = json.loads(sys.argv[2])
    jobs = plan(split, counts, seed0=1 if split == "train" else 2)
    random.Random(0).shuffle(jobs)
    OUT.mkdir(exist_ok=True)
    results = {k: [] for k in counts}
    who = {k: [] for k in counts}
    with Pool(2) as pool:
        for i, (kind, voice_name, clip) in enumerate(pool.imap_unordered(job, jobs, chunksize=20)):
            results[kind].append(clip)
            who[kind].append(voice_name)
            if i % 1000 == 0:
                print(split, i, "/", len(jobs), flush=True)
    for kind, clips in results.items():
        np.save(OUT / f"{split}_{kind}.npy", np.stack(clips))
        print(split, kind, len(clips), flush=True)
    json.dump(who, open(OUT / f"{split}_voices.json", "w"))
