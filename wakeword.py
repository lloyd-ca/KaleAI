# wakeword.py - listens for "Kale" with Kale's own wake word model.
#
# models/kale.onnx is a small neural network trained (by train_wakeword.py)
# on thousands of synthetic voices saying "yo Kale", "hey Kale", "wait, Kale"...
# It runs on top of openWakeWord's free audio feature models, every 80 ms,
# using about 2 ms of CPU each time. Light enough to leave on all day.
import numpy as np

import settings

MODEL_FILE = settings.PROJECT_DIR / "wakeword" / "kale.onnx"
COOLDOWN_BLOCKS = 25  # ~2 seconds, so one "Kale" doesn't trigger twice
WARMUP_BLOCKS = 12    # ~1 second after starting/resetting, while its scores settle


class WakeWord:
    phrase = "Kale"

    def __init__(self, threshold: float = settings.WAKEWORD_THRESHOLD):
        if not MODEL_FILE.exists():
            raise FileNotFoundError(f"{MODEL_FILE} is missing")
        from openwakeword.model import Model
        self.model = Model(wakeword_models=[str(MODEL_FILE)], inference_framework="onnx")
        self.threshold = threshold
        self.cooldown = WARMUP_BLOCKS
        self.last_score = 0.0  # for the live tuning display

    def feed(self, block: np.ndarray) -> bool:
        """Give it one 80 ms block of mic audio. Returns True when it hears "Kale"."""
        scores = self.model.predict(block)
        self.last_score = float(max(scores.values()))
        if self.cooldown:
            self.cooldown -= 1
            return False
        if self.last_score >= self.threshold:
            self.reset()
            self.cooldown = COOLDOWN_BLOCKS
            return True
        return False

    def reset(self):
        self.model.reset()
        self.cooldown = max(self.cooldown, WARMUP_BLOCKS)


if __name__ == "__main__":
    # Live test: shows how loud the mic is, and how sure the model is it heard "Kale".
    from ears import Mic, level

    mic = Mic()
    mic.start()
    print(f"Mic: {mic.stream.device} at {mic.rate} Hz")
    wake = WakeWord()
    best = 0.0
    print(f"Say \"yo Kale\" or \"hey Kale\". It triggers at {wake.threshold}. Ctrl+C to stop.\n")
    try:
        while True:
            block = mic.read()
            if block is None:
                print("\r(no sound coming from the mic at all)", end="")
                continue
            loud = level(block)
            if wake.feed(block):
                print(f"\n*** KALE *** (score {wake.last_score:.2f})\n")
            best = max(best * 0.98, wake.last_score)
            mic_bar = "#" * min(20, int(loud * 200))
            print(f"\rmic {loud:.3f} |{mic_bar:<20}|  Kale score {wake.last_score:.2f} (recent best {best:.2f})  ", end="")
    except KeyboardInterrupt:
        mic.stop()
