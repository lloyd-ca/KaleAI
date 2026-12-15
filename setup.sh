#!/usr/bin/env bash
# setup.sh - installs everything Kale needs. Run it from the kale folder:
#     bash setup.sh
# Safe to run again: it skips anything that's already done.
set -eo pipefail
cd "$(dirname "$0")"

echo "== 1/5 System bits (asks for your laptop password) =="
# libportaudio2 = lets Python use the mic/speakers, python3-tk = Kale's window,
# xdotool = sees windows and presses Ctrl+W, playerctl = play/pause/skip,
# pulseaudio-utils = volume
sudo apt-get install -y libportaudio2 xdotool playerctl pulseaudio-utils python3-tk

echo "== 2/5 Python packages (a few minutes) =="
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# openWakeWord asks for tflite-runtime, which doesn't exist for Python 3.12.
# Kale uses its ONNX models instead, so install it without that one.
pip install --no-deps openwakeword==0.6.0

echo "== 3/5 AI models (about 150 MB, saved in models/) =="
mkdir -p models
python -m piper_tts.download_voices --data-dir models en_GB-northern_english_male-medium
# openWakeWord's shared sound-feature models (Kale's own wake word sits on top of these)
python -c "from openwakeword.utils import download_models; download_models(['__features_only__'])"
python -c "from faster_whisper import WhisperModel; WhisperModel('tiny.en', device='cpu', compute_type='int8')"
python - <<'PY'
import pathlib, urllib.request
target = pathlib.Path("models/gesture_recognizer.task")
if not target.exists():
    urllib.request.urlretrieve("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
                               "gesture_recognizer/float16/latest/gesture_recognizer.task", target)
PY

echo "== 4/5 Training the 'to Kale or about Kale' classifier =="
python train_intent.py

echo "== 5/5 Running the tests =="
python -m pytest -q

echo
echo "All set. Next:  source .venv/bin/activate  then  python kale.py --voice"
