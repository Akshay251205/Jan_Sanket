"""Validation-only comparisons for existing general-domain sentiment datasets."""
from __future__ import annotations

import unicodedata
from datetime import datetime, timezone

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from backend.app.nlp.civic import NEGATIVE, POSITIVE
from backend.app.nlp.preprocessing import tokenize
from backend.app.nlp.sentiment import (
    _character_word_features,
    _hinglish_splits,
    _rows,
    _validated_rows,
)


_LABELS = ["Negative", "Neutral", "Positive"]


def _normalized_key(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _hindi_train_validation() -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, int]]:
    train_rows = _validated_rows(_rows("hindi_sentiment_train.csv"))
    validation_rows = _validated_rows(_rows("hindi_sentiment_validation.csv"))
    validation_texts = {_normalized_key(row["text"]) for row in validation_rows}
    unique_train: dict[str, dict[str, str]] = {}
    duplicate_count = 0
    cross_split_exclusions = 0
    for row in train_rows:
        key = _normalized_key(row["text"])
        if key in validation_texts:
            cross_split_exclusions += 1
            continue
        existing = unique_train.get(key)
        if existing:
            if existing["sentiment"] != row["sentiment"]:
                raise ValueError("Duplicate Hindi training text has conflicting labels.")
            duplicate_count += 1
            continue
        unique_train[key] = row
    return list(unique_train.values()), validation_rows, {
        "supplied_training_rows": len(train_rows),
        "deduplicated_training_rows": len(unique_train),
        "duplicate_training_rows_removed": duplicate_count,
        "training_rows_excluded_for_validation_overlap": cross_split_exclusions,
        "validation_rows": len(validation_rows),
        "validation_duplicate_rows": len(validation_rows) - len(validation_texts),
    }


def _feature_union(language: str, mode: str):
    if mode == "word":
        return TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            min_df=2,
            sublinear_tf=True,
            token_pattern=r"(?u)\b\w+\b",
        )
    char_analyzer = "char" if language == "Hindi" else "char_wb"
    char = TfidfVectorizer(
        analyzer=char_analyzer,
        ngram_range=(2, 5),
        min_df=2,
        sublinear_tf=True,
    )
    if mode == "char":
        return char
    word = TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 2),
        min_df=2,
        sublinear_tf=True,
        token_pattern=r"(?u)\b\w+\b",
    )
    return FeatureUnion([("char", char), ("word", word)])


def _systems(language: str) -> dict[str, tuple[str, str]]:
    return {
        "lexical_baseline": (
            "Existing NEGATIVE/POSITIVE keyword-hit baseline",
            "lexical",
        ),
        "word_tfidf_logistic_regression": (
            "Word TF-IDF (1-2 grams) + balanced Logistic Regression",
            "word",
        ),
        "character_tfidf_logistic_regression": (
            f"Character TF-IDF (2-5 grams) + balanced Logistic Regression ({language} configuration)",
            "char",
        ),
        "combined_tfidf_logistic_regression": (
            "Combined word/character TF-IDF + balanced Logistic Regression",
            "combined",
        ),
        "combined_tfidf_linear_svm": (
            "Combined word/character TF-IDF + balanced LinearSVC",
            "combined_svm",
        ),
    }


def _make_model(language: str, mode: str) -> Pipeline:
    feature_mode = "combined" if mode == "combined_svm" else mode
    classifier = (
        LinearSVC(class_weight="balanced")
        if mode == "combined_svm"
        else LogisticRegression(
            max_iter=600,
            random_state=42,
            class_weight="balanced",
            solver="liblinear",
        )
    )
    return Pipeline([
        ("features", _feature_union(language, feature_mode)),
        ("classifier", classifier),
    ])


def _lexical_prediction(text: str) -> str:
    observed = set(tokenize(text))
    negative_hits = sum(token in NEGATIVE for token in observed)
    positive_hits = sum(token in POSITIVE for token in observed)
    if negative_hits > positive_hits:
        return "Negative"
    if positive_hits > negative_hits:
        return "Positive"
    return "Neutral"


def _metrics(expected: list[str], predicted: list[str]) -> dict[str, object]:
    matrix = confusion_matrix(expected, predicted, labels=_LABELS)
    per_class = {}
    f1_scores = []
    weighted_f1 = 0.0
    for index, label in enumerate(_LABELS):
        true_positive = int(matrix[index, index])
        support = int(matrix[index, :].sum())
        predicted_count = int(matrix[:, index].sum())
        precision = true_positive / predicted_count if predicted_count else 0.0
        recall = true_positive / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": support,
        }
        f1_scores.append(f1)
        weighted_f1 += f1 * support
    correct = sum(actual == prediction for actual, prediction in zip(expected, predicted))
    total = len(expected)
    return {
        "examples": total,
        "accuracy": round(correct / total, 4) if total else None,
        "macro_precision": round(
            sum(metric["precision"] for metric in per_class.values()) / len(_LABELS), 4,
        ),
        "macro_recall": round(
            sum(metric["recall"] for metric in per_class.values()) / len(_LABELS), 4,
        ),
        "macro_f1": round(sum(f1_scores) / len(_LABELS), 4),
        "weighted_f1": round(weighted_f1 / total, 4) if total else None,
        "per_class": per_class,
        "confusion_matrix_labels": _LABELS,
        "confusion_matrix": matrix.tolist(),
    }


def _evaluate_language(
    language: str,
    train_rows: list[dict[str, str]],
    validation_rows: list[dict[str, str]],
    split_metadata: dict[str, object],
) -> dict[str, object]:
    expected = [row["sentiment"] for row in validation_rows]
    systems = {}
    errors = {}
    for name, (description, mode) in _systems(language).items():
        if mode == "lexical":
            predicted = [_lexical_prediction(row["text"]) for row in validation_rows]
        else:
            model = _make_model(language, mode)
            model.fit(
                [row["text"] for row in train_rows],
                [row["sentiment"] for row in train_rows],
            )
            predicted = [str(label) for label in model.predict(
                [row["text"] for row in validation_rows]
            )]
        systems[name] = {
            "description": description,
            "metrics": _metrics(expected, predicted),
        }
        errors[name] = [
            {
                "validation_row": index + 1,
                "expected": actual,
                "predicted": guess,
                "error_type": (
                    "negative_positive_confusion"
                    if {actual, guess} == {"Negative", "Positive"}
                    else "other_sentiment_misclassification"
                ),
            }
            for index, (actual, guess) in enumerate(zip(expected, predicted))
            if actual != guess
        ]
    return {
        "training": split_metadata,
        "evaluation": {
            "split": "existing validation split only; held-out test split was not read",
            "selection_note": (
                "Validation metrics are exploratory and must not be reported as "
                "independent civic-domain performance."
            ),
        },
        "systems": systems,
        "errors": errors,
    }


def evaluate_sentiment_models() -> dict[str, object]:
    hindi_train, hindi_validation, hindi_meta = _hindi_train_validation()
    hinglish_train, hinglish_validation = _hinglish_splits()
    hindi_hinglish_metadata = {
        "supplied_rows": 2766,
        "deduplicated_training_rows": len(hinglish_train),
        "validation_rows": len(hinglish_validation),
        "split_method": (
            "casefolded/whitespace-deduplicated, stratified 80/20 split; random_state=42"
        ),
    }
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": (
            "Existing general-domain sentiment training/validation data only. "
            "No held-out test split was used for model comparison."
        ),
        "languages": {
            "Hindi": _evaluate_language(
                "Hindi", hindi_train, hindi_validation, hindi_meta,
            ),
            "Hinglish": _evaluate_language(
                "Hinglish", hinglish_train, hinglish_validation, hindi_hinglish_metadata,
            ),
        },
        "limitations": [
            "Both datasets are general-domain and do not establish civic complaint sentiment validity.",
            "The Hindi validation split contains cross-split normalized duplicates; those training rows were excluded.",
            "Near-duplicate/source-level overlap has not been measured.",
            "English has no supplied labelled sentiment dataset and is not included.",
            "No candidate model is deployed or selected from these validation results.",
        ],
    }
