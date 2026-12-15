# intent.py - decides if a sentence with "Kale" in it is meant FOR Kale.
#
# "Wait Kale, what time is it?" -> yes, answer it
# "I was telling Tom about Kale" -> no, stay quiet
import re

import settings

MODEL_FILE = settings.MODELS_DIR / "intent.joblib"
_model = None


def mentions_kale(text: str) -> bool:
    words = re.findall(r"[a-z]+", text.lower())
    return any(word in settings.NAME_WORDS for word in words)


def is_for_kale(text: str) -> bool:
    global _model
    if not mentions_kale(text):
        return False
    if _model is None and MODEL_FILE.exists():
        import joblib
        _model = joblib.load(MODEL_FILE)
    if _model is None:
        # No trained model yet: only count it if the name comes first.
        first = re.findall(r"[a-z]+", text.lower())[:2]
        return any(word in settings.NAME_WORDS for word in first)
    return _model.predict([text])[0] == "to_kale"
