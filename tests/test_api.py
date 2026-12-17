import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_reconciliation_russia_hold():
    r = client.get("/api/reconciliation", params={"country": "Russia"})
    assert r.status_code == 200
    rows = r.json()["data"]
    assert len(rows) == 2
    assert all(row["reconciliation_status"] == "HOLD" for row in rows)

def test_nigeria_flare_variance_present():
    r = client.get("/api/quality", params={"severity": "HIGH"})
    ids = {row["issue_id"] for row in r.json()["data"]}
    assert "NG_FLARE_VARIANCE_2024" in ids

def test_sources_count():
    r = client.get("/api/sources")
    assert r.status_code == 200
    assert r.json()["count"] >= 10


def test_state_ranking():
    r = client.get("/api/nigeria/state-ranking")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 9
    assert body["data"][0]["state"] == "Rivers"
    assert body["latest_month"] == "2026-05"
