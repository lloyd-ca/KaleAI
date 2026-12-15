# tools.py - the only actions Kale is allowed to take
#
# The brain can only call the functions in BRAIN_TOOLS at the bottom, and
# gestures can only trigger the ones in GESTURE_ACTIONS. Anything not listed
# here, Kale simply can't do.
import subprocess
import webbrowser
from datetime import datetime

import activity
import calendar_feed
import memory

# The approved list: the name Kale hears -> the command that opens it
APPS = {
    "firefox": ["firefox"],
    "files": ["nemo"],
    "terminal": ["gnome-terminal"],
    "text editor": ["xed"],
    "vs code": ["code"],
    "spotify": ["spotify"],
}


def _run(command: list, done_message: str) -> str:
    """Runs a system command and says whether it worked."""
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=5)
    except FileNotFoundError:
        return command[0] + " isn't installed (run setup.sh)."
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return "That didn't work: " + " ".join(command)
    return done_message


# --- Basics (from Stage 1) -----------------------------------------------------

def get_time() -> str:
    """Returns the current time and date."""
    return datetime.now().strftime("%H:%M on %A %d %B")


def open_app(name: str) -> str:
    """Opens an app on the computer. Only works for apps on the approved list.

    Args:
        name: The app to open, e.g. "firefox", "files", "terminal", "text editor", "vs code" or "spotify".
    """
    name = name.lower().strip()
    if name not in APPS:
        return "Not allowed. I can only open: " + ", ".join(APPS)
    try:
        subprocess.Popen(APPS[name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        return name + " isn't installed on this computer."
    return "Opened " + name + "."


def open_website(url: str) -> str:
    """Opens a website in the browser.

    Args:
        url: The full web address, starting with https://
    """
    if not url.startswith("https://"):
        return "Not allowed. I only open https:// addresses."
    webbrowser.open(url)
    return "Opened " + url + "."


# --- Memory ---------------------------------------------------------------------

def remember(fact: str) -> str:
    """Saves a fact about the user for the future. Call this whenever the user mentions
    something about themselves, their plans, people, preferences, habits or deadlines.

    Args:
        fact: One short sentence, e.g. "Lloyd has rugby on Tuesdays and Thursdays at 8:30pm".
    """
    return memory.add_fact(fact)


def recall(query: str) -> str:
    """Searches everything the user has ever told Kale (saved facts and past conversations).

    Args:
        query: A few keywords, e.g. "rugby" or "micro econ exam".
    """
    found = memory.search(query)
    return "\n".join(found) if found else "Nothing saved about that."


def forget(about: str) -> str:
    """Deletes saved facts about something, when the user asks Kale to forget it.

    Args:
        about: Keywords for what to forget, e.g. "rugby".
    """
    return memory.forget_fact(about)


# --- Noticing what the user does ------------------------------------------------

def what_have_i_been_doing(hours: float) -> str:
    """Shows which apps and windows the user has used recently, and for how long.

    Args:
        hours: How far back to look, e.g. 3 for the last three hours or 24 for today.
    """
    return activity.summary(hours)


# --- Calendar ---------------------------------------------------------------------

def get_schedule(day: str) -> str:
    """Lists the user's lectures, deadlines and events for one day.

    Args:
        day: "today", "tomorrow", a weekday like "friday", or a date like "2027-01-14".
    """
    try:
        return calendar_feed.describe_day(calendar_feed.parse_day(day))
    except ValueError as problem:
        return str(problem)


# --- Media, volume and tabs (also used by gestures) --------------------------------

def play_pause() -> str:
    """Pauses or resumes whatever music or video is playing."""
    return _run(["playerctl", "play-pause"], "Toggled play/pause.")


def next_track() -> str:
    """Skips to the next song."""
    return _run(["playerctl", "next"], "Skipped.")


def volume_up() -> str:
    """Turns the volume up a bit."""
    return _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+10%"], "Volume up.")


def volume_down() -> str:
    """Turns the volume down a bit."""
    return _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-10%"], "Volume down.")


def close_tab() -> str:
    """Closes the tab the user is looking at (presses Ctrl+W in the window in front)."""
    return _run(["xdotool", "key", "--clearmodifiers", "ctrl+w"], "Closed the tab.")


# What the brain is allowed to use
BRAIN_TOOLS = [
    get_time, open_app, open_website,
    remember, recall, forget,
    what_have_i_been_doing, get_schedule,
    play_pause, next_track, volume_up, volume_down, close_tab,
]

# What gestures are allowed to trigger (names used in settings.GESTURES)
GESTURE_ACTIONS = {
    "close_tab": close_tab,
    "play_pause": play_pause,
    "next_track": next_track,
    "volume_up": volume_up,
    "volume_down": volume_down,
}
