# ears.py - Kale's ears: the microphone, and Whisper turning speech into text.
#
# The mic is read in 80 ms "blocks" (1280 samples at 16 kHz). Everything else
# (clap detector, wake word, recording what you say) works on those blocks.
import collections
import queue
import re

import numpy as np

import settings


def level(block: np.ndarray) -> float:
    """How loud a block is, from 0 (silent) to 1 (as loud as it gets)."""
    samples = block.astype(np.float32) / 32768
    return float(np.sqrt(np.mean(samples ** 2)))


class Mic:
    """Streams blocks of 16 kHz audio from the microphone into a queue."""

    def __init__(self):
        import sounddevice as sd
        self.blocks = queue.Queue()
        try:
            sd.check_input_settings(device=settings.MIC_DEVICE, samplerate=settings.SAMPLE_RATE,
                                    channels=1, dtype="int16")
            self.rate = settings.SAMPLE_RATE
        except Exception:
            # Some mics can't do 16 kHz: record at their own rate and convert.
            self.rate = int(sd.query_devices(settings.MIC_DEVICE, "input")["default_samplerate"])
        self.stream = sd.InputStream(
            device=settings.MIC_DEVICE, samplerate=self.rate, channels=1, dtype="int16",
            blocksize=int(settings.BLOCK * self.rate / settings.SAMPLE_RATE),
            callback=self._new_audio,
        )

    def _new_audio(self, indata, frames, time_info, status):
        block = indata[:, 0].copy()
        if self.rate != settings.SAMPLE_RATE:
            from math import gcd
            from scipy.signal import resample_poly
            g = gcd(settings.SAMPLE_RATE, self.rate)
            block = resample_poly(block.astype(np.float32), settings.SAMPLE_RATE // g, self.rate // g)
            block = np.clip(block, -32768, 32767).astype(np.int16)[: settings.BLOCK]
        self.blocks.put(block)

    def start(self):
        self.stream.start()

    def stop(self):
        self.stream.stop()

    def read(self, timeout: float = 1.0):
        try:
            return self.blocks.get(timeout=timeout)
        except queue.Empty:
            return None

    def flush(self):
        """Throws away audio waiting in the queue (e.g. Kale hearing itself talk)."""
        while not self.blocks.empty():
            try:
                self.blocks.get_nowait()
            except queue.Empty:
                break


def measure_room(mic, seconds: float = 1.0) -> float:
    """Listens to the room for a second and returns the loudness that counts as speech."""
    levels = []
    for _ in range(int(seconds * settings.SAMPLE_RATE / settings.BLOCK)):
        block = mic.read()
        if block is not None:
            levels.append(level(block))
    room = float(np.median(levels)) if levels else 0.0
    return max(room * settings.NOISE_MULTIPLIER, settings.MIN_SPEECH_LEVEL)


class SpeechDetector:
    """Silero VAD, a tiny AI that answers "is someone TALKING in this 80 ms?".
    Much better than loudness: a fan, hiss, music or a mic turned up too high
    are loud but aren't speech. Comes with faster-whisper, ~0.3 ms per check."""

    def __init__(self):
        from faster_whisper.vad import get_vad_model
        self.model = get_vad_model()
        self.padding = np.zeros(256, np.float32)  # the model wants multiples of 512 samples

    def __call__(self, block: np.ndarray) -> bool:
        audio = np.concatenate([block.astype(np.float32) / 32768, self.padding])
        return float(self.model(audio).max()) >= settings.SPEECH_CONFIDENCE


def record_until_silence(mic, threshold: float, before=(), wait_for_speech: float = 5.0,
                         is_speech=None, patience: float = None):
    """Records until you stop talking. `before` is audio from just before the
    trigger (the dashcam buffer). `is_speech` is a SpeechDetector (falls back to
    loudness without one). Returns float audio, or None if nobody spoke."""
    if is_speech is None:
        is_speech = lambda block: level(block) > threshold  # noqa: E731
    blocks_per_second = settings.SAMPLE_RATE / settings.BLOCK
    quiet_needed = int((patience or settings.SILENCE_TO_STOP) * blocks_per_second)
    recorded = list(before)
    # Speech anywhere in the audio from before the trigger counts ("yo Kale" then a pause)
    spoken = [i for i, b in enumerate(recorded) if is_speech(b)]   # which blocks had speech in
    started = bool(spoken)
    quiet = 0
    waited = 0
    while len(recorded) < settings.MAX_RECORD_SECONDS * blocks_per_second + len(before):
        block = mic.read()
        if block is None:
            break  # mic stopped
        recorded.append(block)
        if is_speech(block):
            started, quiet = True, 0
            spoken.append(len(recorded) - 1)
        elif started:
            quiet += 1
            if quiet >= quiet_needed:
                break
        else:
            waited += 1
            if waited > wait_for_speech * blocks_per_second:
                return None
    if not started:
        return None
    # Cut the silence off both ends (keeping pauses in the middle): Whisper gets
    # less to chew through, and long silences are where it imagines words.
    first, last = max(0, spoken[0] - 3), min(len(recorded), spoken[-1] + 4)
    return np.concatenate(recorded[first:last]).astype(np.float32) / 32768


class DashCam:
    """Always keeps the last few seconds of audio, so words said just before
    a trigger aren't lost ("wait, Kale, ...")."""

    def __init__(self, seconds: float = settings.BUFFER_SECONDS):
        self.blocks = collections.deque(maxlen=int(seconds * settings.SAMPLE_RATE / settings.BLOCK))

    def add(self, block):
        self.blocks.append(block)

    def take(self) -> list:
        saved = list(self.blocks)
        self.blocks.clear()
        return saved


class Transcriber:
    """Whisper, loaded once. Turns audio into text, offline."""

    def __init__(self):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8", cpu_threads=2)
        # Primes Whisper to expect Kale's name. Tested against 69 recordings: this
        # exact hint heard every "Yo Kale" / "Wait Kale" without inventing it in
        # normal chat. ("Hey Kale" in the hint made "Hey, how are you" -> "Hey Kale".)
        self.hint = "Kale. Yo Kale!"

    def __call__(self, audio) -> str:
        # Kale already cut out the silence, so Whisper's own filter is off, and so
        # is timestamp mode: both were dropping words said after a pause
        # ("what time ... is it?" came out as just "what time?").
        segments, _ = self.model.transcribe(
            audio, language="en", beam_size=1, vad_filter=False, without_timestamps=True,
            initial_prompt=self.hint,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        # Whisper sometimes "hears" these in pure noise. Treat them as nothing.
        if text.lower().strip(" .!") in ("thank you", "thanks for watching", "you", "bye"):
            return ""
        # When it can't make anything out, it sometimes repeats the hint back
        # ("Kale. Yo Kale!"). Nobody really says just that.
        words = re.findall(r"[a-z]+", text.lower())
        if len(words) >= 3 and set(words) <= set(re.findall(r"[a-z]+", self.hint.lower())):
            return ""
        return text
