import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import main
from backend.app.database import session as database
from backend.app.database.session import Base
from backend.app.services.hosted_analysis import HostedAnalysisError


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    def hosted_disabled(_text):
        raise HostedAnalysisError("Hosted analysis disabled in API tests.")

    monkeypatch.setattr(main, "migrate_schema", lambda: None)
    monkeypatch.setattr(main, "ADMIN_ACCESS_KEY", "isolated-test-admin-key")
    monkeypatch.setattr(main, "UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(main, "analyze_complaint_hosted", hosted_disabled)
    main.app.dependency_overrides[database.get_db] = override_get_db

    with TestClient(main.app) as client:
        yield client

    main.app.dependency_overrides.clear()
    engine.dispose()


def _register(client, email="citizen@example.test"):
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "valid-test-password"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def _admin(client):
    response = client.post("/auth/admin-login", json={"access_key": "isolated-test-admin-key"})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_public_routes_and_request_validation(api_client):
    client = api_client
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/health").status_code == 200
    assert client.get("/models/status").status_code == 200

    assert client.post("/auth/register", json={"email": "bad", "password": "short"}).status_code == 422
    token = _register(client)
    assert client.post(
        "/auth/register",
        json={"email": "CITIZEN@example.test", "password": "valid-test-password"},
    ).status_code == 409
    assert client.post(
        "/auth/login",
        json={"email": "citizen@example.test", "password": "wrong-password"},
    ).status_code == 401
    assert client.post(
        "/auth/login",
        json={"email": "citizen@example.test", "password": "valid-test-password"},
    ).status_code == 200
    assert client.post("/auth/admin-login", json={"access_key": "wrong-key"}).status_code == 401

    assert client.post("/nlp/preprocess", json={"description": "Water service is unavailable."}).status_code == 200
    assert client.post("/nlp/language-identify", json={"description": "Water service is unavailable."}).status_code == 200
    analysis = client.post("/nlp/analyse", json={"description": "Water service is unavailable."})
    assert analysis.status_code == 200
    assert analysis.json()["analysis_provider"] == "local_fallback"
    assert client.post("/nlp/analyse", json={"description": "short"}).status_code == 422
    assert client.post("/translation", json={
        "text": "Water service is unavailable.",
        "source_language": "eng_Latn",
        "target_language": "hin_Deva",
    }).status_code == 200
    assert client.post("/summaries", json={"text": "Water is unavailable."}).status_code == 200
    assert client.post("/summaries", json={"text": "x", "detail": "unknown"}).status_code == 422
    assert client.get("/datasets").status_code == 401
    assert client.get("/dashboard").status_code == 401
    assert token


def test_citizen_admin_complaint_and_attachment_workflow(api_client):
    client = api_client
    citizen_token = _register(client)
    other_token = _register(client, "other@example.test")
    admin_token = _admin(client)
    citizen_headers = {"Authorization": f"Bearer {citizen_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    assert client.post("/complaints", json={"description": "The water supply has failed."}).status_code == 401
    created = client.post(
        "/complaints",
        headers=citizen_headers,
        json={"description": "The water supply has failed for several days."},
    )
    assert created.status_code == 201
    complaint = created.json()
    complaint_id = complaint["id"]
    assert complaint["reference"].startswith("CP-")
    assert client.get("/complaints/me", headers=citizen_headers).json()[0]["id"] == complaint_id
    assert client.get("/admin/complaints", headers=citizen_headers).status_code == 403
    assert client.get(f"/complaints/{complaint_id}/attachments", headers=other_headers).status_code == 403

    image = b"\x89PNG\r\n\x1a\n" + b"test-image-data"
    spoofed_image = client.post(
        f"/complaints/{complaint_id}/attachments",
        headers=citizen_headers,
        files={"file": ("evidence.png", b"<html>not an image</html>", "image/png")},
    )
    assert spoofed_image.status_code == 415
    uploaded = client.post(
        f"/complaints/{complaint_id}/attachments",
        headers=citizen_headers,
        files={"file": ("evidence.png", image, "image/png")},
    )
    assert uploaded.status_code == 201
    attachment_id = uploaded.json()["id"]
    listed = client.get(f"/complaints/{complaint_id}/attachments", headers=citizen_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["filename"] == "evidence.png"
    assert client.get(f"/attachments/{attachment_id}/content", headers=other_headers).status_code == 403
    assert client.get(f"/attachments/{attachment_id}/content", headers=citizen_headers).content == image
    assert client.delete(f"/attachments/{attachment_id}", headers=other_headers).status_code == 403
    assert client.delete(f"/attachments/{attachment_id}", headers=citizen_headers).status_code == 204
    assert client.delete("/attachments/99999", headers=citizen_headers).status_code == 404

    assert client.get("/admin/complaints", headers=admin_headers).status_code == 200
    invalid_status = client.patch(
        f"/admin/complaints/{complaint_id}",
        headers=admin_headers,
        json={"status": "Unknown"},
    )
    assert invalid_status.status_code == 422
    updated = client.patch(
        f"/admin/complaints/{complaint_id}",
        headers=admin_headers,
        json={"status": "Resolved", "admin_note": "Verified by reviewer."},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "Resolved"
    response = client.post(
        f"/admin/complaints/{complaint_id}/response",
        headers=admin_headers,
        json={"message": "Your report was reviewed."},
    )
    assert response.status_code == 200
    assert client.get("/dashboard", headers=citizen_headers).json()["total"] == 1
    assert client.get("/dashboard", headers=other_headers).json()["total"] == 0


def test_admin_research_analytics_and_export_routes(api_client, monkeypatch):
    client = api_client
    citizen_token = _register(client)
    admin_token = _admin(client)
    citizen_headers = {"Authorization": f"Bearer {citizen_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    assert client.get("/admin/analytics", headers=citizen_headers).status_code == 403
    assert client.get("/admin/geography/complaints", headers=admin_headers).status_code == 200
    assert client.get("/admin/geography/heatmap", headers=admin_headers).status_code == 200
    assert client.get("/admin/analytics", headers=admin_headers).status_code == 200
    assert client.get("/admin/exports/complaints.csv", headers=admin_headers).status_code == 200
    assert client.get(
        "/admin/assistant?question=most%20common%20category",
        headers=admin_headers,
    ).status_code == 200
    formula_report = client.post(
        "/complaints",
        headers=citizen_headers,
        json={
            "description": "There is a civic issue requiring a human review.",
            "category": "=HYPERLINK(\"https://example.test\")",
        },
    )
    assert formula_report.status_code == 201
    export = client.get("/admin/exports/complaints.csv", headers=admin_headers)
    assert export.status_code == 200
    assert "'=HYPERLINK(" in export.text
    assert client.post(
        "/similarity/search",
        headers=admin_headers,
        json={"description": "Water supply complaint."},
    ).status_code == 200
    assert client.post(
        "/similarity/search",
        headers=citizen_headers,
        json={"description": "Water supply complaint."},
    ).status_code == 403
    assert client.post(
        "/research/embeddings?mode=cbow&dimensions=4&epochs=1",
        headers=admin_headers,
    ).status_code == 200
    assert client.post(
        "/research/embeddings?mode=unknown",
        headers=admin_headers,
    ).status_code == 422
    assert client.post(
        "/research/attention",
        headers=admin_headers,
        json={"description": "Water supply complaint."},
    ).status_code == 200
    assert client.post(
        "/research/summarise",
        headers=admin_headers,
        json={"description": "Water supply complaint."},
    ).status_code == 200

    monkeypatch.setattr(main, "evaluate_civic_baseline", lambda: {"status": "measured"})
    assert client.post("/research/evaluate/civic-baseline", headers=admin_headers).json() == {"status": "measured"}
    assert client.post("/research/evaluate/hindi-sentiment", headers=admin_headers).status_code == 200
    assert client.post("/research/evaluate/hinglish-sentiment", headers=admin_headers).status_code == 200
    assert client.get("/research/quality-dashboard", headers=admin_headers).status_code == 200
