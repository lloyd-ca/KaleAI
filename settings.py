# settings.py - every number you might want to tweak, in one place.
# Change things here, not deep inside the other files.
import os
from pathlib import Path

# --- Who Kale works for -------------------------------------------------
USER_NAME = "Lloyd"
PERSONALITY_STYLE = "friendly"  # "friendly" (warm, patient, clear) or "butler" (dry and sarcastic)

# --- Where Kale keeps its files ---------------------------------------------
# Memory, activity log, calendar cache and timing metrics live here, on this
# laptop only. (KALE_HOME can be changed for tests.)
KALE_HOME = Path(os.getenv("KALE_HOME", Path.home() / ".kale"))
PROJECT_DIR = Path(__file__).resolve().parent
MODELS_DIR = PROJECT_DIR / "models"

# --- Brain ------------------------------------------------------------------
MODEL = "gemini-3.1-flash-lite"
THINKING_LEVEL = "low"          # Gemini 3 defaults to "high", which is slow
RECENT_CHAT_LINES = 6           # past exchanges Kale is reminded of on startup

# --- Voice out (Piper) ------------------------------------------------------
VOICE_NAME = "en_GB-northern_english_male-medium"
VOICE_SPEED = 1.08              # below 1 = faster, above 1 = slower (a touch slower is clearer)
ACK_SOUND = True                # little chime the moment Kale is triggered

# --- Ears (microphone + Whisper) --------------------------------------------
SAMPLE_RATE = 16000             # Whisper and the wake word both want 16 kHz
BLOCK = 1280                    # 80 ms of audio per block
MIC_DEVICE = None               # None = system default; set a number to pick a mic
WHISPER_MODEL = "tiny.en"       # "base.en" is more accurate but slower
BUFFER_SECONDS = 4              # the "dashcam": audio kept from before a trigger
SILENCE_TO_STOP = 1.5           # seconds of quiet that means you've finished (lower to 1.0 for snappier,
                                # raise to 2.0 for people who need longer to find their words)
SPEECH_CONFIDENCE = 0.5         # how sure the speech detector must be that it's a voice (0-1)
UNFINISHED_WAIT = 2.5           # if you trail off ("what's the..."), wait this long for the rest
FILLER_AFTER = 1.2              # if thinking takes longer than this, Kale says "hmm, one sec"
MAX_RECORD_SECONDS = 12
NOISE_MULTIPLIER = 3.0          # speech must be this many times louder than the room
MIN_SPEECH_LEVEL = 0.01         # never treat anything quieter than this as speech

# --- Activation (how you wake Kale up) --------------------------------------
# Used in --listen mode. Any mix of: "clap", "wakeword", "name"
#   clap     = double clap
#   wakeword = "yo Kale" / "hey Kale" / "wait, Kale, ..." (Kale's own small wake word model)
#   name     = Whisper listens to EVERYTHING for "Kale" (much heavier on the CPU)
ACTIVATION = ["clap", "wakeword"]
CLAP_SENSITIVITY = 1.0          # higher = triggers on quieter claps
WAKEWORD_THRESHOLD = 0.5        # 0-1, higher = fewer false triggers, lower = hears you more easily
FOLLOW_UP_SECONDS = 6           # after answering, keep listening this long for a follow-up (0 = off)
FOLLOW_UP_LIMIT = 10            # most follow-ups in a row before going back to sleep
NAME_WORDS = ["kale", "cale", "kail", "kayle", "cail"]  # how Whisper may spell "Kale"

# --- Noticing what you do -----------------------------------------------------
TRACK_ACTIVITY = True           # log which app/window is open (stays on this laptop)
SHARE_CURRENT_WINDOW = True     # tell the brain which window is open when you talk to Kale
ACTIVITY_CHECK_SECONDS = 5
ACTIVITY_KEEP_DAYS = 7
# Window titles containing any of these are logged as "(private)"
ACTIVITY_PRIVATE_WORDS = ["private", "incognito", "bank", "password", "nhs"]

# --- Calendar -----------------------------------------------------------------
# Put your calendar links (ICS / webcal) in .env as CALENDAR_URLS=link1,link2
CALENDAR_REFRESH_MINUTES = 15
TIMEZONE = "Europe/London"

# --- Webcam gestures ------------------------------------------------------------
CAMERA_INDEX = 0
CAMERA_WIDTH, CAMERA_HEIGHT = 320, 240
GESTURE_FPS = 6
GESTURE_HOLD_FRAMES = 4         # gesture must be held this many frames (~0.7 s)
GESTURE_MIN_SCORE = 0.6
GESTURE_COOLDOWN = 2.0          # seconds before the same gesture can fire again
# MediaPipe gesture name -> action name in tools.GESTURE_ACTIONS
GESTURES = {
    "Closed_Fist": "close_tab",
    "Open_Palm": "play_pause",
    "Thumb_Up": "volume_up",
    "Thumb_Down": "volume_down",
    "Victory": "next_track",
    "Pointing_Up": "wake_kale",
}
