# kale.py - start Kale.
#
#   python kale.py                  type to Kale
#   python kale.py --voice          press Enter, then talk
#   python kale.py --listen         hands-free in the terminal: clap, "yo Kale", gestures
#   python kale.py --window         hands-free in Kale's own window (what the icon starts)
#   add --gestures                  to turn on webcam gestures too
#   python kale.py --stats          how fast Kale has been (for the README)
import argparse
import csv
import threading
import traceback
from datetime import datetime

import fastpath
import memory
import settings


def reply(command):
    """Offline answers, for when the brain can't be reached (from Stage 0)."""
    command = command.lower().strip(" .!?")

    if command in ("hello", "hi", "yo"):
        return "Alright! What do you need?"
    elif command == "time":
        return "It's " + datetime.now().strftime("%H:%M")
    elif command == "date":
        return "It's " + datetime.now().strftime("%A %d %B")
    elif command == "who are you":
        return "I'm Kale, Mk1. Still learning."
    else:
        return "Not quite there yet."


def answer(text: str, log=print) -> str:
    """Kale's reply to anything: fast path first, then the brain, then offline."""
    result = fastpath.handle(text)
    if result is None:
        try:
            import brain
            result = brain.think(text)
        except Exception as problem:
            log(f"[offline: {type(problem).__name__}: {str(problem)[:120]}]")
            result = reply(text)
    memory.log_exchange(text, result)
    return result


def ram_mb() -> int:
    """How much memory Kale is using right now (for the README metrics)."""
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS"):
                return int(line.split()[1]) // 1024
    return 0


def start_activity_watcher():
    if settings.TRACK_ACTIVITY:
        from activity import ActivityWatcher
        ActivityWatcher().start()


def start_gestures(on_wake=None, log=print):
    import tools
    from gestures import GestureWatcher

    def on_action(action):
        if action == "wake_kale":
            if on_wake:
                on_wake()
            return
        log(f"[gesture] {action}: {tools.GESTURE_ACTIONS[action]()}")

    watcher = GestureWatcher(on_action)
    watcher.start()
    watcher.ready.wait(timeout=30)
    log(f"[gestures] {watcher.problem}" if watcher.problem else "[gestures] webcam on")
    return watcher


def text_mode():
    print("Kale online. Type 'bye' to quit.")
    while True:
        command = input("You: ")
        if command.lower().strip() == "bye":
            print("Kale: In a bit.")
            break
        if command.strip():
            print("Kale:", answer(command))


def push_to_talk_mode():
    import ears
    import voice

    voice.load()
    print("[ears] loading Whisper...")
    transcribe = ears.Transcriber()
    is_speech = ears.SpeechDetector()
    mic = ears.Mic()
    mic.start()
    print("[ears] measuring the room, stay quiet for a second...")
    threshold = ears.measure_room(mic)
    print(f"Kale online ({ram_mb()} MB of RAM). Press Enter and talk, type instead, or 'bye' to quit.")
    voice.speak("Kale Mk1, online.")
    while True:
        typed = input("\n[Enter = talk] ")
        if typed.strip().lower() == "bye":
            voice.speak("In a bit.")
            break
        if typed.strip():
            text = typed
        else:
            voice.chime()
            mic.flush()
            print("(listening...)")
            audio = ears.record_until_silence(mic, threshold, is_speech=is_speech)
            if audio is None:
                print("(heard nothing)")
                continue
            text = transcribe(audio)
            if not text:
                print("(couldn't make that out)")
                continue
        print("You:", text)
        result = answer(text)
        print("Kale:", result)
        voice.speak(result)
        mic.flush()
    mic.stop()


def build_listener(log=print, status=lambda text: None):
    """Loads everything hands-free Kale needs (takes a few seconds)."""
    import ears
    import voice
    from clap import ClapDetector
    from listen import Listener

    status("Loading voice...")
    voice.load()
    status("Loading ears...")
    log("[ears] loading Whisper...")
    transcribe = ears.Transcriber()
    is_speech = ears.SpeechDetector()
    wake = None
    if "wakeword" in settings.ACTIVATION:
        from wakeword import WakeWord
        try:
            wake = WakeWord()
            log('[wake word] say "yo Kale" or "hey Kale"')
        except FileNotFoundError as problem:
            log(f"[wake word] off: {problem}")
    mic = ears.Mic()
    mic.start()
    listener = Listener(
        mic=mic, transcribe=transcribe, speak=voice.speak, chime=voice.chime,
        respond=lambda text: answer(text, log=log),
        clap=ClapDetector() if "clap" in settings.ACTIVATION else None,
        wake=wake, use_name="name" in settings.ACTIVATION, is_speech=is_speech, filler=voice.filler,
        log=log, status=status,
    )
    log("[ears] measuring the room, stay quiet for a second...")
    listener.calibrate()
    return listener, mic


def listen_mode(use_gestures: bool):
    import voice
    listener, mic = build_listener()
    if use_gestures:
        start_gestures(on_wake=listener.wake_event.set)
    print(f"Kale online and listening ({ram_mb()} MB of RAM). Ctrl+C to stop.")
    voice.speak("Kale Mk1, online.")
    mic.flush()
    try:
        listener.run_forever()
    except KeyboardInterrupt:
        print("\nKale: In a bit.")
        mic.stop()


def window_mode(use_gestures: bool):
    """Kale in its own window. The window runs here; Kale runs in the background."""
    from window import KaleWindow
    stop = threading.Event()
    running = {}

    def typed(text):
        if "listener" in running:
            running["listener"].typed.put(text)
        else:
            window.log("(still starting up, give me a second)")

    window = KaleWindow(on_typed=typed, on_close=stop.set)

    def background():
        try:
            import voice
            listener, mic = build_listener(log=window.log, status=window.status)
            running["listener"] = listener
            if use_gestures:
                start_gestures(on_wake=listener.wake_event.set, log=window.log)
            window.log(f"Kale online ({ram_mb()} MB of RAM)")
            voice.speak("Kale Mk1, online.")
            mic.flush()
            listener.run_forever(stop)
            mic.stop()
        except Exception as problem:
            traceback.print_exc()  # full details go to ~/.kale/kale.log
            window.status("Something went wrong")
            window.log(f"[error] {type(problem).__name__}: {problem}")

    threading.Thread(target=background, daemon=True).start()
    window.run()


def show_stats():
    path = settings.KALE_HOME / "metrics.csv"
    if not path.exists():
        print("No timings yet. Talk to Kale in --voice or --listen mode first.")
        return
    with open(path) as f:
        rows = list(csv.DictReader(f))

    def average(column, subset):
        values = [float(r[column]) for r in subset]
        return sum(values) / len(values)

    print(f"{len(rows)} spoken commands timed.\n")
    print(f"{'trigger':<10} {'count':>5} {'hearing':>8} {'thinking':>9} {'you stop -> Kale speaks':>24}")
    for trigger in sorted({r["trigger"] for r in rows}):
        subset = [r for r in rows if r["trigger"] == trigger]
        print(f"{trigger:<10} {len(subset):>5} {average('transcribe_s', subset):>7.2f}s "
              f"{average('think_s', subset):>8.2f}s {average('response_s', subset):>23.2f}s")


def main():
    parser = argparse.ArgumentParser(description="Kale Mk1")
    parser.add_argument("--voice", action="store_true", help="press Enter, then talk")
    parser.add_argument("--listen", action="store_true", help="hands-free listening")
    parser.add_argument("--window", action="store_true", help="hands-free, in Kale's own window")
    parser.add_argument("--gestures", action="store_true", help="webcam gestures")
    parser.add_argument("--stats", action="store_true", help="show response times")
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv()  # API key and calendar links from .env

    if args.stats:
        return show_stats()
    start_activity_watcher()
    if args.window:
        window_mode(args.gestures)
    elif args.listen:
        listen_mode(args.gestures)
    else:
        if args.gestures:
            start_gestures()
        if args.voice:
            push_to_talk_mode()
        else:
            text_mode()


if __name__ == "__main__":
    main()
