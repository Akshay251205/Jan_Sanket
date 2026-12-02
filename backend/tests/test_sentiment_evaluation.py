from backend.app.nlp.sentiment_evaluation import evaluate_sentiment_models


def test_sentiment_model_comparison_uses_validation_splits_only():
    result = evaluate_sentiment_models()
    assert set(result["languages"]) == {"Hindi", "Hinglish"}
    hindi = result["languages"]["Hindi"]
    hinglish = result["languages"]["Hinglish"]
    assert hindi["training"]["supplied_training_rows"] == 4182
    assert hindi["training"]["training_rows_excluded_for_validation_overlap"] > 0
    assert hindi["evaluation"]["split"].endswith("held-out test split was not read")
    assert hinglish["training"]["validation_rows"] == 543
    for language in result["languages"].values():
        assert set(language["systems"]) == {
            "lexical_baseline",
            "word_tfidf_logistic_regression",
            "character_tfidf_logistic_regression",
            "combined_tfidf_logistic_regression",
            "combined_tfidf_linear_svm",
        }
        for system in language["systems"].values():
            metrics = system["metrics"]
            assert metrics["examples"] > 0
            assert 0 <= metrics["accuracy"] <= 1
            assert 0 <= metrics["macro_f1"] <= 1
