# activity.py - Kale notices what you're doing on the laptop.
#
# Every few seconds it checks which window is in front (using xdotool) and,
# when that changes, writes a line to ~/.kale/activity.jsonl. Nothing leaves
# this laptop unless you ask Kale about it ("what have I been doing today?").
import json
import subprocess
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import settings

_current = None  # (app, title) of the window in front right now


def _log_file():
    return settings.KALE_HOME / "activity.jsonl"


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=2).stdout.strip()


def active_window():
    """Returns (app, title) for the window you're using, or None if unknown."""
    try:
        window = _run(["xdotool", "getactivewindow"])
        if not window:
            return None
        title = _run(["xdotool", "getwindowname", window])
        pid = _run(["xdotool", "getwindowpid", window])
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None  # xdotool missing, or it got stuck
    try:
        app = Path(f"/proc/{pid}/comm").read_text().strip() if pid else "unknown"
    except OSError:
        app = "unknown"  # the app closed while we looked
    if any(word in title.lower() for word in settings.ACTIVITY_PRIVATE_WORDS):
        title = "(private)"
    return app, title


def _append(entry):
    settings.KALE_HOME.mkdir(parents=True, exist_ok=True)
    with open(_log_file(), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def _read():
    try:
        with open(_log_file(), encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        return []
    entries = []
    for line in lines:
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def prune_old():
    """Deletes activity older than ACTIVITY_KEEP_DAYS."""
    cutoff = (datetime.now() - timedelta(days=settings.ACTIVITY_KEEP_DAYS)).isoformat()
    entries = _read()
    keep = [e for e in entries if e["start"] >= cutoff]
    if len(keep) != len(entries):
        temp = _log_file().with_suffix(".tmp")
        with open(temp, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(e) + "\n" for e in keep)
        temp.replace(_log_file())


class ActivityWatcher(threading.Thread):
    """Runs in the background and logs every window change."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop_event = threading.Event()

    def run(self):
        global _current
        prune_old()
        last_loop = time.time()
        while True:
            now = time.time()
            # A big gap between checks means the laptop was asleep.
            if now - last_loop > settings.ACTIVITY_CHECK_SECONDS * 6:
                start = datetime.fromtimestamp(last_loop).isoformat(timespec="seconds")
                _append({"start": start, "app": "(laptop asleep)", "title": ""})
                _current = None
            last_loop = now
            window = active_window()
            if window and window != _current:
                _current = window
                _append({"start": datetime.now().isoformat(timespec="seconds"),
                         "app": window[0], "title": window[1]})
            if self.stop_event.wait(settings.ACTIVITY_CHECK_SECONDS):
                break


def current() -> str:
    """One line describing what you're doing right now, for the brain."""
    if not _current:
        return ""
    app, title = _current
    return f"{app}: {title}" if title else app


def _minutes(seconds):
    m = round(seconds / 60)
    return f"{m // 60}h {m % 60}m" if m >= 60 else f"{m}m"


def summary(hours: float, now: datetime = None) -> str:
    """Time spent per app over the last few hours, with the main window titles."""
    now = now or datetime.now()
    since = now - timedelta(hours=hours)
    entries = _read()
    per_app = defaultdict(float)
    per_title = defaultdict(lambda: defaultdict(float))
    for i, e in enumerate(entries):
        start = datetime.fromisoformat(e["start"])
        end = datetime.fromisoformat(entries[i + 1]["start"]) if i + 1 < len(entries) else now
        start, end = max(start, since), min(end, now)
        if end <= start or e["app"] == "(laptop asleep)":
            continue
        seconds = (end - start).total_seconds()
        per_app[e["app"]] += seconds
        if e["title"]:
            per_title[e["app"]][e["title"]] += seconds
    if not per_app:
        return "No activity logged in that time."
    lines = []
    for app, seconds in sorted(per_app.items(), key=lambda kv: kv[1], reverse=True)[:8]:
        titles = sorted(per_title[app].items(), key=lambda kv: kv[1], reverse=True)[:3]
        detail = "; ".join(f"{t[:60]} ({_minutes(s)})" for t, s in titles)
        lines.append(f"{app}: {_minutes(seconds)}" + (f" - {detail}" if detail else ""))
    return f"Last {hours:g} hours:\n" + "\n".join(lines)
