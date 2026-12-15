# train_intent.py - trains Kale's "to Kale or about Kale?" classifier.
#
# Run:  python train_intent.py
# It prints precision, recall and a confusion matrix (put these in the README),
# then saves the model to models/intent.joblib.
#
# How it's tested fairly: whole sentence *templates* are held back for the test
# set, so it's scored on sentence shapes it has never seen, not near-copies.
import csv

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline, make_union

import settings

DATA = settings.PROJECT_DIR / "data" / "intent_examples.csv"
MODEL_FILE = settings.MODELS_DIR / "intent.joblib"


def build_model():
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), lowercase=True),                    # words and word pairs
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True), # bits of words (copes with Cale/Kail)
    )
    return make_pipeline(features, LogisticRegression(max_iter=1000, class_weight="balanced"))


def load_data():
    with open(DATA, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], [r["label"] for r in rows], [r["template"] for r in rows]


def main(quiet: bool = False):
    texts, labels, groups = load_data()
    split = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train, test = next(split.split(texts, labels, groups))
    model = build_model()
    model.fit([texts[i] for i in train], [labels[i] for i in train])
    predicted = model.predict([texts[i] for i in test])
    actual = [labels[i] for i in test]
    if not quiet:
        print(f"Trained on {len(train)} sentences, tested on {len(test)} unseen ones.\n")
        print(classification_report(actual, predicted, digits=3))
        print("Confusion matrix (rows = truth, columns = guess): about_kale, to_kale")
        print(confusion_matrix(actual, predicted, labels=["about_kale", "to_kale"]))

    final = build_model().fit(texts, labels)  # the saved model learns from everything
    settings.MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(final, MODEL_FILE)
    if not quiet:
        print(f"\nSaved to {MODEL_FILE}")
    return actual, list(predicted)


if __name__ == "__main__":
    main()
