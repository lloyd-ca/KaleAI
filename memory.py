# memory.py - Kale remembers everything, on this laptop only.
#
# Two files in ~/.kale:
#   history.jsonl  every exchange you've had with Kale, one per line
#   facts.json     short facts about you that Kale chose to remember
#                  ("Lloyd has rugby on Tuesdays and Thursdays")
import json
import re
from datetime import datetime

import settings

MAX_FACTS_IN_PROMPT = 60  # keeps every request small and fast

STOP_WORDS = {
    "a", "an", "the", "i", "me", "my", "you", "your", "is", "are", "was", "were",
    "do", "did", "what", "when", "where", "who", "how", "to", "of", "and", "or",
    "in", "on", "at", "for", "about", "it", "that", "this", "kale", "have", "has",
}


def _history_file():
    return settings.KALE_HOME / "history.jsonl"


def _facts_file():
    return settings.KALE_HOME / "facts.json"


def _words(text):
    """Lowercase words in a sentence, minus filler words like 'the'."""
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP_WORDS}


# --- Conversation history -----------------------------------------------------

def log_exchange(you: str, kale: str) -> None:
    """Saves one back-and-forth to the history file."""
    settings.KALE_HOME.mkdir(parents=True, exist_ok=True)
    line = {"time": datetime.now().isoformat(timespec="seconds"), "you": you, "kale": kale}
    with open(_history_file(), "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")


def _read_history():
    try:
        with open(_history_file(), encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        return []
    history = []
    for line in lines:
        try:
            history.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # a half-written line (e.g. laptop died mid-save) is skipped
    return history


def recent_exchanges(n: int) -> list:
    return _read_history()[-n:]


# --- Facts ----------------------------------------------------------------------

def load_facts() -> list:
    try:
        with open(_facts_file(), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_facts(facts):
    settings.KALE_HOME.mkdir(parents=True, exist_ok=True)
    temp = _facts_file().with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=2)
    temp.replace(_facts_file())  # swap in one go, so a crash can't half-write it


def add_fact(fact: str) -> str:
    fact = fact.strip()
    if not fact:
        return "Nothing to remember."
    facts = load_facts()
    if any(f["fact"].lower() == fact.lower() for f in facts):
        return "Already knew that."
    facts.append({"fact": fact, "added": datetime.now().strftime("%Y-%m-%d")})
    _save_facts(facts)
    return "Remembered: " + fact


def forget_fact(about: str) -> str:
    facts = load_facts()
    words = _words(about)
    keep = [f for f in facts if not (words and words <= _words(f["fact"]))]
    removed = len(facts) - len(keep)
    if removed == 0:
        return "I don't have anything saved about that."
    _save_facts(keep)
    return f"Forgotten {removed} thing(s) about that."


# --- Searching everything -----------------------------------------------------------

def search(query: str, limit: int = 8) -> list:
    """Finds facts and past exchanges that share words with the query, best first."""
    words = _words(query)
    if not words:
        return []
    scored = []
    for f in load_facts():
        score = len(words & _words(f["fact"]))
        if score:
            scored.append((score + 0.5, f"[fact, {f['added']}] {f['fact']}"))
    for h in _read_history():
        score = len(words & _words(h["you"] + " " + h["kale"]))
        if score:
            scored.append((score, f"[{h['time'][:16]}] you: {h['you']} | kale: {h['kale']}"))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [text for _, text in scored[:limit]]


def context_for_brain() -> str:
    """The bit of memory that gets added to Kale's instructions on startup."""
    parts = []
    facts = load_facts()[-MAX_FACTS_IN_PROMPT:]  # older ones are still found by recall()
    if facts:
        parts.append("Things you know about the user:\n" + "\n".join("- " + f["fact"] for f in facts))
    recent = recent_exchanges(settings.RECENT_CHAT_LINES)
    if recent:
        lines = [f"- [{h['time'][:16]}] user: {h['you']} / you: {h['kale']}" for h in recent]
        parts.append("Your last few exchanges (from earlier sessions):\n" + "\n".join(lines))
    return "\n\n".join(parts)
