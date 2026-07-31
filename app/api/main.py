from fastapi import FastAPI, HTTPException, Query

from app.api.schemas import HealthResponse, IngestSummary, Company
from app.api.store import store
from app.pipeline import run_pipeline
from app.utils.logger import get_logger

log = get_logger(__name__)

app = FastAPI(
    title="SignalWatch",
    description="Turns messy public-event data into company risk intelligence.",
    version="1.0.0",
)


@app.on_event("startup")
def _preload() -> None:
    store.load_from_disk()


@app.get("/health", response_model=HealthResponse)
def health():
    return {"status": "healthy"}


@app.post("/ingest", response_model=IngestSummary)
def ingest():
    result = run_pipeline()
    store.update(result)
    return result["summary"]


@app.get("/companies", response_model=list[Company])
def list_companies(
    risk_level: str | None = Query(None, description="Low, Medium, or High"),
    country: str | None = Query(None),
    minimum_score: float | None = Query(None, ge=0, le=100),
    limit: int = Query(50, ge=1, le=500),
):
    results = store.companies
    if risk_level:
        results = [c for c in results if c["risk_level"].lower() == risk_level.lower()]
    if country:
        results = [c for c in results if (c.get("country") or "").lower() == country.lower()]
    if minimum_score is not None:
        results = [c for c in results if c["risk_score"] >= minimum_score]
    return results[:limit]


@app.get("/companies/{company_name}", response_model=Company)
def get_company(company_name: str):
    for company in store.companies:
        if company["company_name"].lower() == company_name.lower():
            return company
    raise HTTPException(status_code=404, detail=f"no company matching '{company_name}'")


@app.get("/events")
def list_events(
    company: str | None = Query(None),
    category: str | None = Query(None),
    min_score: float | None = Query(None, ge=0, le=100),
    country: str | None = Query(None),
    date_from: str | None = Query(None, description="ISO date, inclusive"),
    date_to: str | None = Query(None, description="ISO date, inclusive"),
):
    filters_applied = sum(
        f is not None for f in (company, category, min_score, country, date_from or date_to)
    )
    if filters_applied < 2:
        raise HTTPException(
            status_code=400,
            detail="provide at least two filters: company, category, min_score, "
                   "country, or a date range (date_from/date_to)",
        )

    results = store.events
    if company:
        results = [e for e in results if e["company_name"].lower() == company.lower()]
    if category:
        results = [e for e in results if e["category"].lower() == category.lower()]
    if min_score is not None:
        results = [e for e in results if e["event_risk_score"] >= min_score]
    if country:
        results = [e for e in results if (e.get("country") or "").lower() == country.lower()]
    # published_at is always ISO ("YYYY-MM-DD..."), so a plain string
    # comparison on the date prefix is enough for a date-range filter.
    if date_from:
        results = [e for e in results if e["published_at"][:10] >= date_from]
    if date_to:
        results = [e for e in results if e["published_at"][:10] <= date_to]

    return results
