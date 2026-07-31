"""
Duplicates are defined by the brief as: same company + category + description,
even when formatting differs (see validators.normalize_company_name /
normalize_category / the lowercased description in CleanEvent.dedup_key).

event_id is deliberately NOT part of the key - 7 of the 10 planted duplicates
carry a fresh event_id, so keying on it would miss most of them
(see DATA_DICTIONARY.md "On event_id").

Strategy: keep the most confident record in each duplicate group. If
confidence ties, keep the most recent one. This is one defensible choice
among several - "keep first seen" would work too - and is called out in
the README.
"""
from app.models.event import CleanEvent
from app.utils.dates import days_since


def _better(a: CleanEvent, b: CleanEvent) -> CleanEvent:
    if a.confidence != b.confidence:
        return a if a.confidence > b.confidence else b
    return a if days_since(a.published_at) < days_since(b.published_at) else b


def deduplicate(events: list[CleanEvent]) -> tuple[list[CleanEvent], int]:
    """Returns (deduplicated_events, number_of_duplicates_dropped)."""
    best_by_key: dict[str, CleanEvent] = {}
    for event in events:
        existing = best_by_key.get(event.dedup_key)
        best_by_key[event.dedup_key] = event if existing is None else _better(existing, event)

    deduped = list(best_by_key.values())
    dropped = len(events) - len(deduped)
    return deduped, dropped
