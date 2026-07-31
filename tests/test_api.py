import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.api.store import store


@pytest.fixture(autouse=True)
def seed_store():
    store.companies = [
        {"company_name": "Cobalt Financial Group", "risk_score": 65.82, "risk_level": "Medium",
         "event_count": 10, "top_categories": ["financial"], "country": "Germany"},
        {"company_name": "Obsidian Mining", "risk_score": 70.69, "risk_level": "High",
         "event_count": 8, "top_categories": ["legal_regulatory"], "country": "Germany"},
    ]
    store.events = [
        {"event_id": "EVT-1", "company_name": "Cobalt Financial Group", "category": "financial",
         "severity": 4, "confidence": 0.97, "published_at": "2026-05-18T00:45:00Z",
         "country": "Germany", "event_risk_score": 46.56},
        {"event_id": "EVT-2", "company_name": "Obsidian Mining", "category": "cybersecurity",
         "severity": 5, "confidence": 0.91, "published_at": "2026-07-21T03:30:00Z",
         "country": "Germany", "event_risk_score": 90.0},
    ]
    yield
    store.companies, store.events = [], []


client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "healthy"}


def test_list_companies_filters_by_risk_level():
    resp = client.get("/companies", params={"risk_level": "High"})
    assert resp.status_code == 200
    names = [c["company_name"] for c in resp.json()]
    assert names == ["Obsidian Mining"]


def test_list_companies_filters_by_minimum_score():
    resp = client.get("/companies", params={"minimum_score": 70})
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_single_company_is_case_insensitive():
    resp = client.get("/companies/cobalt financial group")
    assert resp.status_code == 200
    assert resp.json()["company_name"] == "Cobalt Financial Group"


def test_get_unknown_company_is_404():
    resp = client.get("/companies/does-not-exist")
    assert resp.status_code == 404


def test_events_requires_at_least_two_filters():
    resp = client.get("/events", params={"company": "Obsidian Mining"})
    assert resp.status_code == 400


def test_events_with_two_filters_returns_matches():
    resp = client.get("/events", params={"company": "Obsidian Mining", "category": "cybersecurity"})
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) == 1
    assert events[0]["event_id"] == "EVT-2"
