from backend.app.nlp.preprocessing import analyse, language_of, normalize_for_matching
from backend.app.nlp.civic import predict
from backend.app.services.research import attention_demo, word2vec_demo
from backend.app.nlp.sentiment import (
    evaluate_hindi_sentiment,
    evaluate_hinglish_sentiment,
    predict_hindi_sentiment,
)
from backend.app.nlp.multilingual import identify, model_status
from backend.app.services.summaries import factual_summary
from backend.app.services.translation import translate
from backend.app.main import health_payload

def test_health_payload():
    assert health_payload()["status"] == "ok"

def test_english_preprocessing():
    result = analyse("The water supply is not working in our area.")
    assert result["language"] == "English (estimated)"
    assert "water" in result["processed_tokens"]
    assert "the" in result["removed_stop_words"]

def test_hindi_preprocessing():
    result = analyse("हमारे इलाके में पानी नहीं आ रहा है")
    assert result["script"] == "Devanagari"
    assert "पानी" in result["tokens"]

def test_hinglish_matching_normalization_preserves_original_and_negation():
    text = "  Paani nhi aa rha hai!  "
    result = analyse(text)
    assert result["original"] == text
    assert result["matching_normalised"] == "pani nahi aa raha hai"
    assert "nahi" in result["matching_normalised"]
    assert normalize_for_matching("WATER\u00a0supply") == "water supply"

def test_informal_hinglish_spellings_reach_existing_category():
    result = predict("Paani nhi aa rha hai")
    assert result["category"] == "Water Supply"

def test_hinglish_detection_and_category():
    result = predict("Hamare area mein pichle 5 din se pani nahi aa raha hai")
    assert language_of(result["original_text"])[0] == "Hinglish (estimated)"
    assert result["category"] == "Water Supply"

def test_complaint_report_is_traceable_and_cautious():
    result = predict("Hamare area mein pichle 5 din se pani nahi aa raha hai. Kai baar complain kiya but koi action nahi hua.")
    assert result["reported_duration"] == "5 days"
    assert result["sentiment"] == "Negative"
    assert result["extracted_information"]["previous_action"] == "Complaints reportedly submitted several times."
    assert result["extracted_information"]["named_locations_or_organisations"] == ["Not mentioned"]
    assert "not verified facts" in result["warnings"][0]

def test_tfidf_has_features():
    assert analyse("water water supply")["tfidf"]

def test_small_word2vec_and_attention_demonstrations():
    embedding = word2vec_demo("cbow", dimensions=4, epochs=1)
    assert embedding["status"] == "trained"
    assert embedding["vocabulary_size"] > 10
    assert len(attention_demo("water supply is unavailable")["attention"]) == 4

def test_hindi_sentiment_model_uses_only_the_supplied_training_split():
    result = predict_hindi_sentiment("यह बहुत खराब अनुभव है")
    evaluation = evaluate_hindi_sentiment()
    assert result["label"] in {"Negative", "Neutral", "Positive"}
    assert 0 <= result["confidence"] <= 1
    assert evaluation["evaluation_data"].endswith("523 supplied held-out rows)")
    assert 0 <= evaluation["accuracy"] <= 1
    assert evaluation["macro_f1"] >= 0.69

def test_hinglish_sentiment_uses_a_deduplicated_reserved_validation_split():
    evaluation = evaluate_hinglish_sentiment()
    assert "deduplicated training rows" in evaluation["training_data"]
    assert evaluation["evaluation_data"].endswith("543 reserved validation rows)")
    assert evaluation["accuracy"] >= 0.72
    assert evaluation["macro_f1"] >= 0.70

def test_hindi_duration_and_current_concern_extract_with_verbatim_evidence():
    result = predict("पिछले 5 दिनों से हमारे इलाके में पानी नहीं आ रहा है।")
    assert result["detected_language"].startswith("Hindi")
    assert result["reported_duration"] == "5 days"
    assert result["reported_duration_evidence"] == "पिछले 5 दिनों से"
    assert result["current_unresolved_concern"] == "Water supply is unavailable."
    assert result["current_concern_evidence"] == "पानी नहीं आ रहा है"
    assert result["sentiment"] == "Negative"

def test_hinglish_word_number_duration_and_current_concern_extract():
    result = predict("Hamare area mein pichle ek hafte se pani nahi aa raha hai, abhi tak solve nahi hua.")
    assert result["detected_language"].startswith("Hinglish")
    assert result["reported_duration"] == "1 week"
    assert result["reported_duration_evidence"] == "pichle ek hafte se"
    assert result["current_unresolved_concern"] == "Water supply is unavailable."
    assert result["sentiment"] == "Negative"
    model_routed = predict("Hamare area mein pani ki supply sahi hai.")
    assert "Hinglish character+word" in model_routed["sentiment_method"]

def test_improved_service_is_not_reported_as_an_unresolved_concern():
    text = "पिछले एक सप्ताह से हमारे क्षेत्र में बिजली की समस्या नहीं हुई है। बिजली विभाग की सेवा में काफी सुधार हुआ है।"
    result = predict(text)
    assert result["sentiment"] == "Positive"
    assert result["reported_duration"] == "1 week"
    assert result["current_unresolved_concern"] is None
    assert result["sentiment_evidence"] in text
    assert "no unresolved concern" in result["main_finding"]

def test_hindi_active_concern_has_a_verbatim_evidence_span():
    result = predict("हमारे मोहल्ले में सड़क की समस्या अभी भी बनी हुई है।")
    assert result["current_unresolved_concern"] == "The road or transport service concern remains unresolved."
    assert result["current_concern_evidence"] == "समस्या अभी भी बनी हुई है"

def test_hinglish_service_concern_and_evidence_are_extracted():
    result = predict("Hamare area mein pani ki supply band hai.")
    assert result["current_unresolved_concern"] == "Water supply is unavailable."
    assert result["current_concern_evidence"] == "pani ki supply band hai"

def test_hindi_no_action_concern_returns_its_exact_evidence():
    result = predict("कई बार शिकायत की लेकिन अब तक कोई कार्रवाई नहीं हुई।")
    assert result["current_unresolved_concern"] == "No action or response is reported."
    assert result["current_concern_evidence"] == "अब तक कोई कार्रवाई नहीं हुई"

def test_duration_and_frequency_extraction_keep_original_evidence():
    since = predict("Water has not arrived since yesterday.")
    assert since["reported_duration"] == "since yesterday"
    assert since["reported_duration_evidence"] == "since yesterday"

    weekly = predict("Garbage is left outside every morning, twice a week.")
    assert weekly["reported_frequency"] == "every morning"
    assert weekly["reported_frequency_evidence"] == "every morning"

    weekday = predict("Streetlights are broken from last Monday.")
    assert weekday["reported_duration"] == "since last Monday"
    assert weekday["reported_duration_evidence"] == "from last Monday"
    assert weekday["category"] == "Electricity"
    assert weekday["current_unresolved_concern"] == "Electricity is unavailable."

def test_future_and_historical_service_statements_are_not_current_concerns():
    future = predict("Water supply will not be available tomorrow.")
    historical = predict("Water supply was not available last year.")
    resolved = predict("The garbage issue was resolved yesterday.")
    recurring = predict("The garbage problem has returned again.")
    assert future["current_unresolved_concern"] is None
    assert historical["current_unresolved_concern"] is None
    assert resolved["current_unresolved_concern"] is None
    assert recurring["current_unresolved_concern"] == "The sanitation concern has recurred."
    assert recurring["current_concern_evidence"] == "again"

def test_drainage_is_not_misclassified_as_clean_water_supply():
    result = predict("Naali block hone ke karan road par paani jama hai.")
    assert result["category"] == "Sanitation"
    assert result["current_unresolved_concern"] == "Sanitation is unavailable."
    assert result["current_concern_evidence"] == "Naali block"

def test_hinglish_category_aliases_cover_garbage_roads_and_resolved_water():
    assert predict("Hamare area mein kachra jama ho raha hai.")["category"] == "Sanitation"
    assert predict("Sadak par bade potholes hain.")["category"] == "Roads/Transport"
    resolved = predict("Pehle paani nahi aata tha, ab regular aa raha hai.")
    assert resolved["category"] == "Water Supply"
    assert resolved["current_unresolved_concern"] is None

def test_historical_issue_resolved_and_recurrence_are_distinguished():
    fixed = predict("Pehle paani nahi aata tha, ab regular aa raha hai.")
    recurring = predict("Problem solve ho gayi thi lekin phir se shuru ho gayi.")
    assert fixed["current_unresolved_concern"] is None
    assert recurring["current_unresolved_concern"] == "The civic service concern has recurred."
    assert recurring["current_concern_evidence"] == "phir se shuru ho"

def test_electricity_outage_does_not_match_water_supply_phrase():
    result = predict("हमारे इलाके में बिजली की आपूर्ति बंद है।")
    assert result["category"] == "Electricity"
    assert result["current_unresolved_concern"] == "Electricity is unavailable."
    assert "बिजली" in result["current_concern_evidence"]

def test_multilingual_adapters_are_honest_when_artifacts_are_not_installed():
    identity = identify("தமிழில் தண்ணீர் வசதி இல்லை")
    status = model_status()
    result = translate("Water is unavailable", "eng_Latn", "tam_Taml")
    assert "available" in identity
    assert "indic_lid" in status
    assert result["translated_text"] is None

def test_extractive_summary_keeps_the_original_evidence_for_critical_facts():
    text = "Water has not arrived for 5 days in Anna Nagar. I complained twice, but no action was taken."
    result = factual_summary(text, detail="detailed")
    assert result["factual_validation"]["passed"] is True
    assert all(item["statement"] == item["source_sentence"] for item in result["evidence"])
    assert "5 days" in result["summary"] or "no action" in result["summary"]
