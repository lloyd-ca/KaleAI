# test_listener.py - the whole hands-free loop with a fake mic, fake Whisper and fake voice.
import numpy as np
import pytest

import settings
from audio_helpers import FakeMic, clap, silence, talking
from clap import ClapDetector
from listen import Listener


@pytest.fixture(autouse=True)
def short_pauses(monkeypatch):
    # these tests check the logic, not how patient Kale is, so keep pauses short
    monkeypatch.setattr(settings, "SILENCE_TO_STOP", 0.8)


class Recorder:
    """Stands in for Whisper, the brain and the speaker, and remembers what happened."""

    def __init__(self, heard="what time is it"):
        self.heard = heard
        self.transcribed, self.asked, self.spoken, self.chimes = [], [], [], 0

    def transcribe(self, audio):
        self.transcribed.append(len(audio))
        return self.heard

    def respond(self, text):
        self.asked.append(text)
        return "It's ten past ten, Lloyd."

    def speak(self, text, on_first_audio=None):
        if on_first_audio:
            on_first_audio()
        self.spoken.append(text)

    def chime(self):
        self.chimes += 1


def run(listener):
    triggers = []
    while (block := listener.mic.read()) is not None:
        if (trigger := listener.step(block)):
            triggers.append(trigger)
    return triggers


def make(audio, rec, **options):
    listener = Listener(FakeMic(audio), rec.transcribe, rec.respond, rec.speak, rec.chime, log=lambda *a: None, **options)
    listener.threshold = 0.02
    return listener


def test_double_clap_then_command(fresh_kale_home):
    rec = Recorder()
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(0.5), talking(1.5), silence(1.5)])
    assert run(make(audio, rec, clap=ClapDetector())) == ["clap"]
    assert rec.chimes == 1 and rec.asked == ["what time is it"] and rec.spoken == ["It's ten past ten, Lloyd."]
    assert (fresh_kale_home / "metrics.csv").exists()


def test_clap_but_nobody_talks():
    rec = Recorder()
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(6)])
    assert run(make(audio, rec, clap=ClapDetector())) == ["clap"]
    assert rec.asked == [] and rec.spoken == []


def test_talking_alone_does_not_wake_kale():
    rec = Recorder()
    run(make(np.concatenate([silence(1), talking(3), silence(1)]), rec, clap=ClapDetector()))
    assert rec.chimes == 0 and rec.asked == []


def test_point_up_gesture_wakes_kale():
    rec = Recorder()
    listener = make(np.concatenate([silence(0.2), talking(1.5), silence(1.5)]), rec)
    listener.wake_event.set()
    assert run(listener) == ["gesture"]
    assert rec.asked == ["what time is it"]


class FakeWake:
    """Pretends to hear the wake word on block number `at`."""

    def __init__(self, at):
        self.at, self.n = at, 0

    def feed(self, block):
        self.n += 1
        return self.n == self.at

    def reset(self):
        pass


def test_wake_word_keeps_words_said_just_before():
    rec = Recorder(heard="wait Kale, what time is it")
    audio = np.concatenate([silence(1), talking(1.0), silence(1.5)])
    listener = make(audio, rec, wake=FakeWake(at=20), is_for_kale=lambda text: True)  # fires 0.6 s in
    assert run(listener) == ["wakeword"]
    assert rec.transcribed[0] > 1.0 * 16000  # included audio from before the trigger
    assert rec.chimes == 0  # you'd already said the command, so no chime needed


def test_wake_word_ignores_talk_about_kale():
    rec = Recorder(heard="I was telling Tom about Kale")
    audio = np.concatenate([silence(1), talking(1.0), silence(1.5)])
    assert run(make(audio, rec, wake=FakeWake(at=20), is_for_kale=lambda text: False)) == []
    assert rec.asked == [] and rec.spoken == []


def test_wake_word_then_just_the_name_asks_what_for():
    heard = iter(["Yo Kale.", "open firefox"])
    rec = Recorder()
    rec.transcribe = lambda audio: next(heard)
    audio = np.concatenate([silence(1), talking(0.6), silence(1.2), talking(1.2), silence(1.5)])
    assert run(make(audio, rec, wake=FakeWake(at=20), is_for_kale=lambda text: True)) == ["wakeword"]
    assert rec.chimes == 1 and rec.asked == ["open firefox"]


def test_yo_kale_then_a_pause_then_the_command():
    """What Lloyd actually does: "yo Kale", waits, then says the command.
    The wake word fires a moment AFTER "Kale" ends, when it's already quiet."""
    heard = iter(["Yo Kale.", "open firefox"])
    rec = Recorder()
    rec.transcribe = lambda audio: next(heard)
    audio = np.concatenate([silence(1), talking(0.6), silence(2.5), talking(1.2), silence(1.5)])
    listener = make(audio, rec, wake=FakeWake(at=24), is_for_kale=lambda text: True)  # 0.3 s after "Kale"
    assert run(listener) == ["wakeword"]
    assert rec.chimes == 1 and rec.asked == ["open firefox"]


def test_follow_up_without_waking_again():
    heard = iter(["what time is it", "and what's the date"])
    rec = Recorder()
    rec.transcribe = lambda audio: next(heard)
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(0.5),
                            talking(1.2), silence(1.5), talking(1.2, seed=7), silence(7)])
    assert run(make(audio, rec, clap=ClapDetector())) == ["clap"]
    assert rec.asked == ["what time is it", "and what's the date"]


def test_cheers_ends_the_conversation():
    heard = iter(["what time is it", "cheers Kale", "this should not be asked"])
    rec = Recorder()
    rec.transcribe = lambda audio: next(heard)
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(0.5),
                            talking(1.2), silence(1.5), talking(0.8, seed=7), silence(1.5), talking(1.0, seed=8), silence(2)])
    run(make(audio, rec, clap=ClapDetector()))
    assert rec.asked == ["what time is it"]


def test_typed_message_is_answered():
    rec = Recorder()
    listener = make(silence(1), rec)
    listener.typed.put("open firefox")
    import threading
    stop = threading.Event()
    listener.status = lambda text: stop.set() if text == "Listening" and rec.asked else None
    listener.run_forever(stop)
    assert rec.asked == ["open firefox"] and rec.spoken


def test_name_anywhere_for_kale():
    rec = Recorder(heard="wait Kale, what have I got tomorrow?")
    audio = np.concatenate([silence(1), talking(2), silence(1.5)])
    listener = make(audio, rec, use_name=True, is_for_kale=lambda text: True)
    assert run(listener) == ["name"]
    assert rec.asked == ["wait Kale, what have I got tomorrow?"] and rec.chimes == 0


def test_name_anywhere_ignores_talk_about_kale():
    rec = Recorder(heard="I was telling Tom about Kale")
    audio = np.concatenate([silence(1), talking(2), silence(1.5)])
    assert run(make(audio, rec, use_name=True, is_for_kale=lambda text: False)) == []
    assert rec.asked == []


def test_just_saying_the_name_asks_what_for():
    heard = iter(["Kale?", "open firefox"])
    rec = Recorder()
    rec.transcribe = lambda audio: next(heard)
    audio = np.concatenate([silence(1), talking(0.6), silence(1.2), talking(1.2), silence(1.5)])
    assert run(make(audio, rec, use_name=True, is_for_kale=lambda text: True)) == ["name"]
    assert rec.chimes == 1 and rec.asked == ["open firefox"]


def test_trailing_off_waits_for_the_rest():
    heard = iter(["What's the", "What's the date?"])
    rec = Recorder()
    rec.transcribe = lambda audio: next(heard)
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(0.5),
                            talking(0.8), silence(1.5), talking(0.6, seed=9), silence(2)])
    run(make(audio, rec, clap=ClapDetector()))
    assert rec.asked == ["What's the date?"]


def test_slow_answers_get_a_hmm_one_sec():
    import time as _time
    said = []
    rec = Recorder()
    slow = rec.respond
    rec.respond = lambda text: (_time.sleep(1.5), slow(text))[1]
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(0.5), talking(1.2), silence(2)])
    listener = make(audio, rec, clap=ClapDetector())
    listener.filler = lambda: said.append("hmm")
    run(listener)
    assert said == ["hmm"] and rec.spoken


def test_quick_answers_have_no_filler():
    said = []
    rec = Recorder()
    audio = np.concatenate([silence(1), clap(), silence(0.25), clap(seed=3), silence(0.5), talking(1.2), silence(2)])
    listener = make(audio, rec, clap=ClapDetector())
    listener.filler = lambda: said.append("hmm")
    run(listener)
    assert said == [] and rec.spoken


def test_unfinished_sentences():
    from listen import sounds_unfinished
    assert sounds_unfinished("What's the")
    assert sounds_unfinished("Can you open my...")
    assert not sounds_unfinished("What time is it?")
    assert not sounds_unfinished("Open Firefox.")
