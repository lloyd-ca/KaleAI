# voice.py - Kale's voice (Piper text-to-speech, runs offline on this laptop).
import queue
import random
import re
import threading

import numpy as np

import settings

_voice = None
_speaker = threading.Lock()   # one thing speaking at a time
_fillers = []                 # "hmm, one sec" clips, made once at startup
FILLER_LINES = ["Hmm, one sec.", "Let me have a look.", "Right, give me a second."]


def load() -> bool:
    """Loads the voice once at startup. Returns False if it isn't downloaded."""
    global _voice
    path = settings.MODELS_DIR / f"{settings.VOICE_NAME}.onnx"
    if not path.exists():
        print(f"[voice] {path.name} not found - run setup.sh. Kale will type instead.")
        return False
    from piper_tts import PiperVoice
    _voice = PiperVoice.load(path)
    _make_fillers()
    return True


def _make_fillers():
    """Makes the 'thinking' clips in advance, so they play instantly."""
    from piper_tts import SynthesisConfig
    config = SynthesisConfig(length_scale=settings.VOICE_SPEED)
    _fillers.clear()
    for line in FILLER_LINES:
        chunks = list(_voice.synthesize(line, syn_config=config))
        _fillers.append((np.concatenate([c.audio_int16_array for c in chunks]), chunks[0].sample_rate))


def filler() -> None:
    """Says a quick 'hmm, one sec' while the brain is still thinking."""
    if _fillers:
        samples, rate = random.choice(_fillers)
        with _speaker:
            _play(samples, rate)


def prepare(text: str) -> str:
    """Fixes words Piper would say wrong, and strips anything that isn't speech."""
    text = re.sub(r"\bMk ?(\d+)\b", r"Mark \1", text)       # Mk1 -> Mark 1
    text = re.sub(r"\bKaleAI\b", "Kale A.I.", text)
    text = re.sub(r"https?://\S+", "that link", text)
    text = re.sub(r"[*_#`>\[\]]", "", text)                   # markdown symbols
    return re.sub(r"\s+", " ", text).strip()


def _play(samples: np.ndarray, sample_rate: int) -> None:
    import sounddevice as sd
    sd.play(samples, sample_rate)
    sd.wait()


def speak(text: str, on_first_audio=None) -> None:
    """Says the text out loud. Sentence 1 starts playing while sentence 2 is
    still being made, so long answers start sooner."""
    text = prepare(text)
    if _voice is None or not text:
        return
    from piper_tts import SynthesisConfig
    config = SynthesisConfig(length_scale=settings.VOICE_SPEED)
    sentences = queue.Queue()

    def make_audio():
        try:
            for chunk in _voice.synthesize(text, syn_config=config):
                sentences.put(chunk)
        finally:
            sentences.put(None)  # "that's everything"

    threading.Thread(target=make_audio, daemon=True).start()
    with _speaker:
        while (chunk := sentences.get()) is not None:
            if on_first_audio:
                on_first_audio()  # used to time how fast Kale answers
                on_first_audio = None
            _play(chunk.audio_int16_array, chunk.sample_rate)


def chime() -> None:
    """A quick two-note 'I'm listening' sound, so you know Kale heard you."""
    if not settings.ACK_SOUND:
        return
    rate = 22050
    notes = []
    for freq in (880, 1320):
        t = np.arange(int(rate * 0.07)) / rate
        fade = np.minimum(1, np.minimum(t, t[::-1]) * 200)  # no clicks at the edges
        notes.append(0.25 * np.sin(2 * np.pi * freq * t) * fade)
    samples = (np.concatenate(notes) * 32767).astype(np.int16)
    try:
        _play(samples, rate)
    except Exception:
        pass  # no speaker shouldn't stop Kale listening
