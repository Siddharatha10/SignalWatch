from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class IngestSummary(BaseModel):
    status: str
    received_records: int
    valid_records: int
    rejected_records: int
    duplicate_records: int
    companies_processed: int


class Company(BaseModel):
    company_name: str
    risk_score: float
    risk_level: str
    event_count: int
    top_categories: list[str]
    country: str | None = None
