# test_clap.py - the double clap detector, with fake sounds.
import numpy as np
import pytest

from audio_helpers import clap, silence, talking, to_blocks
from clap import ClapDetector


def count_triggers(audio):
    detector = ClapDetector()
    return sum(detector.feed(block) for block in to_blocks(audio))


def test_double_clap_triggers():
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(1)])
    assert count_triggers(audio) == 1


def test_single_clap_does_nothing():
    assert count_triggers(np.concatenate([silence(1), clap(), silence(1.5)])) == 0


def test_claps_too_far_apart_do_nothing():
    audio = np.concatenate([silence(1), clap(), silence(1.2), clap(seed=3), silence(1)])
    assert count_triggers(audio) == 0


def test_talking_does_not_trigger():
    audio = np.concatenate([silence(1), talking(3), silence(0.3), talking(2, seed=5), silence(1)])
    assert count_triggers(audio) == 0


def test_quiet_taps_do_not_trigger():
    # like typing: sharp but quiet clicks
    taps = [np.concatenate([clap(peak=0.03, seed=s), silence(0.1, seed=s)]) for s in range(12)]
    assert count_triggers(np.concatenate([silence(1)] + taps + [silence(1)])) == 0


def test_two_double_claps_need_a_cooldown():
    double = [clap(), silence(0.25), clap(seed=3)]
    audio = np.concatenate([silence(1)] + double + [silence(0.3)] + double + [silence(2)] + double + [silence(1)])
    assert count_triggers(audio) == 2  # the second one came too soon, the third counts


@pytest.mark.models
def test_real_speech_never_sounds_like_claps():
    """Kale's own voice saying sentences full of short words and pauses
    ("Wait, Kale," "Stop. Stop.") - the thing that fooled the first version."""
    import settings
    voice_file = settings.MODELS_DIR / f"{settings.VOICE_NAME}.onnx"
    if not voice_file.exists():
        pytest.skip("voice not downloaded")
    from piper_tts import PiperVoice
    from scipy.signal import resample_poly
    voice = PiperVoice.load(voice_file)
    sentences = ["Wait, Kale, open the files.", "Yo! Yo! Kale!", "Stop. Stop. Stop!",
                 "Tick tock, the clock's stopped.", "Quick! Back! Kit! Cat!", "Ok. Yes. No. Yep. Nope."]
    parts = []
    for sentence in sentences:
        chunks = list(voice.synthesize(sentence))
        audio = np.concatenate([c.audio_float_array for c in chunks])
        parts += [silence(0.8), resample_poly(audio, 16000, chunks[0].sample_rate)]
    assert count_triggers(np.concatenate(parts + [silence(1)])) == 0
