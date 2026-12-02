from backend.app.nlp.evaluation import evaluate_civic_models, load_civic_examples, source_groups


def test_civic_model_comparison_uses_disjoint_source_group_folds():
    rows = load_civic_examples()
    groups = source_groups(rows)
    assert len(rows) == 120
    assert len(set(groups)) >= 60

    result = evaluate_civic_models()
    assert result["examples"] == len(rows)
    assert result["evaluation"]["method"] == "5-fold StratifiedGroupKFold out-of-fold prediction"
    assert all(fold["group_overlap"] == 0 for fold in result["evaluation"]["folds"])
    assert set(result["systems"]) >= {
        "keyword_rules",
        "word_tfidf_logistic_regression",
        "character_tfidf_logistic_regression",
        "combined_tfidf_logistic_regression",
        "combined_tfidf_linear_svm",
        "rule_ml_agreement_combined_tfidf_linear_svm",
    }
    for system in result["systems"].values():
        assert system["overall"]["examples"] == len(rows)
        assert set(system["by_language"]) == {"english", "hindi"}
