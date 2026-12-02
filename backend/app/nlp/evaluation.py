"""Leakage-aware, read-only experiments for the supplied civic category data."""
from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from backend.app.core.config import ROOT_DIR
from backend.app.nlp.civic import classify_category


DATA_PATH = ROOT_DIR / "datasets" / "processed" / "civic_complaints" / "civic_complaints_labeled.csv"
DISPLAY_TO_LABEL = {
    "Water Supply": "water_supply",
    "Electricity": "electricity",
    "Healthcare": "healthcare",
    "Sanitation": "sanitation",
    "Roads/Transport": "roads_transport",
    "Ration/Aadhaar": "ration_aadhar",
}
REVIEW_LABEL = "Needs human review"


def load_civic_examples(path: Path = DATA_PATH) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    required = {
        "complaint_id", "text", "category", "language", "source_filename_reference",
    }
    if not rows or not required.issubset(rows[0]):
        raise ValueError(f"Civic category data must contain columns: {sorted(required)}")
    for row in rows:
        if not row["text"].strip() or not row["category"].strip():
            raise ValueError("Civic category data contains an empty text or label.")
    return rows


def source_groups(rows: list[dict[str, str]]) -> list[str]:
    groups = []
    for row in rows:
        stem = Path(row["source_filename_reference"]).stem
        match = re.fullmatch(r"(?P<category>.+)_(?P<ordinal>\d+)", stem)
        if not match or match.group("category") != row["category"]:
            raise ValueError(
                f"Cannot derive a source group for complaint {row['complaint_id']}."
            )
        # Keep corresponding Hindi/English ordinal examples in the same fold.
        groups.append(f"{match.group('category')}_{match.group('ordinal')}")
    return groups


def _vectorizers() -> tuple[TfidfVectorizer, TfidfVectorizer]:
    word = TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 2),
        min_df=1,
        sublinear_tf=True,
        token_pattern=r"(?u)\b\w+\b",
    )
    char = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 5),
        min_df=1,
        sublinear_tf=True,
    )
    return word, char


def _model_factories() -> dict[str, tuple[str, object]]:
    word, char = _vectorizers()
    combined_for_lr = FeatureUnion([("word", word), ("char", char)])
    word_svm, char_svm = _vectorizers()
    combined_for_svm = FeatureUnion([("word", word_svm), ("char", char_svm)])
    return {
        "original_word_tfidf_logistic_regression": (
            "Original benchmark configuration: word TF-IDF (1-2 grams) + Logistic Regression",
            Pipeline([
                ("features", TfidfVectorizer(ngram_range=(1, 2))),
                ("classifier", LogisticRegression(max_iter=400, random_state=42)),
            ]),
        ),
        "word_tfidf_logistic_regression": (
            "Word TF-IDF (1-2 grams) + balanced Logistic Regression",
            Pipeline([
                ("features", word),
                ("classifier", LogisticRegression(
                    max_iter=1500, class_weight="balanced", random_state=42,
                )),
            ]),
        ),
        "character_tfidf_logistic_regression": (
            "Character TF-IDF (char_wb 2-5 grams) + balanced Logistic Regression",
            Pipeline([
                ("features", char),
                ("classifier", LogisticRegression(
                    max_iter=1500, class_weight="balanced", random_state=42,
                )),
            ]),
        ),
        "combined_tfidf_logistic_regression": (
            "Combined word/character TF-IDF + balanced Logistic Regression",
            Pipeline([
                ("features", combined_for_lr),
                ("classifier", LogisticRegression(
                    max_iter=1500, class_weight="balanced", random_state=42,
                )),
            ]),
        ),
        "combined_tfidf_linear_svm": (
            "Combined word/character TF-IDF + balanced LinearSVC",
            Pipeline([
                ("features", combined_for_svm),
                ("classifier", LinearSVC(class_weight="balanced")),
            ]),
        ),
    }


def _metrics(
    expected: list[str],
    predicted: list[str],
    labels: list[str],
) -> dict[str, object]:
    matrix_labels = labels + [REVIEW_LABEL]
    matrix = confusion_matrix(expected, predicted, labels=matrix_labels)
    class_metrics = {}
    supports = []
    f1_values = []
    weighted_f1 = 0.0
    for index, label in enumerate(labels):
        true_positive = int(matrix[index, index])
        support = int(matrix[index, :].sum())
        predicted_count = int(matrix[:, index].sum())
        precision = true_positive / predicted_count if predicted_count else 0.0
        recall = true_positive / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        class_metrics[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": support,
        }
        supports.append(support)
        f1_values.append(f1)
        weighted_f1 += f1 * support

    total = len(expected)
    reviewed = sum(prediction == REVIEW_LABEL for prediction in predicted)
    covered = total - reviewed
    correct = sum(actual == prediction for actual, prediction in zip(expected, predicted))
    selective_correct = sum(
        actual == prediction
        for actual, prediction in zip(expected, predicted)
        if prediction != REVIEW_LABEL
    )
    return {
        "examples": total,
        "accuracy": round(correct / total, 4) if total else None,
        "macro_precision": round(
            sum(metric["precision"] for metric in class_metrics.values()) / len(labels), 4,
        ),
        "macro_recall": round(
            sum(metric["recall"] for metric in class_metrics.values()) / len(labels), 4,
        ),
        "macro_f1": round(sum(f1_values) / len(labels), 4),
        "weighted_f1": round(weighted_f1 / total, 4) if total else None,
        "coverage": round(covered / total, 4) if total else None,
        "review_rate": round(reviewed / total, 4) if total else None,
        "selective_accuracy": round(selective_correct / covered, 4) if covered else None,
        "per_class": class_metrics,
        "confusion_matrix_labels": matrix_labels,
        "confusion_matrix": matrix.tolist(),
    }


def evaluate_civic_models(path: Path = DATA_PATH) -> dict[str, object]:
    """Compare fixed lightweight models with grouped out-of-fold predictions."""
    rows = load_civic_examples(path)
    labels = sorted({row["category"] for row in rows})
    if set(labels) - set(DISPLAY_TO_LABEL.values()):
        raise ValueError("Civic data contains labels outside the current six-category taxonomy.")
    texts = [row["text"] for row in rows]
    expected = [row["category"] for row in rows]
    groups = source_groups(rows)
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    folds = list(cv.split(texts, expected, groups))

    fold_report = []
    for fold_number, (train_indices, test_indices) in enumerate(folds, start=1):
        train_groups = {groups[index] for index in train_indices}
        test_groups = {groups[index] for index in test_indices}
        if train_groups & test_groups:
            raise RuntimeError("Source groups leaked between train and evaluation folds.")
        if set(expected[index] for index in train_indices) != set(labels):
            raise ValueError("A training fold is missing one or more category labels.")
        if set(expected[index] for index in test_indices) != set(labels):
            raise ValueError("An evaluation fold is missing one or more category labels.")
        fold_report.append({
            "fold": fold_number,
            "train_examples": len(train_indices),
            "evaluation_examples": len(test_indices),
            "train_groups": len(train_groups),
            "evaluation_groups": len(test_groups),
            "group_overlap": 0,
            "class_support": dict(Counter(expected[index] for index in test_indices)),
        })

    models = _model_factories()
    predictions: dict[str, list[str | None]] = {
        name: [None] * len(rows) for name in models
    }
    rule_predictions = []
    for row in rows:
        category, _, _, _ = classify_category(row["text"])
        rule_predictions.append(DISPLAY_TO_LABEL.get(category, REVIEW_LABEL))

    for name, (_, estimator) in models.items():
        for train_indices, test_indices in folds:
            estimator.fit(
                [texts[index] for index in train_indices],
                [expected[index] for index in train_indices],
            )
            fold_predictions = estimator.predict([texts[index] for index in test_indices])
            for index, prediction in zip(test_indices, fold_predictions):
                predictions[name][index] = str(prediction)

    systems: dict[str, dict[str, object]] = {
        "keyword_rules": {
            "description": "Current local keyword classifier; fixed rules, not fitted on folds.",
            "predictions": rule_predictions,
        },
    }
    for name, (description, _) in models.items():
        systems[name] = {"description": description, "predictions": predictions[name]}

    for name in models:
        systems[f"rule_ml_agreement_{name}"] = {
            "description": (
                f"Abstain unless keyword rules and {models[name][0]} agree on a non-review label."
            ),
            "predictions": [
                rule if rule == predictions[name][index] and rule != REVIEW_LABEL else REVIEW_LABEL
                for index, rule in enumerate(rule_predictions)
            ],
        }

    results = {}
    errors = {}
    languages = sorted({row["language"] for row in rows})
    for name, system in systems.items():
        system_predictions = system["predictions"]
        if any(prediction is None for prediction in system_predictions):
            raise RuntimeError(f"System {name} did not predict every example.")
        final_predictions = [str(prediction) for prediction in system_predictions]
        results[name] = {
            "description": system["description"],
            "overall": _metrics(expected, final_predictions, labels),
            "by_language": {
                language: _metrics(
                    [expected[index] for index, row in enumerate(rows) if row["language"] == language],
                    [final_predictions[index] for index, row in enumerate(rows) if row["language"] == language],
                    labels,
                )
                for language in languages
            },
        }
        errors[name] = [
            {
                "complaint_id": row["complaint_id"],
                "language": row["language"],
                "expected": expected[index],
                "predicted": final_predictions[index],
                "fold": next(
                    fold["fold"] for fold, (_, test_indices) in zip(fold_report, folds)
                    if index in test_indices
                ) if name != "keyword_rules" else None,
                "error_type": (
                    "abstention" if final_predictions[index] == REVIEW_LABEL
                    else "misclassification"
                ),
            }
            for index, row in enumerate(rows)
            if final_predictions[index] != expected[index]
        ]

    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(path.relative_to(ROOT_DIR)) if path.is_relative_to(ROOT_DIR) else path.name,
        "examples": len(rows),
        "labels": labels,
        "evaluation": {
            "method": "5-fold StratifiedGroupKFold out-of-fold prediction",
            "random_state": 42,
            "grouping": (
                "category plus numeric source filename ordinal; English/Hindi files "
                "with the same category and ordinal remain together"
            ),
            "folds": fold_report,
            "model_selection": "Fixed configurations; no hyperparameter search or test-set selection.",
        },
        "systems": results,
        "errors": errors,
        "limitations": [
            "Only 120 supplied records with unconfirmed provenance/licence are available.",
            "Source ordinal grouping is a conservative proxy; bilingual pairing is not verified.",
            "These cross-validation results are exploratory and are not an independent external test.",
            "The runtime rule set was previously inspected during development; its score is descriptive, not an unbiased held-out estimate.",
            "Synthetic smoke tests and these dataset results do not establish real-world performance.",
        ],
    }
