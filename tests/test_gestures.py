# test_gestures.py - gestures only fire when held, and not twice in a row.
import pytest

from gestures import MODEL_FILE, GestureTracker


def feed(tracker, frames, start=0.0, fps=6):
    fired = []
    for i, (gesture, score) in enumerate(frames):
        action = tracker.update(gesture, score, now=start + i / fps)
        if action:
            fired.append(action)
    return fired


def test_held_fist_closes_tab_once():
    assert feed(GestureTracker(), [("Closed_Fist", 0.9)] * 10) == ["close_tab"]


def test_quick_flash_does_nothing():
    frames = [("Closed_Fist", 0.9)] * 2 + [("None", 0.0)] * 3 + [("Closed_Fist", 0.9)] * 2
    assert feed(GestureTracker(), frames) == []


def test_unsure_guesses_are_ignored():
    assert feed(GestureTracker(), [("Thumb_Up", 0.4)] * 10) == []


def test_same_gesture_needs_a_cooldown():
    tracker = GestureTracker()
    frames = [("Thumb_Up", 0.9)] * 4 + [("None", 0.0)] + [("Thumb_Up", 0.9)] * 4
    assert feed(tracker, frames) == ["volume_up"]               # second one too soon
    assert feed(tracker, [("Thumb_Up", 0.9)] * 4, start=5) == ["volume_up"]


def test_different_gestures_each_fire():
    frames = [("Thumb_Up", 0.9)] * 4 + [("Victory", 0.9)] * 4
    assert feed(GestureTracker(), frames) == ["volume_up", "next_track"]


def test_unmapped_gesture_does_nothing():
    assert feed(GestureTracker(), [("ILoveYou", 0.95)] * 10) == []


@pytest.mark.models
def test_real_model_loads():
    if not MODEL_FILE.exists():
        pytest.skip("gesture model not downloaded")
    import numpy as np

    from gestures import load_recognizer, top_gesture
    mp, recognizer = load_recognizer()
    blank = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.full((240, 320, 3), 128, np.uint8))
    assert top_gesture(recognizer.recognize_for_video(blank, 1000)) == ("None", 0.0)
    recognizer.close()
