# fastpath.py - instant answers for common commands, no AI needed.
#
# "Open Firefox" or "what time is it" don't need a trip to Gemini. Matching
# them here makes Kale answer in a fraction of a second, works offline, and
# costs nothing. Anything this file doesn't recognise goes to the brain.
import random
import re
from datetime import datetime

import settings
import tools

NAME = r"(kale|cale|kail|kayle|cail)"


def _clean(text: str) -> str:
    """'Yo Kale, can you open the Files please?' -> 'open files'"""
    t = text.lower().strip()
    t = re.sub(r"[^a-z0-9' ]", " ", t)          # drop punctuation
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(rf"^((hey|yo|oi|wait|wake|ok|okay|right|alright|so|and|also) )*({NAME} )?", "", t + " ").strip()
    t = re.sub(r"^(can you|could you|will you|please) ", "", t)
    t = re.sub(rf" (please|for me|mate|{NAME})$", "", t)
    return t


def _app_name(words: str) -> str:
    """'up the files' -> 'files'"""
    return re.sub(r"^(up |the |my )+", "", words).strip()


def _say(*options):
    return random.choice(options)


def handle(text: str):
    """Returns Kale's reply if this is a quick command, otherwise None."""
    t = _clean(text)

    if re.fullmatch(r"(what's the |what is the |the )?time|what time is it|what's the time", t):
        return "It's " + datetime.now().strftime("%H:%M") + "."

    if re.fullmatch(r"(what's the |what is the |the )?date|what day is it|what's the date today", t):
        now = datetime.now()
        suffix = "th" if 10 <= now.day % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(now.day % 10, "th")
        return f"It's {now:%A} the {now.day}{suffix} of {now:%B}."

    opened = re.fullmatch(r"(open|opened|launch|start|load) (.+)", t)  # Whisper sometimes writes "opened"
    if opened and _app_name(opened.group(2)) in tools.APPS:
        app = _app_name(opened.group(2))
        result = tools.open_app(app)
        if not result.startswith("Opened"):
            return result
        return _say(f"Opening {app}.", f"{app.capitalize()}, coming up.", f"Right away, {settings.USER_NAME}.")

    if t in ("pause", "play", "resume", "pause the music", "play the music", "pause it", "play it"):
        return tools.play_pause()
    if t in ("next", "next song", "skip", "skip this", "skip this song", "next track"):
        return tools.next_track()
    if t in ("volume up", "turn it up", "louder", "turn the volume up"):
        return tools.volume_up()
    if t in ("volume down", "turn it down", "quieter", "turn the volume down"):
        return tools.volume_down()

    return None
