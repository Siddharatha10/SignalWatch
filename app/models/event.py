from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RawEvent:
    """Whatever came out of the CSV or the API, untouched."""
    event_id: Optional[str]
    company_name: Optional[str]
    category: Optional[str]
    severity: object          # not yet cast - might be "4", 4, "high", etc.
    confidence: object
    published_at: Optional[str]
    country: Optional[str] = None
    source: Optional[str] = None
    description: Optional[str] = None
    origin: str = "unknown"   # "api" or "csv" - useful for debugging


@dataclass
class CleanEvent:
    """A record that passed validation. Every field is the right type."""
    event_id: Optional[str]
    company_name: str
    category: str
    severity: int
    confidence: float
    published_at: str         # ISO 8601 UTC string
    country: Optional[str]
    source: Optional[str]
    description: str
    origin: str
    dedup_key: str = field(default="")


@dataclass
class RejectedEvent:
    """A record we could not fix. Kept so nothing silently disappears."""
    raw: dict
    reason: str
