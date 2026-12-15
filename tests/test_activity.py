# test_activity.py - noticing what you do on the laptop.
import json
from datetime import datetime

import activity


def write_log(home, entries):
    home.mkdir(parents=True, exist_ok=True)
    with open(home / "activity.jsonl", "w") as f:
        for start, app, title in entries:
            f.write(json.dumps({"start": start, "app": app, "title": title}) + "\n")


def test_summary_adds_up_time_per_app(fresh_kale_home):
    write_log(fresh_kale_home, [
        ("2026-12-14T20:00:00", "firefox", "YouTube"),
        ("2026-12-14T20:30:00", "code", "kale.py - kale - Visual Studio Code"),
        ("2026-12-14T21:30:00", "(laptop asleep)", ""),
        ("2026-12-14T21:50:00", "firefox", "Canvas"),
    ])
    text = activity.summary(3, now=datetime(2026, 12, 14, 22, 0))
    lines = text.splitlines()
    assert lines[1].startswith("code: 1h 0m")
    assert lines[2].startswith("firefox: 40m")          # 30m YouTube + 10m Canvas
    assert "YouTube (30m)" in lines[2]
    assert "asleep" not in text


def test_summary_only_counts_the_time_asked_for(fresh_kale_home):
    write_log(fresh_kale_home, [("2026-12-14T10:00:00", "firefox", "Canvas")])
    text = activity.summary(1, now=datetime(2026, 12, 14, 22, 0))
    assert "firefox: 1h 0m" in text


def test_nothing_logged():
    assert activity.summary(2) == "No activity logged in that time."


def test_private_windows_are_hidden(monkeypatch):
    answers = iter(["123", "HSBC Online Banking - Mozilla Firefox", "999999"])
    monkeypatch.setattr(activity, "_run", lambda args: next(answers))
    app, title = activity.active_window()
    assert title == "(private)"


def test_no_xdotool_means_no_crash(monkeypatch):
    def missing(args):
        raise FileNotFoundError
    monkeypatch.setattr(activity, "_run", missing)
    assert activity.active_window() is None
