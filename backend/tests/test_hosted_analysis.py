import json

from backend.app.services import hosted_analysis
from backend.app import main


class MockResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def _api_response(analysis):
    return {
        "status": "completed",
        "output": [{
            "type": "message",
            "content": [{"type": "output_text", "text": json.dumps(analysis)}],
        }],
    }


def _valid_analysis():
    return {
        "language": "Hinglish",
        "sentiment": "Negative",
        "sentiment_evidence": "nahi aa raha",
        "sentiment_explanation": "The writer says the service is unavailable.",
        "reported_duration": "5 days",
        "reported_duration_evidence": "pichle 5 din se",
        "current_unresolved_concern": "Water is still unavailable.",
        "current_concern_evidence": "pani nahi aa raha",
        "previous_action": "Complaints were made several times.",
        "previous_action_evidence": "kai baar complain kiya",
    }


def test_hosted_analysis_sends_no_persistent_response_and_checks_evidence(monkeypatch):
    captured = {}
    monkeypatch.setattr(hosted_analysis.os, "getenv", lambda name, default="": "test-key")

    def post(url, **kwargs):
        captured.update(kwargs)
        return MockResponse(_api_response(_valid_analysis()))

    monkeypatch.setattr(hosted_analysis.httpx, "post", post)
    source = "Hamare area mein pichle 5 din se pani nahi aa raha. Kai baar complain kiya."

    result = hosted_analysis.analyze_complaint(source)

    assert captured["json"]["store"] is False
    assert result["reported_duration"] == "5 days"
    assert result["reported_duration_evidence"] == "pichle 5 din se"
    assert result["current_unresolved_concern"] == "Water is still unavailable."


def test_hosted_analysis_discards_unverifiable_fields_and_sentiment(monkeypatch):
    analysis = _valid_analysis()
    analysis["reported_duration_evidence"] = "five years"
    analysis["current_concern_evidence"] = "invented evidence"
    analysis["sentiment_evidence"] = "a made-up quote"
    monkeypatch.setattr(hosted_analysis.os, "getenv", lambda name, default="": "test-key")
    monkeypatch.setattr(
        hosted_analysis.httpx,
        "post",
        lambda *args, **kwargs: MockResponse(_api_response(analysis)),
    )

    result = hosted_analysis.analyze_complaint("pichle 5 din se pani nahi aa raha")

    assert result["reported_duration"] is None
    assert result["current_unresolved_concern"] is None
    assert result["sentiment"] == "Unclear"


def test_hosted_analysis_requires_a_locally_configured_key(monkeypatch):
    monkeypatch.setattr(hosted_analysis.os, "getenv", lambda name, default="": "")

    try:
        hosted_analysis.analyze_complaint("A complaint")
    except hosted_analysis.HostedAnalysisError as error:
        assert "OPENAI_API_KEY is not configured" in str(error)
    else:
        raise AssertionError("Expected missing API key to be reported.")


def test_complaint_analysis_uses_hosted_fields_and_retains_local_category(monkeypatch):
    baseline = {
        "category": "Water Supply",
        "detected_language": "Hinglish (estimated)",
        "sentiment": "Negative",
        "sentiment_method": "local",
        "sentiment_explanation": "local",
        "reported_duration": "5 days",
        "current_unresolved_concern": "local concern",
        "previous_action": "local previous action",
        "extracted_information": {
            "issue": "Water Supply concern",
            "reported_duration": "5 days",
            "previous_action": "local previous action",
            "unresolved_concern": "local concern",
        },
        "main_finding": "local finding",
        "model_metadata": {"name": "local", "version": "1", "confidence_supported": True},
        "technical_details": {"model": "local"},
        "warnings": [],
    }
    hosted = _valid_analysis()
    monkeypatch.setattr(main, "predict", lambda _: baseline.copy())
    monkeypatch.setattr(main, "related_complaints", lambda *args: [])
    monkeypatch.setattr(main, "analyze_complaint_hosted", lambda _: hosted)

    result = main.analyze_complaint_text(
        "Hamare area mein pichle 5 din se pani nahi aa raha. Kai baar complain kiya.",
        db=None,
    )

    assert result["analysis_provider"] == "openai"
    assert result["reported_duration"] == "5 days"
    assert result["current_unresolved_concern"] == hosted["current_unresolved_concern"]
    assert result["category"] == "Water Supply"
    assert any("sent to OpenAI" in warning for warning in result["warnings"])


def test_complaint_analysis_discloses_local_fallback(monkeypatch):
    baseline = {
        "warnings": [],
        "similar_complaints": [],
    }
    monkeypatch.setattr(main, "predict", lambda _: baseline.copy())
    monkeypatch.setattr(main, "related_complaints", lambda *args: [])

    def fail(_):
        raise hosted_analysis.HostedAnalysisError("OpenAI unavailable.")

    monkeypatch.setattr(main, "analyze_complaint_hosted", fail)
    result = main.analyze_complaint_text("Some complaint text", db=None)

    assert result["analysis_provider"] == "local_fallback"
    assert any("OpenAI unavailable" in warning for warning in result["warnings"])
