"""
Turns a RawEvent into either a CleanEvent or a RejectedEvent.
One bad field rejects the whole record - it never crashes the run.
"""
import re
from dataclasses import asdict

from app.config import CANONICAL_CATEGORIES, CATEGORY_ALIASES
from app.models.event import RawEvent, CleanEvent, RejectedEvent
from app.utils.dates import parse_published_at

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_company_name(name: str) -> str:
    """Trim, collapse internal whitespace, drop a trailing comma. Case is left
    as title-case so 'kestrel airlines' and 'Kestrel Airlines' merge in
    reporting, without trying to guess legal suffixes like Ltd./Pvt Ltd."""
    text = _WHITESPACE_RE.sub(" ", name.strip()).rstrip(",").strip()
    return text.title()


def normalize_category_key(category: str) -> str:
    """Lowercase, collapse whitespace, turn dashes/spaces into underscores."""
    text = category.strip().lower()
    text = re.sub(r"[\s\-]+", "_", text)
    return text


def normalize_category(category: str) -> str | None:
    key = normalize_category_key(category)
    if key in CANONICAL_CATEGORIES:
        return key
    return CATEGORY_ALIASES.get(key)


_COUNTRY_ALIASES = {
    "usa": "United States", "u.s.a.": "United States", "us": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom",
    "uae": "United Arab Emirates", "u.a.e.": "United Arab Emirates",
    "aus": "Australia",
}


def normalize_country(country: str | None) -> str | None:
    if not country:
        return None
    text = _WHITESPACE_RE.sub(" ", country.strip())
    alias = _COUNTRY_ALIASES.get(text.lower())
    return alias or text.title()


def _to_int_severity(value) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _to_float_confidence(value) -> float | None:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def validate_event(raw: RawEvent) -> CleanEvent | RejectedEvent:
    reasons = []

    company_name = (raw.company_name or "").strip()
    if not company_name:
        reasons.append("missing company_name")

    category = normalize_category(raw.category) if raw.category else None
    if not category:
        reasons.append(f"unrecognised category: {raw.category!r}")

    severity = _to_int_severity(raw.severity)
    if severity is None or not (1 <= severity <= 5):
        reasons.append(f"invalid severity: {raw.severity!r}")

    confidence = _to_float_confidence(raw.confidence)
    if confidence is None or not (0.0 <= confidence <= 1.0):
        reasons.append(f"invalid confidence: {raw.confidence!r}")

    published_at = parse_published_at(raw.published_at) if raw.published_at else None
    if not published_at:
        reasons.append(f"unparseable published_at: {raw.published_at!r}")

    if reasons:
        return RejectedEvent(raw=asdict(raw), reason="; ".join(reasons))

    description = (raw.description or "").strip()
    clean_name = normalize_company_name(company_name)
    clean_description = _WHITESPACE_RE.sub(" ", description).lower()

    event = CleanEvent(
        event_id=(raw.event_id or "").strip() or None,
        company_name=clean_name,
        category=category,
        severity=severity,
        confidence=round(confidence, 4),
        published_at=published_at,
        country=normalize_country(raw.country),
        source=(raw.source or "").strip() or None,
        description=description,
        origin=raw.origin,
    )
    # dedup signal: same company + category + description, formatting-insensitive
    event.dedup_key = f"{clean_name.lower()}|{category}|{clean_description}"
    return event


def validate_all(raw_events: list[RawEvent]) -> tuple[list[CleanEvent], list[RejectedEvent]]:
    clean, rejected = [], []
    for raw in raw_events:
        result = validate_event(raw)
        if isinstance(result, CleanEvent):
            clean.append(result)
        else:
            rejected.append(result)
    return clean, rejected
