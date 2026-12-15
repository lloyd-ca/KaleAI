# listen.py - hands-free Kale. Waits to be woken, then listens, thinks and talks.
#
# Ways to wake Kale (pick them in settings.ACTIVATION):
#   double clap     -> chime, then say your command
#   wake word       -> "yo Kale, what time is it?" (Kale's own wake word model)
#   name anywhere   -> Whisper listens to everything (heavier, optional)
#   point up        -> the webcam gesture, if gestures are on
#
# After Kale answers, it keeps listening for a few seconds (follow-up mode),
# so you can carry on the conversation without waking it again.
import csv
import queue
import re
import threading
import time
from datetime import datetime

import numpy as np

import ears
import intent
import settings

BLOCKS_PER_SECOND = settings.SAMPLE_RATE / settings.BLOCK
OPENERS = {"hey", "yo", "oi", "wait", "wake", "ok", "okay", "right", "so", "alright"}
# If you stop on one of these, you probably haven't finished ("what's the...")
DANGLING = {"and", "but", "or", "so", "the", "a", "an", "to", "of", "for", "with", "my", "your",
            "is", "are", "what", "what's", "where", "when", "how", "can", "could", "would", "will",
            "um", "uh", "er", "erm", "like", "in", "on", "at", "about", "if", "because", "then", "i"}
GOODBYES = re.compile(r"(no|nah|no thanks|nothing|that's all|that's it|thanks|thank you|"
                      r"cheers|cheers mate|ta|stop|never mind|nevermind|go to sleep)")


def only_the_name(text: str) -> bool:
    """True for "Yo Kale?" on its own: you've called Kale but not said what for."""
    words = re.findall(r"[a-z']+", text.lower())
    return all(w in settings.NAME_WORDS or w in OPENERS for w in words)


def sounds_unfinished(text: str) -> bool:
    """True for "What's the..." or "Can you open my": you trailed off mid-thought."""
    text = text.strip()
    if text.endswith(("...", "-", ",")):
        return True
    words = re.findall(r"[a-z']+", text.lower())
    return bool(words) and words[-1] in DANGLING


def is_goodbye(text: str) -> bool:
    cleaned = re.sub(r"[^a-z' ]", "", text.lower()).strip()
    cleaned = re.sub(r"\b(kale|cale|kail)\b", "", cleaned).strip()
    return bool(GOODBYES.fullmatch(cleaned))


class Listener:
    def __init__(self, mic, transcribe, respond, speak, chime,
                 clap=None, wake=None, use_name=False, is_for_kale=None,
                 is_speech=None, filler=None, log=print, status=lambda text: None):
        self.mic = mic
        self.transcribe = transcribe      # audio -> text (Whisper)
        self.respond = respond            # text -> Kale's reply (fast path / brain)
        self.speak = speak                # (text, on_first_audio) -> None
        self.chime = chime
        self.clap = clap
        self.wake = wake
        self.use_name = use_name
        self.is_for_kale = is_for_kale or intent.is_for_kale
        self.is_speech = is_speech        # SpeechDetector (None = judge by loudness)
        self.filler = filler              # says "hmm, one sec" if thinking takes a while
        self.log = log                    # the conversation ("You: ...", "Kale: ...")
        self.status = status              # what Kale is doing right now (for the window)
        self.dashcam = ears.DashCam()
        self.wake_event = threading.Event()   # the "point up" gesture sets this
        self.typed = queue.Queue()            # messages typed into Kale's window
        self.threshold = settings.MIN_SPEECH_LEVEL
        self.utterance = []
        self.quiet = 0

    def calibrate(self):
        self.status("Measuring the room...")
        self.threshold = ears.measure_room(self.mic)
        self.log(f"[ears] room measured, speech level set to {self.threshold:.3f}")
        if self.threshold > 0.15:
            self.log("[ears] Your mic is too loud or the room is noisy, so I won't be able to tell when "
                     "you stop talking. Turn the input volume down (Menu > Sound > Input) and restart me.")

    def run_forever(self, stop_event=None):
        self.status("Listening")
        while not (stop_event and stop_event.is_set()):
            if not self.typed.empty():
                self._answer(self.typed.get_nowait(), time.monotonic(), 0.0, "typed")
                self._reset()
            block = self.mic.read(timeout=0.2)
            if block is not None:
                self.step(block)
            elif self.wake_event.is_set():
                self.step(np.zeros(settings.BLOCK, dtype=np.int16))

    def step(self, block):
        """Deals with one 80 ms block while waiting. Returns what woke Kale, or None."""
        self.dashcam.add(block)
        if self.wake_event.is_set():
            self.wake_event.clear()
            return self._listen_for_command("gesture")
        if self.clap and self.clap.feed(block):
            return self._listen_for_command("clap")
        if self.wake and self.wake.feed(block):
            return self._wake_word()
        if self.use_name:
            return self._name_check(block)
        return None

    # --- the different ways in -------------------------------------------------

    def _listen_for_command(self, trigger):
        """Clap, gesture, or just "Yo Kale?": chime, then listen for the command."""
        self.log(f"[woken by: {trigger}]")
        self.status("Listening to you...")
        self.chime()
        heard = self._hear(before=[])
        if heard:
            self._answer(*heard, trigger)
            self._follow_up()
        self._reset()
        return trigger

    def _wake_word(self):
        """The wake word heard "Kale". Record the rest of the sentence (plus the few
        seconds before, for "wait, Kale, ..."), then check it was meant for Kale."""
        self.status("Listening to you...")
        heard = self._hear(before=self.dashcam.take())
        if not heard:
            self._reset()
            return None
        return self._named(*heard, trigger="wakeword")

    def _name_check(self, block):
        """Name-anywhere mode: transcribe each thing said, act if it's for Kale."""
        loud = self.is_speech(block) if self.is_speech else ears.level(block) > self.threshold
        if not loud and not self.utterance:
            return None
        if not self.utterance:
            self.utterance = list(self.dashcam.blocks)[-4:-1]  # a bit from just before
        self.utterance.append(block)
        self.quiet = 0 if loud else self.quiet + 1
        finished = self.quiet >= settings.SILENCE_TO_STOP * BLOCKS_PER_SECOND
        too_long = len(self.utterance) >= settings.MAX_RECORD_SECONDS * BLOCKS_PER_SECOND
        if not (finished or too_long):
            return None
        audio = np.concatenate(self.utterance).astype(np.float32) / 32768
        self.utterance, self.quiet = [], 0
        if len(audio) < 0.4 * settings.SAMPLE_RATE:
            return None  # a cough, a bang
        heard_at = time.monotonic()
        text = self.transcribe(audio)
        if not text or not intent.mentions_kale(text):
            return None
        return self._named(text, heard_at, time.monotonic() - heard_at, trigger="name")

    def _named(self, text, heard_at, transcribe_s, trigger):
        """Someone said Kale's name. Answer only if it was said TO Kale."""
        if not intent.mentions_kale(text):
            # The wake word thought it heard "Kale", but Whisper says nobody said it:
            # a false alarm. Stay quiet (this is what makes the wake word safe).
            self._reset()
            return None
        if not self.is_for_kale(text):
            self.log(f"(heard \"{text}\" - not for me)")
            self._reset()
            return None
        if only_the_name(text):
            return self._listen_for_command(trigger)
        self.log(f"[woken by: {trigger}]")
        self._answer(text, heard_at, transcribe_s, trigger)
        self._follow_up()
        self._reset()
        return trigger

    # --- hearing, answering, carrying on -------------------------------------------

    def _record(self, before=(), wait_for_speech: float = 5.0):
        return ears.record_until_silence(self.mic, self.threshold, before=before,
                                         wait_for_speech=wait_for_speech, is_speech=self.is_speech)

    def _hear(self, before, wait_for_speech: float = 5.0):
        """Records until you stop, then transcribes. Returns (text, heard_at, transcribe_s) or None."""
        audio = self._record(before, wait_for_speech)
        if audio is None:
            self.log("(heard nothing)")
            return None
        self.status("Thinking...")
        heard_at = time.monotonic()
        text = self.transcribe(audio)
        if text and sounds_unfinished(text):
            # "What's the..." - give them a moment to finish the thought
            self.status("Listening to you...")
            more = self._record(wait_for_speech=settings.UNFINISHED_WAIT)
            if more is not None:
                self.status("Thinking...")
                audio = np.concatenate([audio, more])
                text = self.transcribe(audio)
            heard_at = time.monotonic()
        if not text:
            self.log("(couldn't make that out)")
            return None
        return text, heard_at, time.monotonic() - heard_at

    def _answer(self, text, heard_at, transcribe_s, trigger):
        self.log(f"You: {text}")
        self.status("Thinking...")
        think_start = time.monotonic()
        # If the answer takes a while, say "hmm, one sec" so it doesn't feel like a dead silence
        timer = threading.Timer(settings.FILLER_AFTER, self.filler) if self.filler else None
        if timer:
            timer.daemon = True
            timer.start()
        reply = self.respond(text)
        if timer:
            timer.cancel()
        think_s = time.monotonic() - think_start
        self.log(f"Kale: {reply}")
        self.status("Speaking...")
        first_audio = {}
        self.speak(reply, on_first_audio=lambda: first_audio.setdefault("t", time.monotonic()))
        response_s = first_audio.get("t", time.monotonic()) - heard_at
        save_metrics(trigger, transcribe_s, think_s, response_s)
        self.mic.flush()  # don't hear Kale's own voice as a follow-up

    def _follow_up(self):
        """Keeps listening for a few seconds after answering, so you can carry on
        talking. Silence, "cheers" or "that's all" ends the conversation."""
        for _ in range(settings.FOLLOW_UP_LIMIT):
            if settings.FOLLOW_UP_SECONDS <= 0:
                return
            self.status("Still listening...")
            audio = self._record(wait_for_speech=settings.FOLLOW_UP_SECONDS)
            if audio is None:
                return
            self.status("Thinking...")
            heard_at = time.monotonic()
            text = self.transcribe(audio)
            if not text:
                return
            if is_goodbye(text):
                self.log(f"You: {text}")
                return
            self._answer(text, heard_at, time.monotonic() - heard_at, "follow-up")

    def _reset(self):
        """Forget what the mic heard (including Kale itself) and start waiting again."""
        self.mic.flush()
        self.dashcam.take()
        self.utterance, self.quiet = [], 0
        if self.clap:
            self.clap.reset()
        if self.wake:
            self.wake.reset()
        self.status("Listening")


def save_metrics(trigger, transcribe_s, think_s, response_s):
    """Logs timings to ~/.kale/metrics.csv (for the README's metrics table)."""
    settings.KALE_HOME.mkdir(parents=True, exist_ok=True)
    path = settings.KALE_HOME / "metrics.csv"
    new = not path.exists()
    with open(path, "a", newline="") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(["time", "trigger", "transcribe_s", "think_s", "response_s"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), trigger,
                         f"{transcribe_s:.2f}", f"{think_s:.2f}", f"{response_s:.2f}"])
