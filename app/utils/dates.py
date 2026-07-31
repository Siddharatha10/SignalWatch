"""
The data pack uses six different date formats (see DATA_DICTIONARY.md §2).
This module tries each known format in turn and returns a single ISO 8601
UTC string, or None if nothing matches.
"""
from datetime import datetime, timezone

# Ordered roughly by how common each format is in the pack.
KNOWN_FORMATS = [
    "%Y-%m-%dT%H:%M:%SZ",   # 2026-07-20T10:30:00Z
    "%Y-%m-%d %H:%M:%S",    # 2026-07-20 10:30:00
    "%Y/%m/%d %H:%M",       # 2026/07/20 10:30
    "%d-%m-%Y",             # 20-07-2026
    "%B %d, %Y",            # July 3, 2026
    "%d %b %Y",             # 03 Jul 2026
]


def parse_published_at(value: str) -> str | None:
    """Return an ISO 8601 UTC string, or None if the value can't be parsed."""
    if not value or not isinstance(value, str):
        return None

    text = value.strip()
    for fmt in KNOWN_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
        except ValueError:
            continue
    return None


def days_since(iso_timestamp: str, as_of: datetime | None = None) -> float:
    """How many days old is this event, relative to `as_of` (defaults to now, UTC)."""
    as_of = as_of or datetime.now(timezone.utc)
    dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
    return (as_of - dt).total_seconds() / 86400
