# audio_helpers.py - fake sounds and a fake microphone for testing, no hardware needed.
import queue

import numpy as np

RATE = 16000
BLOCK = 1280


def silence(seconds, level=0.001, seed=0):
    rng = np.random.default_rng(seed)
    return rng.normal(0, level, int(seconds * RATE))


def clap(peak=0.6, seed=1):
    """A short bang that dies away in ~30 ms, like a real clap."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(0.15 * RATE)) / RATE
    return rng.normal(0, 1, len(t)) * peak * np.exp(-t / 0.012)


def talking(seconds, loudness=0.15, seed=2):
    """Speech-ish noise: loud for a long time, wobbling like syllables."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * RATE)) / RATE
    syllables = 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 4 * t))
    return rng.normal(0, loudness, len(t)) * syllables


def to_blocks(audio):
    samples = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    samples = samples[: len(samples) // BLOCK * BLOCK]
    return list(samples.reshape(-1, BLOCK))


class FakeMic:
    """Plays a prepared list of blocks, then returns None (like a stopped mic)."""

    def __init__(self, audio):
        self.blocks = queue.Queue()
        for block in to_blocks(audio):
            self.blocks.put(block)
        self.flushed = 0

    def read(self, timeout=1.0):
        try:
            return self.blocks.get_nowait()
        except queue.Empty:
            return None

    def flush(self):
        self.flushed += 1
