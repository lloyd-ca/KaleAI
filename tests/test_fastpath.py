# test_fastpath.py - instant commands that skip the AI.
import subprocess

import fastpath


def test_time():
    assert fastpath.handle("What time is it?").startswith("It's ")


def test_strips_name_and_politeness(monkeypatch):
    opened = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: opened.append(cmd))
    reply = fastpath.handle("Yo Kale, can you open Firefox please?")
    assert opened == [["firefox"]]
    assert reply


def test_what_whisper_actually_wrote(monkeypatch):
    # real transcripts from the end-to-end test run
    opened = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: opened.append(cmd))
    assert fastpath.handle("Yo, Kale, what time is it?").startswith("It's ")
    assert fastpath.handle("Open the files.") and opened == [["nemo"]]
    assert fastpath.handle("Wake Kale, open up my terminal") and opened[-1] == ["gnome-terminal"]
    assert fastpath.handle("Wake Kale opened the files.") and opened[-1] == ["nemo"]
    assert fastpath.handle("And what's the date?").startswith("It's ")  # a follow-up


def test_app_not_installed(monkeypatch):
    def missing(cmd, **kw):
        raise FileNotFoundError
    monkeypatch.setattr(subprocess, "Popen", missing)
    assert "isn't installed" in fastpath.handle("open spotify")


def test_unknown_app_goes_to_the_brain():
    assert fastpath.handle("open the pod bay doors") is None


def test_questions_go_to_the_brain():
    assert fastpath.handle("Kale, what have I got tomorrow?") is None


def test_volume(monkeypatch):
    ran = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: ran.append(cmd))
    assert fastpath.handle("turn it up") == "Volume up."
    assert ran[0][:2] == ["pactl", "set-sink-volume"]
