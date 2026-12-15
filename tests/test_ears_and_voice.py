# test_ears_and_voice.py - recording, Kale's voice, and a real speak -> hear loop.
#
# The tests marked "models" use the real downloaded voice, Whisper and wake
# word, so they're skipped until setup.sh has been run.
import numpy as np
import pytest

import ears
import settings
import voice
from audio_helpers import FakeMic, silence, talking

VOICE_FILE = settings.MODELS_DIR / f"{settings.VOICE_NAME}.onnx"


def test_records_until_you_stop_talking():
    mic = FakeMic(np.concatenate([silence(0.5), talking(2), silence(3)]))
    audio = ears.record_until_silence(mic, threshold=0.02)
    seconds = len(audio) / 16000
    assert 2.0 < seconds < 3.0  # the talking, with the silence trimmed off both ends


def test_nobody_talks():
    assert ears.record_until_silence(FakeMic(silence(7)), threshold=0.02) is None


def test_dashcam_keeps_only_the_last_few_seconds():
    cam = ears.DashCam(seconds=1)
    for _ in range(40):
        cam.add(np.zeros(1280, np.int16))
    assert len(cam.take()) == 12 and cam.take() == []


def test_mic_converts_48khz_to_16khz():
    mic = ears.Mic.__new__(ears.Mic)  # skip opening real hardware
    mic.rate, mic.blocks = 48000, __import__("queue").Queue()
    mic._new_audio(np.ones((3840, 1), np.int16) * 1000, 3840, None, None)
    assert len(mic.blocks.get()) == 1280


def test_whisper_repeating_its_hint_is_ignored():
    from types import SimpleNamespace
    transcriber = ears.Transcriber.__new__(ears.Transcriber)  # skip loading the real model
    transcriber.hint = "Kale. Yo Kale!"
    for heard, expected in [("Kale. Yo Kale!", ""), ("Thank you.", ""), ("Yo Kale.", "Yo Kale."),
                            ("Kale?", "Kale?"), ("Kale, open the files.", "Kale, open the files.")]:
        segment = SimpleNamespace(text=heard)
        transcriber.model = SimpleNamespace(transcribe=lambda audio, **kw: ([segment], None))
        assert transcriber(np.zeros(16000, np.float32)) == expected


def test_voice_says_mark_not_mk():
    assert voice.prepare("**Kale Mk1** online: https://x.com") == "Kale Mark 1 online: that link"


@pytest.mark.models
def test_real_voice_and_whisper_round_trip(monkeypatch):
    """Kale says a sentence, Whisper listens to it: proves voice and ears both work."""
    if not VOICE_FILE.exists():
        pytest.skip("voice not downloaded")
    from scipy.signal import resample_poly
    played = []
    monkeypatch.setattr(voice, "_play", lambda samples, rate: played.append((samples, rate)))
    voice.load()
    voice.speak("Open Firefox. Then tell me the time.")
    assert len(played) == 2  # one chunk per sentence
    audio = np.concatenate([s for s, _ in played]).astype(np.float32) / 32768
    audio16 = resample_poly(audio, 16000, played[0][1]).astype(np.float32)
    heard = ears.Transcriber()(audio16).lower()
    assert "firefox" in heard and "time" in heard


@pytest.mark.models
def test_real_wake_word(monkeypatch):
    """Kale's own wake word, heard in a voice it was never trained on."""
    if not VOICE_FILE.exists():
        pytest.skip("voice not downloaded")
    from scipy.signal import resample_poly

    from wakeword import WakeWord
    played = []
    monkeypatch.setattr(voice, "_play", lambda samples, rate: played.append((samples, rate)))
    voice.load()

    def fires(sentence):
        played.clear()
        voice.speak(sentence)
        audio = np.concatenate([s for s, _ in played]).astype(np.float32)
        audio = resample_poly(audio, 16000, played[0][1]).astype(np.int16)
        audio = np.concatenate([np.zeros(16000, np.int16), audio, np.zeros(16000, np.int16)])
        wake = WakeWord()
        return any(wake.feed(audio[i:i + 1280]) for i in range(0, len(audio) - 1279, 1280))

    assert fires("Yo Kale, what time is it?")
    assert fires("Hey Kale, open Firefox.")
    assert not fires("The weather's nice today.")
    # (sound-alikes like "Kyle" can trigger it now and then: Whisper's check then keeps Kale quiet)


def _say(text):
    """Kale's own voice saying something, as 16 kHz float audio (for the real-model tests)."""
    from scipy.signal import resample_poly
    played = []
    old = voice._play
    voice._play = lambda samples, rate: played.append((samples, rate))
    try:
        voice.speak(text)
    finally:
        voice._play = old
    audio = np.concatenate([s for s, _ in played]).astype(np.float32) / 32768
    audio = resample_poly(audio, 16000, played[0][1]).astype(np.float32)
    voiced = np.where(np.abs(audio) > 0.02)[0]          # trim Piper's silent start and end
    return audio[voiced[0]: voiced[-1] + 1]


@pytest.mark.models
def test_speech_detector_hears_voices_not_noise():
    if not VOICE_FILE.exists():
        pytest.skip("voice not downloaded")
    voice.load()
    detect = ears.SpeechDetector()
    speech = (_say("What time is it?") * 32767).astype(np.int16)
    blocks = [speech[i:i + 1280] for i in range(0, len(speech) - 1279, 1280)]
    assert sum(detect(b) for b in blocks) >= len(blocks) // 2
    loud_hiss = (np.random.default_rng(0).normal(0, 0.3, 1280 * 20) * 32767).clip(-32768, 32767).astype(np.int16)
    assert not any(detect(loud_hiss[i:i + 1280]) for i in range(0, len(loud_hiss), 1280))


@pytest.mark.models
def test_a_pause_mid_sentence_does_not_cut_you_off():
    """Lloyd's bug: "What time ... [pause] ... is it?" used to stop recording after "What time".
    Checks the recording keeps BOTH parts. (Whether the small Whisper model then
    hears "is it" correctly varies from run to run; base.en is more reliable.)"""
    if not VOICE_FILE.exists():
        pytest.skip("voice not downloaded")
    voice.load()
    detect = ears.SpeechDetector()
    for pause_seconds in (1.0, 1.3):
        first, second = _say("Yo Kale, what time"), _say("is it?")
        pause = np.zeros(int(16000 * pause_seconds), np.float32)
        audio = np.concatenate([silence(0.5), first, pause, second, silence(3)])
        recorded = ears.record_until_silence(FakeMic(audio), threshold=0.02, is_speech=detect)
        # long enough to hold both phrases and the pause between them
        assert len(recorded) >= len(first) + len(pause) + 0.8 * len(second), pause_seconds
        # and the speech detector finds two separate bursts of speech in it
        s = (recorded * 32767).astype(np.int16)
        talking_blocks = "".join("#" if detect(s[i:i + 1280]) else "." for i in range(0, len(s) - 1279, 1280))
        assert len([run for run in talking_blocks.split("........") if "#" in run]) >= 2, talking_blocks
