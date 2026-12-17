"""PetroTrace read-only JSON API."""
from __future__ import annotations
import json
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "dashboard" / "data.json"
app = FastAPI(title="PetroTrace API", version="1.0.0", description="Public, source-linked oil and gas reconciliation data.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

def load():
    if not DATA_PATH.exists():
        raise HTTPException(status_code=503, detail="Data file is not built yet.")
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))

@app.get("/api/health")
def health():
    d = load()
    return {"status": "ok", "generated_at": d["generated_at"], "rows": d["summary"]["country_year_rows"]}

@app.get("/api/summary")
def summary():
    d = load()
    return {"generated_at": d["generated_at"], "summary": d["summary"]}

@app.get("/api/reconciliation")
def reconciliation(country: str | None = Query(default=None), year: int | None = Query(default=None)):
    d = load()
    rows = d["reconciliation"]
    if country:
        rows = [r for r in rows if r["country"].lower() == country.lower()]
    if year:
        rows = [r for r in rows if r["year"] == year]
    return {"generated_at": d["generated_at"], "count": len(rows), "data": rows}

@app.get("/api/quality")
def quality(severity: str | None = Query(default=None), issue_type: str | None = Query(default=None)):
    d = load()
    rows = d["quality_issues"]
    if severity:
        rows = [r for r in rows if r["severity"].lower() == severity.lower()]
    if issue_type:
        rows = [r for r in rows if r["issue_type"].lower() == issue_type.lower()]
    return {"generated_at": d["generated_at"], "count": len(rows), "data": rows}

@app.get("/api/company-scorecard")
def scorecard(country: str | None = Query(default=None)):
    d = load()
    rows = d["company_scorecard"]
    if country:
        rows = [r for r in rows if r["country"].lower() == country.lower()]
    return {"generated_at": d["generated_at"], "count": len(rows), "data": rows}

@app.get("/api/nigeria/operators")
def nigeria_operators():
    d = load()
    return {"year": 2024, "source": "NEITI", "data": d["nigeria_operator_flares"]}

@app.get("/api/nigeria/operator-gap")
def nigeria_operator_gap():
    d = load()
    return {"year": 2025, "source": "NUPRC 2025 Annual Report", "count": len(d["operator_gap_2025"]), "data": d["operator_gap_2025"]}

@app.get("/api/nigeria/monthly")
def nigeria_monthly():
    d = load()
    return {"year": 2025, "count": len(d["monthly_2025"]), "data": d["monthly_2025"]}

@app.get("/api/nigeria/flare-latest")
def nigeria_flare_latest():
    d = load()
    return {"month": d["summary"]["latest_nigeria_flare_month"], "data": d["nigeria_flare_states_latest"]}

@app.get("/api/nigeria/state-ranking")
def nigeria_state_ranking():
    d = load()
    rows = d.get("nigeria_flare_state_ranking", [])
    return {"source": "NOSDRA Gas Flare Tracker state file", "latest_month": d["summary"].get("latest_nigeria_flare_month"), "count": len(rows), "data": rows}

@app.get("/api/nigeria/spills")
def nigeria_spills():
    d = load()
    return {"monthly": d["nigeria_spills_monthly"], "operator_recent": d["nigeria_operator_spills_recent"]}

@app.get("/api/sources")
def sources():
    d = load()
    return {"count": len(d["sources"]), "data": d["sources"]}
