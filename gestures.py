# gestures.py - control the laptop with hand gestures through the webcam.
#
# MediaPipe's Gesture Recognizer (a small offline AI) looks at each webcam
# frame and says which gesture it sees: Closed_Fist, Open_Palm, Thumb_Up,
# Thumb_Down, Victory, Pointing_Up, ILoveYou or None. settings.GESTURES maps
# those to actions. To stop accidents, a gesture only counts once it's been
# held steady for a moment, and it can't fire again straight away.
#
# Run `python gestures.py` to test it on its own.
import threading
import time

import settings

MODEL_FILE = settings.MODELS_DIR / "gesture_recognizer.task"


class GestureTracker:
    """Pure logic, no camera: turns a stream of (gesture, score) guesses into
    actions, only when a gesture is held steady."""

    def __init__(self):
        self.current = None
        self.frames = 0
        self.fired = False                  # already fired for this hold
        self.last_fired = {}                # gesture -> time it last fired

    def update(self, gesture: str, score: float, now: float):
        if score < settings.GESTURE_MIN_SCORE or gesture not in settings.GESTURES:
            gesture = None
        if gesture != self.current:         # new gesture (or hand dropped): start counting again
            self.current, self.frames, self.fired = gesture, 0, False
        if gesture is None:
            return None
        self.frames += 1
        cooled_down = now - self.last_fired.get(gesture, -1e9) >= settings.GESTURE_COOLDOWN
        if self.frames >= settings.GESTURE_HOLD_FRAMES and not self.fired and cooled_down:
            self.fired = True
            self.last_fired[gesture] = now
            return settings.GESTURES[gesture]
        return None


def load_recognizer():
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    options = vision.GestureRecognizerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL_FILE)),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
    )
    return mp, vision.GestureRecognizer.create_from_options(options)


def top_gesture(result):
    """The most likely gesture in a MediaPipe result, as (name, score)."""
    if not result.gestures:
        return "None", 0.0
    best = result.gestures[0][0]
    return best.category_name, best.score


class GestureWatcher(threading.Thread):
    """Runs in the background: webcam -> gesture -> on_action(action_name)."""

    def __init__(self, on_action):
        super().__init__(daemon=True)
        self.on_action = on_action
        self.stop_event = threading.Event()
        self.ready = threading.Event()
        self.problem = None

    def run(self):
        import cv2
        if not MODEL_FILE.exists():
            self.problem = "gesture model missing - run setup.sh"
            self.ready.set()
            return
        mp, recognizer = load_recognizer()
        camera = cv2.VideoCapture(settings.CAMERA_INDEX)
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, settings.CAMERA_WIDTH)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.CAMERA_HEIGHT)
        if not camera.isOpened():
            self.problem = "couldn't open the webcam"
            self.ready.set()
            return
        self.ready.set()
        tracker = GestureTracker()
        gap = 1 / settings.GESTURE_FPS
        try:
            while not self.stop_event.is_set():
                started = time.monotonic()
                ok, frame = camera.read()
                if not ok:
                    time.sleep(0.5)
                    continue
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = recognizer.recognize_for_video(image, int(started * 1000))
                action = tracker.update(*top_gesture(result), now=started)
                if action:
                    self.on_action(action)
                time.sleep(max(0.0, gap - (time.monotonic() - started)))
        finally:
            camera.release()
            recognizer.close()


if __name__ == "__main__":
    import tools

    def show(action):
        print(f"gesture -> {action}")
        if action in tools.GESTURE_ACTIONS:
            print("   ", tools.GESTURE_ACTIONS[action]())

    watcher = GestureWatcher(show)
    watcher.start()
    watcher.ready.wait()
    if watcher.problem:
        print("Problem:", watcher.problem)
    else:
        print("Watching for gestures (fist, palm, thumbs, peace, point up). Ctrl+C to stop.")
        try:
            while watcher.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            watcher.stop_event.set()
