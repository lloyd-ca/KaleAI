# test_intent.py - "to Kale" vs "about Kale".
import intent
import train_intent


def test_training_scores_well_on_unseen_sentences(tmp_path, monkeypatch):
    monkeypatch.setattr(train_intent, "MODEL_FILE", tmp_path / "intent.joblib")
    actual, predicted = train_intent.main(quiet=True)
    accuracy = sum(a == p for a, p in zip(actual, predicted)) / len(actual)
    assert accuracy > 0.8


def test_obvious_cases(tmp_path, monkeypatch):
    monkeypatch.setattr(train_intent, "MODEL_FILE", tmp_path / "intent.joblib")
    train_intent.main(quiet=True)
    monkeypatch.setattr(intent, "MODEL_FILE", tmp_path / "intent.joblib")
    monkeypatch.setattr(intent, "_model", None)
    assert intent.is_for_kale("Wait Kale, what have I got tomorrow?")
    assert intent.is_for_kale("Yo Kale open Firefox")
    assert not intent.is_for_kale("I was telling Tom about Kale yesterday")
    assert not intent.is_for_kale("I asked Kale to open Spotify earlier")


def test_no_name_means_not_for_kale():
    assert not intent.is_for_kale("what time is it")


def test_without_a_trained_model_the_name_must_come_first(tmp_path, monkeypatch):
    monkeypatch.setattr(intent, "MODEL_FILE", tmp_path / "missing.joblib")
    monkeypatch.setattr(intent, "_model", None)
    assert intent.is_for_kale("Kale, what time is it")
    assert not intent.is_for_kale("I built Kale myself")
