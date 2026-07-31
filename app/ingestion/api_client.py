import json
import time
import requests

from app.config import (
    API_BASE_URL, API_EVENTS_PATH, API_PAGE_SIZE,
    API_MAX_RETRIES, API_RETRY_BACKOFF_SECONDS, API_TIMEOUT_SECONDS,
    JSON_FALLBACK_PATH,
)
from app.models.event import RawEvent
from app.utils.logger import get_logger

log = get_logger(__name__)


def _fetch_page(page: int) -> dict:
    """GET one page, retrying on timeout / connection errors / 5xx."""
    url = f"{API_BASE_URL}{API_EVENTS_PATH}"
    params = {"page": page, "page_size": API_PAGE_SIZE}

    last_error = None
    for attempt in range(1, API_MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=API_TIMEOUT_SECONDS)
            if resp.status_code >= 500:
                raise requests.HTTPError(f"server returned {resp.status_code}")
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, json.JSONDecodeError) as exc:
            last_error = exc
            log.warning("api page %d attempt %d/%d failed: %s",
                        page, attempt, API_MAX_RETRIES, exc)
            if attempt < API_MAX_RETRIES:
                time.sleep(API_RETRY_BACKOFF_SECONDS * attempt)  # simple linear backoff

    raise RuntimeError(f"could not fetch page {page} after {API_MAX_RETRIES} attempts") from last_error


def _from_dict(d: dict) -> RawEvent:
    return RawEvent(
        event_id=d.get("event_id"),
        company_name=d.get("company_name"),
        category=d.get("category"),
        severity=d.get("severity"),
        confidence=d.get("confidence"),
        published_at=d.get("published_at"),
        country=d.get("country"),
        source=d.get("source"),
        description=d.get("description"),
        origin="api",
    )


def read_events_from_disk() -> list[RawEvent]:
    """Read events_api.json directly - the same 90 records, no server required."""
    with open(JSON_FALLBACK_PATH, encoding="utf-8") as fh:
        raw = json.load(fh)
    events = [_from_dict(r) for r in raw]
    log.info("disk: %d records read from %s", len(events), JSON_FALLBACK_PATH)
    return events


def fetch_all_events() -> list[RawEvent]:
    """
    Walk every page of /api/v1/events until has_more is False.
    If the server can't be reached at all, fall back to reading
    events_api.json directly - same 90 records, no server required.
    """
    try:
        events: list[RawEvent] = []
        page = 1
        while True:
            payload = _fetch_page(page)
            results = payload.get("results", [])
            events.extend(_from_dict(r) for r in results)
            log.info("api: page %d/%s -> %d records", page, payload.get("total_pages", "?"), len(results))
            if not payload.get("has_more", False):
                break
            page += 1
        log.info("api: %d records total", len(events))
        return events

    except Exception as exc:  # noqa: BLE001 - deliberately broad, this is a network boundary
        log.warning("api unreachable (%s) - falling back to %s", exc, JSON_FALLBACK_PATH)
        return read_events_from_disk()
