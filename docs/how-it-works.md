# How Kale works

Read this before an interview. If you can explain everything on this page, you can explain Kale.

## The big picture

```
 trigger                    ears                       decide                    act / answer           voice
 ───────                    ────                       ──────                    ────────────           ─────
 double clap ─┐
 point up    ─┴─> chime -> record until    -> Whisper -> fast path? ──yes──> run it now ──┐
                            you stop talking   (text)        │no                          ├─> Piper speaks
 "yo Kale" / "wait, Kale, ..." (wake word)                   └──> Gemini brain + tools ───┘        │
    -> record the sentence (+ 4 s before) -> Whisper -> really said "Kale"? said TO Kale?           │
                                                                                                    ▼
                                          follow-up: keeps listening 6 s, so you can carry on talking
```

Everything runs on the laptop except the brain. Listening, transcribing, the voice, the wake word, the classifier and the gestures are all offline. Only sentences meant for Kale go to Gemini.

## Every file, in one line each

| File | What it does |
|---|---|
| `kale.py` | Starts Kale in text, `--voice` (push-to-talk) or `--listen` (hands-free) mode. `answer()` is the heart: fast path, then brain, then offline fallback. |
| `settings.py` | Every number you might tweak, in one place. |
| `brain.py` | The only file that knows about Gemini. Personality, memory and the tool list go in here. Swap the AI = change only this file. |
| `tools.py` | The approved list of things Kale can do. The brain can only call what's in `BRAIN_TOOLS`; gestures can only trigger `GESTURE_ACTIONS`. |
| `fastpath.py` | Instant answers for common commands ("open Firefox", "what time is it") without asking the AI. Faster, free, works offline. |
| `memory.py` | Saves every conversation and the facts Kale learns about you, in `~/.kale`. |
| `activity.py` | Notices which window you're using every 5 s and logs changes. Powers "what have I been doing today?". |
| `calendar_feed.py` | Reads calendar subscribe links (uni timetable, Canvas, Outlook) for "what've I got tomorrow?". Keeps a copy for offline. |
| `ears.py` | Microphone, the "dashcam" buffer, recording until you stop talking, and Whisper (speech -> text). |
| `voice.py` | Piper (text -> speech) in a northern English voice. Says "Mark 1", not "M K 1". |
| `clap.py` | Double clap detector. Pure maths, no AI. |
| `wakeword.py` | Listens for "Kale" with Kale's own wake word model (`wakeword/kale.onnx`). `python wakeword.py` shows a live score. |
| `wakeword/` | The trained wake word model, plus the scripts that made it (see `wakeword/README.md`). |
| `window.py` | Kale's own window: logo, what it's doing, the conversation, and a box to type in. It's why Kale's icon shows in the taskbar. |
| `assets/` | The KaleAI logo and the app icon in every size. |
| `intent.py` / `train_intent.py` | Your own machine learning model: is a sentence *to* Kale or *about* Kale? |
| `listen.py` | The hands-free loop that ties triggers, ears, brain and voice together, and records response times. |
| `gestures.py` | Webcam + MediaPipe: fist, palm, thumbs, peace sign, point up -> actions. |
| `setup.sh` | Installs everything and downloads the models. |
| `start_kale.sh` | Starts Kale in its window with everything on. The desktop icon, the Menu and start-up all run this. Won't start a second Kale; logs go to `~/.kale/kale.log`. |
| `install_shortcuts.sh` | Adds the desktop icon and Menu entry, and makes Kale start when you log in. |
| `tests/` | 83 tests. Fake mics, fake webcams and a fake Google server, so they run without hardware or internet. Some also use the real voice, Whisper and gesture models. |

## The decisions worth talking about

**Why a fast path before the AI?** Most commands are boring and repetitive. Answering them locally takes well under a second, works offline and costs nothing. The AI is only for things that need thinking.

**Why is the brain swappable?** `brain.py` is the only file that imports Google's library. Moving to Claude, a local model or the Kale API server means changing one file.

**Why "approved actions only"?** An AI that can run any command on your laptop is dangerous. Kale can only call the functions in `tools.py`, and each one checks its input (e.g. only `https://` websites).

**Why thinking level "low"?** Gemini 3 models think on "high" by default, which adds seconds. For a voice assistant, speed matters more than deep reasoning.

**The dashcam (rolling buffer).** Kale always keeps the last 4 seconds of audio. When the wake word fires, the words you said *just before* it aren't lost ("wait, Kale, ...").

**How the clap detector tells a clap from talking.** A clap is a *hiss*: noise at every pitch at once, so the sound wave crosses zero constantly (measured ~0.4 of samples). A voice *hums* at one pitch (~0.06). A clap also jumps up from quiet and is mostly gone within 60 ms. The first version only checked loudness and timing, and real speech fooled it 10 times in 3 minutes ("Wait, Kale," looked like two claps). Adding the hiss check: 0 false triggers in the same speech, and 24/24 realistic claps caught (with room echo, normal mic).

**Teaching Whisper the name.** The small Whisper model heard "Yo Kale" as "You're Kale", "You OK" or "Yokeo". Giving it a hint ("Kale. Yo Kale!") fixed that, but the wrong hint causes new problems: "Hey Kale" in the hint turned "Hey, how are you?" into "Hey Kale, how are you?", and "Hotwords" made it invent "Yo KaleAI" out of "Are you okay, mate?". The hint Kale uses was picked by testing 69 recordings: 0 mistakes.

**Kale's own wake word.** Trained from scratch on synthetic voices, no recordings. The first version heard "Kale" well but gave 100+ false alarms an hour on real audio. Fixes: a million windows of real-world audio, and two rounds of *hard negative mining* (retraining on whatever fooled it). Kale also double-checks with Whisper that "Kale" was really said before it answers, so any false alarm is silent. Full write-up in `wakeword/README.md`.

**Not cutting you off.** Kale used to decide you'd finished speaking by loudness alone and gave up after 0.8 s of quiet, so a pause mid-sentence ("what time... is it?") cut you off, and a noisy room or a mic turned up too high looked like constant talking. Now a small speech detector (Silero VAD, ~0.3 ms per check) decides what's a voice, Kale waits 1.5 s of real silence, and if you trail off on a word like "the" or "what" it waits a bit longer for the rest. The silence is trimmed off before Whisper hears it, which makes transcribing faster and stops Whisper dropping the words after a pause.

**Feeling less like a machine.** If the brain takes more than ~1.2 s, Kale says a quick "hmm, one sec" (made in advance, so it plays instantly). There are two personality styles in `settings.py`: "friendly" (warm, patient, plain words, one step at a time; the default) and "butler" (dry and sarcastic).

**Follow-up mode.** After answering, Kale keeps listening for 6 seconds, so a conversation doesn't need the wake word every time. "Cheers" or "that's all" ends it early.

**Gestures need holding.** A gesture only counts after ~0.7 s held steady, and can't fire again straight away. That stops a fist on your chin closing your tabs.

**The intent classifier (your ML model).** TF-IDF on words and bits of words, then logistic regression (scikit-learn). Tested on sentence *shapes* it never saw in training, so the score is honest: about 90% accuracy on the starter data. Real testing found it thought "Kyle's coming over later" and "have you got the kale for the salad" were meant for Kale, so those kinds of sentences were added to the training data. Adding real sentences you actually say will keep improving it.

**Privacy.** Audio and the activity log never leave the laptop. Window titles with words like "bank" or "private" are logged as "(private)". The brain is told which window is open when you talk to it (turn off with `SHARE_CURRENT_WINDOW` in `settings.py`).

**Runs on a weak laptop.** 2-core AMD 3020e, ~3.2 GB RAM. Whisper tiny (int8), Piper and openWakeWord together use about 400 MB. Run `python kale.py --stats` for real response times.

## Known limits (say these before an interviewer finds them)

- The wake word was trained only on synthetic voices, never on yours. If it misses you, lower `WAKEWORD_THRESHOLD` in `settings.py` (see testing.md).
- Name-anywhere mode transcribes everything you say, so it uses a lot of CPU on this laptop. It's off by default.
- Your mates call you "Cahill", which sounds like "Kale". In name-anywhere mode, "Kale, you coming out?" will look like it's meant for Kale.
- The time spent in each app counts until you switch window. If you walk away and leave a window open, that time still counts.
- `xdotool` (window tracking, closing tabs) only works on X11. Linux Mint uses X11 by default.
