# make_intent_data.py - builds the starter training data for the intent classifier.
#
# The classifier answers one question: when someone says "Kale", are they
# talking TO Kale ("Kale, open Firefox") or ABOUT Kale ("I was telling Tom
# about Kale")? These sentences are made from templates, so they're a starting
# point. Add real sentences you actually say to intent_examples.csv over time.
import csv
import random
from pathlib import Path

random.seed(7)
NAMES = ["Kale", "Kale", "Kale", "Cale", "Kail", "Kayle"]  # how Whisper may spell it
OPENERS = ["hey", "yo", "oi", "right", "ok", "wait", "alright", "so"]
FILLERS = ["so anyway", "hold on", "hmm", "erm", "actually", "oh yeah"]
PEOPLE = ["Tom", "my mum", "the lads", "Jack", "my lecturer", "the group", "Sam", "everyone"]
COMMANDS = [
    "open firefox", "what time is it", "what have I got tomorrow", "play some music",
    "turn it up", "pause the music", "open vs code", "close this tab", "what did I do today",
    "tell me a joke", "what's my next lecture", "skip this song", "remember I've got a test on friday",
    "what's the date", "open the terminal", "how long have I been on youtube", "turn the volume down",
    "what's on my timetable", "search for excel tutorials", "when's my micro econ exam",
]
INFINITIVES = ["open apps", "play music", "check my timetable", "close tabs", "remember stuff", "tell jokes"]
DESCRIPTIONS = ["my AI assistant", "actually really good", "so slow today", "a vegetable",
                "on my CV now", "basically my butler", "still a bit buggy", "running on my laptop"]

TO_KALE = [
    lambda: f"{N()}, {C()}",
    lambda: f"{random.choice(OPENERS)} {N()}, {C()}",
    lambda: f"{N()} {C()}",
    lambda: f"{C()}, {N()}",
    lambda: f"{random.choice(FILLERS)}, wait {N()}, {C()}",
    lambda: f"{N()} can you {C()}",
    lambda: f"{N()} could you {C()} please",
    lambda: f"{random.choice(OPENERS)} {N()}",
    lambda: f"{N()}?",
    lambda: f"right {N()}, quick one, {C()}",
    lambda: f"{random.choice(PEOPLE).split()[-1]} hang on. {N()}, {C()}",
    lambda: f"{N()} mate {C()}",
]
ABOUT_KALE = [
    lambda: f"I was telling {random.choice(PEOPLE)} about {N()}",
    lambda: f"{N()} is {random.choice(DESCRIPTIONS)}",
    lambda: f"{random.choice(PEOPLE)} thinks {N()} is {random.choice(DESCRIPTIONS)}",
    lambda: f"I need to fix {N()}'s voice",
    lambda: f"did you know {N()} can {random.choice(INFINITIVES)}",
    lambda: f"I asked {N()} to {C()} earlier",
    lambda: f"{N()} said it was raining earlier",
    lambda: f"I built {N()} myself",
    lambda: f"we should add gestures to {N()}",
    lambda: f"{N()} keeps mishearing me",
    lambda: f"have you seen the {N()} repo on github",
    lambda: f"is {N()} still running",
    lambda: f"I'm putting {N()} on my CV",
    lambda: f"{N()} crisps are actually decent",
    lambda: f"you should try {N()} it's sick",
    lambda: f"me and {random.choice(PEOPLE)} were testing {N()} last night",
    # "Kale's ..." about someone (your mates say Cahill, which sounds the same)
    lambda: f"{N()}'s {random.choice(['coming over later', 'not here', 'on his way', 'got the ball', 'mum is outside', 'running late'])}",
    lambda: f"is {N()} {random.choice(['coming out tonight', 'here yet', 'playing on saturday', 'at uni today'])}",
    # kale, the vegetable
    lambda: f"{random.choice(['have you got the', 'put the', 'I bought some', 'can you pass the', 'we need more'])} kale {random.choice(['for the salad', 'in the soup', 'from tesco', 'please', 'for tea'])}",
]


def N():
    return random.choice(NAMES)


def C():
    return random.choice(COMMANDS)


def main():
    rows = []
    for label, templates in (("to_kale", TO_KALE), ("about_kale", ABOUT_KALE)):
        per_template = 300 // len(templates)
        for number, template in enumerate(templates):
            made = {template() for _ in range(per_template * 3)}
            for text in sorted(made)[:per_template]:
                rows.append({"text": text, "label": label, "template": f"{label}-{number}"})
    out = Path(__file__).parent / "intent_examples.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "label", "template"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} examples to {out}")


if __name__ == "__main__":
    main()
