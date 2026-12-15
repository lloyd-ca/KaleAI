<p align="center">
  <img src="assets/kale-logo.png" alt="KaleAI" width="340">
</p>

<p align="center"><b>A patient, private voice assistant that runs on old laptops.</b></p>

<p align="center"><a href="https://lloyd-ca.github.io/KaleAI/"><b>Try the web version in your browser</b></a> · no install, works on phones</p>

---

Kale is a desktop voice assistant you can talk to, clap at, or wave at. It listens properly (it waits while you pause to think), answers out loud in plain, friendly language, and can open apps, read your uni timetable, control music and close browser tabs.

Almost everything runs **on your own computer**: the wake word, speech recognition, the voice and gesture recognition. Audio never leaves the machine; only the text of what you said *to* Kale goes to the language model. It was built and tested on a 2-core laptop with 3 GB of RAM.

<p align="center"><img src="assets/screenshot.png" alt="Kale's window" width="360"></p>

## Why

Most voice assistants are built for people who are already comfortable with computers, on new hardware. Kale is heading the other way: a calm, patient assistant for people who find computers hard, including people with learning or cognitive disabilities and older people with low digital confidence. That means:

- **Patient listening.** It waits through pauses, and if you trail off ("what's the...") it gives you time to finish.
- **Clear answers.** Short sentences, everyday words, one step at a time, no sarcasm.
- **More than one way in.** Voice, a double clap, or a hand gesture, so it doesn't rely on one ability.
- **Cheap hardware.** It runs on the kind of old laptop many people actually have.

This is an early-stage project. The next step is testing it with people it's meant for.

## What it can do

| Feature | What it does |
|---|---|
| **Wake it** | Say "yo Kale" / "hey Kale", double clap, or point up at the webcam |
| **Talk naturally** | Follow-up questions without the wake word; "cheers" ends the conversation |
| **Computer control** | Open apps and websites, play/pause/skip music, volume, close the current tab |
| **Gestures** | ✊ close tab, ✋ play/pause, 👍👎 volume, ✌️ next track, ☝️ wake Kale |
| **Calendar** | "What have I got tomorrow?" from any calendar subscribe link (uni timetable, Canvas, Outlook) |
| **Memory** | Remembers facts you tell it and past conversations, stored only on your machine |
| **Notices what you're doing** | Optional activity log: "what have I been doing for the last hour?" |
| **Works offline** | Common commands are answered instantly without the internet |

## How it works

```mermaid
flowchart LR
    mic([Microphone]) --> vad[Speech detector<br/>Silero VAD]
    mic --> wake[Wake word<br/>own model]
    mic --> clap[Double clap<br/>signal processing]
    cam([Webcam]) --> gest[Gestures<br/>MediaPipe]
    wake --> rec[Record until<br/>you stop talking]
    clap --> rec
    gest --> rec
    vad --> rec
    rec --> stt[Whisper<br/>speech to text]
    stt --> check{Said to Kale?<br/>intent classifier}
    check -- no --> ignore([stay quiet])
    check -- yes --> fast{Simple command?}
    fast -- yes --> tools[Run it locally]
    fast -- no --> brain[Language model<br/>+ approved tools]
    tools --> tts[Piper voice]
    brain --> tts
    tts --> follow([keeps listening<br/>for a follow-up])
```

A few of the more interesting parts:

- **Its own wake word.** There's no ready-made "Kale" model, so I trained one: ~12,000 synthetic clips from 1,000+ voices (mostly British accents), roughened with room echo, laptop-mic filtering and background noise, plus ~1M windows of real-world audio as negatives. Two rounds of hard-negative mining cut false alarms from 216 to 48 per hour of non-stop conversation. Details in [`wakeword/`](wakeword/).
- **A safety net for false alarms.** When the wake word fires, Kale transcribes what was said and only replies if "Kale" was really said *to* it. A small scikit-learn classifier tells "Kale, open Firefox" apart from "I was telling Tom about Kale".
- **A clap detector that ignores speech.** The first version checked only loudness and timing, and short words with pauses fooled it. Checking how "hissy" a sound is (zero-crossing rate) fixed that: 0 false triggers in 3 minutes of speech, with every test clap still caught.
- **Not cutting people off.** Kale used to stop listening after 0.8 s of quiet, judged by loudness alone. Now a small voice detector decides what's speech, Kale waits 1.5 s of real silence, and if you trail off ("what's the...") it waits for the rest. Whisper's built-in silence filter was also dropping words said after a pause, so Kale trims the silence itself. (The small Whisper model can still miss a short phrase after a long pause; `base.en` is better, if the computer is fast enough.)
- **Swappable brain.** Only `brain.py` knows which language model is used (Gemini at the moment).

## Numbers

Measured on a 2-core x86 CPU with no GPU.

| What | Result |
|---|---|
| Memory use, everything running | ~540 MB |
| Wake word: heard on voices it never trained on | ~80% of attempts |
| Wake word: false alarms (10.7 h of continuous conversation) | 48 per hour, all silenced by the Whisper check |
| "To Kale or about Kale?" classifier | ~90% on unseen sentence patterns |
| Clap detector false triggers (3 min of speech) | 0 (first version: 10) |
| Speech detector / wake word cost per 80 ms of audio | ~0.3 ms / ~2 ms |
| Automated tests | 83 |

## Getting started

Linux (developed on Linux Mint), Python 3.12.

```bash
git clone https://github.com/lloyd-ca/KaleAI.git
cd KaleAI
bash setup.sh            # system packages, Python packages, models (~1.5 GB), tests
echo "GEMINI_API_KEY=your-key" > .env
bash install_shortcuts.sh   # desktop icon, Menu entry, start on login
```

The [web version](https://lloyd-ca.github.io/KaleAI/) (`docs/index.html`) is a single page with the same patient listening and friendly style. Talking works in Chrome and Edge (typing works everywhere), and each person uses their own free Gemini key, kept in their browser. It can't control the computer like the desktop app.

Or run the desktop app straight from a terminal:

```bash
source .venv/bin/activate
python kale.py              # type to Kale
python kale.py --voice      # press Enter, then talk
python kale.py --window --gestures   # hands-free, in its own window
```

Everything you might want to change (personality, how patient it is, which ways wake it up, gestures) is in [`settings.py`](settings.py). [`docs/testing.md`](docs/testing.md) walks through checking each part on a new machine.

## Project layout

```
kale.py            start-up and the different modes
listen.py          the hands-free loop: wake, listen, answer, follow up
ears.py            microphone, speech detector, Whisper
voice.py           Piper text-to-speech
brain.py           the language model and Kale's personality
tools.py           the only actions Kale is allowed to take
fastpath.py        instant answers for common commands
wakeword.py        the "Kale" wake word        (model + training scripts in wakeword/)
intent.py          "to Kale or about Kale?"    (training: train_intent.py, data/)
clap.py            double clap detector
gestures.py        webcam gestures
memory.py          facts and conversation history (stays local)
activity.py        optional log of which app is open (stays local)
calendar_feed.py   calendar subscribe links
window.py          Kale's window
tests/             83 tests, using simulated mics, webcams and API servers
docs/              how it works, and a step-by-step testing guide
```

## Testing

```bash
python -m pytest
```

Most tests run without any hardware: they feed Kale fake microphone audio, fake webcam results and a fake language-model server. A few use the real downloaded models, for example Kale's own voice saying "Yo Kale, what time... is it?" with a pause in the middle, to check the recording isn't cut off.

## Privacy

- Audio never leaves the computer. The language model only receives text: what you said to Kale, the facts Kale has remembered, and (optional, `SHARE_CURRENT_WINDOW`) the title of the window you have open.
- Memory, conversation history, the activity log and calendar copies live in `~/.kale` on your machine.
- Window titles containing words like "bank" or "private" are never logged.
- Kale can only run the actions listed in `tools.py`.

## Roadmap

- Test with people who find computers hard, and change it based on what they say
- Learn an individual user's voice from a few recordings
- Speaker recognition, so Kale only takes commands from its owner
- A hosted API so friends don't need their own key

## Built with

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [Piper](https://github.com/OHF-Voice/piper1-gpl) · [openWakeWord](https://github.com/dscripka/openWakeWord) · [Silero VAD](https://github.com/snakers4/silero-vad) · [MediaPipe](https://ai.google.dev/edge/mediapipe) · [scikit-learn](https://scikit-learn.org) · [Gemini API](https://ai.google.dev)
