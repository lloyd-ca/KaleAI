# clap.py - spots a double clap in the microphone audio. Pure maths, no AI.
#
# What makes a clap different from talking:
#   1. It's a HISS, not a hum. A clap is noise at every pitch at once, so the
#      sound wave crosses zero constantly. Voices hum at one pitch, so the wave
#      crosses zero far less often. (Measured: claps ~0.4, most speech ~0.06.)
#   2. It jumps up out of nowhere, and dies away quickly (only the room's
#      echo is left after 60 ms; a spoken word is still going).
# Two claps 0.15 s to 0.7 s apart = a double clap.
#
# Run `python clap.py` to watch your mic live and tune CLAP_SENSITIVITY.
import math

import numpy as np

import settings

WINDOW = 160                  # 10 ms of audio at 16 kHz
HISS_MIN = 0.25               # zero-crossing rate a clap must reach
EARLY_CHECK, EARLY_MAX = 6, 0.7   # 60 ms after: below 70% of the peak
LATE_CHECK, LATE_MAX = 13, 0.4    # 130 ms after: below 40% of the peak
MIN_GAP, MAX_GAP = 15, 70     # 0.15 s to 0.7 s between the two claps
COOLDOWN = 150                # 1.5 s before another double clap can count


class ClapDetector:
    def __init__(self, sensitivity: float = settings.CLAP_SENSITIVITY):
        self.sensitivity = sensitivity
        self.background = 0.003   # how loud the room usually is (keeps adjusting)
        self.recent = [0.0, 0.0, 0.0]  # the last 30 ms
        self.t = 0                # which 10 ms window we're on
        self.candidate = None     # a possible clap we're watching
        self.claps = []           # when the confirmed claps happened
        self.last_trigger = -math.inf
        self.last_level = 0.0     # for the live tuning display
        self.last_hiss = 0.0

    def feed(self, block: np.ndarray) -> bool:
        """Give it one block of mic audio. Returns True on a double clap."""
        samples = block.astype(np.float32) / 32768
        windows = samples[: len(samples) // WINDOW * WINDOW].reshape(-1, WINDOW)
        if len(windows) == 0:
            return False
        levels = np.sqrt(np.mean(windows ** 2, axis=1))
        hiss = np.mean(np.diff(np.signbit(windows), axis=1), axis=1)  # zero-crossing rate
        found = False
        for level, h in zip(levels, hiss):
            found |= self._window(float(level), float(h))
            self.t += 1
        self.last_level, self.last_hiss = float(levels.max()), float(hiss[levels.argmax()])
        return found

    def loud_enough(self) -> float:
        return max(0.03, self.background * 10) / self.sensitivity

    def _window(self, level: float, hiss: float) -> bool:
        triggered = False
        if self.candidate is not None:
            c = self.candidate
            age = self.t - c["start"]
            if age <= 1:                                   # the smack itself
                c["peak"] = max(c["peak"], level)
                c["hiss"] = max(c["hiss"], hiss)
            elif age == EARLY_CHECK and level > c["peak"] * EARLY_MAX:
                self.candidate = None                      # still going: a word, not a clap
            elif age == LATE_CHECK:
                if level < c["peak"] * LATE_MAX and c["hiss"] >= HISS_MIN:
                    triggered = self._confirmed(c["start"])
                self.candidate = None
        elif level > self.loud_enough() and level > 4 * max(sum(self.recent) / 3, 1e-4):
            self.candidate = {"start": self.t, "peak": level, "hiss": hiss}
        if level < self.loud_enough():
            self.background = 0.995 * self.background + 0.005 * level
        self.recent = self.recent[1:] + [level]
        return triggered

    def _confirmed(self, when: int) -> bool:
        self.claps = [c for c in self.claps if when - c <= MAX_GAP] + [when]
        if len(self.claps) >= 2:
            gap = self.claps[-1] - self.claps[-2]
            if MIN_GAP <= gap <= MAX_GAP and when - self.last_trigger > COOLDOWN:
                self.last_trigger = when
                self.claps = []
                return True
        return False

    def reset(self):
        self.candidate = None
        self.claps = []


if __name__ == "__main__":
    # Live tuning: clap, talk, type, and watch what Kale sees.
    from ears import Mic

    mic = Mic()
    mic.start()
    detector = ClapDetector()
    print("Listening. Double clap to test, then talk and type. Ctrl+C to stop.")
    print("A clap needs: level above 'needs', and hiss above", HISS_MIN, "\n")
    try:
        while True:
            block = mic.read()
            if block is None:
                continue
            if detector.feed(block):
                print("\n*** DOUBLE CLAP ***\n")
            bar = "#" * min(40, int(detector.last_level * 250))
            print(f"\rlevel {detector.last_level:.3f} (needs {detector.loud_enough():.3f}) "
                  f"hiss {detector.last_hiss:.2f} |{bar:<40}|", end="")
    except KeyboardInterrupt:
        mic.stop()
