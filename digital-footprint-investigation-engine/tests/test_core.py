import os
import tempfile

from backend.nlp_engine import analyze_document, detect_coordination_and_similarity, extract_claims
from backend.scraper import validate_public_url, fetch_public_url


def test_claim_extraction_ignores_short_navigation_and_questions():
    text = (
        "Home. Latest updates. What do you think? "
        "The city council approved a revised public transport budget of 42 million dollars on Tuesday. "
        "Subscribe to our newsletter for more stories."
    )
    claims = extract_claims(text)
    assert len(claims) == 1
    assert "city council approved" in claims[0]["claim_text"].lower()


def test_links_alone_do_not_create_coordination_score():
    doc = {
        "text": "The council approved the annual transit plan after a public hearing.",
        "title": "Transit plan approved",
        "author": "Reporter",
        "published_at": "2026-12-11 10:00:00",
        "outbound_domains": ["one.example", "two.example", "three.example"],
        "mentioned_accounts": [],
        "domain": "news.example",
        "word_count": 11,
        "fetch_mode": "test",
    }
    result = analyze_document(doc, [])
    amp = next(x for x in result["signals"] if x["factor"].startswith("Cross-Account"))
    assert amp["score"] == 0


def test_sample_fixture_analysis_and_app_health():
    sample = fetch_public_url("https://health-rumor-watch.example/vitamin-patch-recall-claim")
    assert sample["fetch_mode"] == "public_sample_fixture"
    assert sample["text"]
    import pytest
    pytest.importorskip("flask")
    from app import create_app
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app({"TESTING": True, "DATABASE_PATH": os.path.join(tmp, "test.db"), "SECRET_KEY": "test-secret"})
        client = app.test_client()
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200
        response = client.post("/api/analyze", json={"mode": "url", "url": "https://health-rumor-watch.example/vitamin-patch-recall-claim"})
        assert response.status_code == 201
        assert response.json["analysis"]["risk_score"] >= 0


def test_private_and_non_http_targets_are_rejected():
    assert validate_public_url("http://127.0.0.1")[0] is False
    assert validate_public_url("file:///etc/passwd")[0] is False


def test_coordination_needs_text_similarity_and_time():
    items = [
        {"label": "A", "account": "@one", "text": "The city authority issued a water quality warning for district seven today.", "timestamp": "2026-12-11 10:00:00"},
        {"label": "B", "account": "@two", "text": "The city authority issued a water quality warning for district seven today.", "timestamp": "2026-12-11 10:14:00"},
    ]
    result = detect_coordination_and_similarity(items)
    assert result["high_similarity_pairs"] == 1
    assert result["temporal_burst_pairs"] == 1
