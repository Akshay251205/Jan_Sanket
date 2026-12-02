"""Local Hindi and Hinglish sentiment models trained from supplied data."""
import csv
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

from backend.app.core.config import ROOT_DIR


_SENTIMENT_DIR = ROOT_DIR / "datasets" / "processed" / "sentiment"
_HINGLISH_VALIDATION_SIZE = 0.2
_HINGLISH_SPLIT_SEED = 42
_LABELS = {"Negative", "Neutral", "Positive"}


def _rows(filename: str) -> list[dict[str, str]]:
    with (_SENTIMENT_DIR / filename).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def _validated_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    validated = []
    for row in rows:
        text = row["text"].strip()
        label = row["sentiment"].strip().title()
        if not text or label not in _LABELS:
            raise ValueError("Sentiment data contains an empty text or unsupported label.")
        validated.append({"text": text, "sentiment": label})
    return validated


@lru_cache(maxsize=1)
def _hinglish_splits() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    unique_rows: dict[str, dict[str, str]] = {}
    for row in _validated_rows(_rows("hinglish_sentiment.csv")):
        key = " ".join(row["text"].casefold().split())
        existing = unique_rows.get(key)
        if existing and existing["sentiment"] != row["sentiment"]:
            raise ValueError("Duplicate Hinglish text has conflicting sentiment labels.")
        unique_rows.setdefault(key, row)

    rows = list(unique_rows.values())
    if len(rows) < 6:
        raise ValueError("The Hinglish sentiment dataset is too small to split.")
    train_rows, validation_rows = train_test_split(
        rows,
        test_size=_HINGLISH_VALIDATION_SIZE,
        random_state=_HINGLISH_SPLIT_SEED,
        stratify=[row["sentiment"] for row in rows],
    )
    return train_rows, validation_rows


def _character_word_features() -> FeatureUnion:
    return FeatureUnion([
        ("char", TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 5),
            min_df=2,
            sublinear_tf=True,
        )),
        ("word", TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            min_df=2,
            sublinear_tf=True,
            token_pattern=r"(?u)\b\w+\b",
        )),
    ])


def _fit_model(rows: list[dict[str, str]], features: TfidfVectorizer | FeatureUnion) -> Pipeline:
    model = Pipeline([
        ("tfidf", features),
        ("classifier", LogisticRegression(
            max_iter=600,
            random_state=42,
            class_weight="balanced",
            solver="liblinear",
        )),
    ])
    model.fit([row["text"] for row in rows], [row["sentiment"] for row in rows])
    return model


@lru_cache(maxsize=1)
def hindi_sentiment_model() -> Pipeline:
    rows = _validated_rows(_rows("hindi_sentiment_train.csv"))
    return _fit_model(rows, TfidfVectorizer(
        analyzer="char",
        ngram_range=(2, 5),
        min_df=2,
        sublinear_tf=True,
    ))


@lru_cache(maxsize=1)
def hinglish_sentiment_model() -> Pipeline:
    train_rows, _ = _hinglish_splits()
    return _fit_model(train_rows, _character_word_features())


@lru_cache(maxsize=1)
def mixed_sentiment_model() -> Pipeline:
    hindi_rows = _validated_rows(_rows("hindi_sentiment_train.csv"))
    hinglish_rows, _ = _hinglish_splits()
    return _fit_model(hindi_rows + hinglish_rows, _character_word_features())


def _predict(model: Pipeline, text: str, method: str, limitations: str) -> dict[str, object]:
    probabilities = model.predict_proba([text])[0]
    classes = model.named_steps["classifier"].classes_
    index = int(probabilities.argmax())
    return {
        "label": str(classes[index]),
        "confidence": round(float(probabilities[index]), 3),
        "method": method,
        "limitations": limitations,
    }


def predict_hindi_sentiment(text: str) -> dict[str, object]:
    return _predict(
        hindi_sentiment_model(),
        text,
        "Hindi character (2-5 gram) TF-IDF + Logistic Regression (supplied training split)",
        "General-domain Hindi sentiment, not civic-complaint ground truth; use as advisory guidance only.",
    )


def predict_hinglish_sentiment(text: str) -> dict[str, object]:
    return _predict(
        hinglish_sentiment_model(),
        text,
        "Hinglish character+word TF-IDF + Logistic Regression (deduplicated supplied training split)",
        "General-domain Hinglish sentiment, not civic-complaint ground truth; use as advisory guidance only.",
    )


def predict_mixed_sentiment(text: str) -> dict[str, object]:
    return _predict(
        mixed_sentiment_model(),
        text,
        "Hindi/Hinglish character+word TF-IDF + Logistic Regression",
        "General-domain Hindi/Hinglish sentiment, not civic-complaint ground truth; use as advisory guidance only.",
    )


@lru_cache(maxsize=1)
def evaluate_hindi_sentiment() -> dict[str, object]:
    """Measure the Hindi specialist on the untouched supplied test split."""
    rows = _validated_rows(_rows("hindi_sentiment_test.csv"))
    labels = [row["sentiment"] for row in rows]
    predicted = hindi_sentiment_model().predict([row["text"] for row in rows])
    return {
        "model": "Hindi character (2-5 gram) TF-IDF + Logistic Regression",
        "training_data": "hindi_sentiment_train.csv (4,182 supplied training rows)",
        "evaluation_data": "hindi_sentiment_test.csv (523 supplied held-out rows)",
        "accuracy": round(float(accuracy_score(labels, predicted)), 4),
        "macro_f1": round(float(f1_score(labels, predicted, average="macro")), 4),
        "limitations": "General-domain Hindi sentiment only; it is not civic-complaint validation.",
    }


@lru_cache(maxsize=1)
def evaluate_hinglish_sentiment() -> dict[str, object]:
    """Measure the Hinglish specialist on its deterministic validation split."""
    train_rows, validation_rows = _hinglish_splits()
    labels = [row["sentiment"] for row in validation_rows]
    predicted = hinglish_sentiment_model().predict([row["text"] for row in validation_rows])
    return {
        "model": "Hinglish character+word TF-IDF + Logistic Regression",
        "training_data": f"hinglish_sentiment.csv ({len(train_rows)} deduplicated training rows)",
        "evaluation_data": f"hinglish_sentiment.csv ({len(validation_rows)} reserved validation rows)",
        "split": "Stratified 80/20 validation split after case-insensitive whitespace deduplication (random_state=42)",
        "accuracy": round(float(accuracy_score(labels, predicted)), 4),
        "macro_f1": round(float(f1_score(labels, predicted, average="macro")), 4),
        "limitations": "General-domain Hinglish validation only; this split is not an independent civic-complaint test.",
    }
