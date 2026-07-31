import csv
from app.models.event import RawEvent
from app.utils.logger import get_logger

log = get_logger(__name__)


def read_csv_events(path: str) -> list[RawEvent]:
    """Read events.csv into RawEvent objects. Blank cells become None."""
    events = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            clean_row = {k: (v if v not in ("", None) else None) for k, v in row.items()}
            events.append(RawEvent(
                event_id=clean_row.get("event_id"),
                company_name=clean_row.get("company_name"),
                category=clean_row.get("category"),
                severity=clean_row.get("severity"),
                confidence=clean_row.get("confidence"),
                published_at=clean_row.get("published_at"),
                country=clean_row.get("country"),
                source=clean_row.get("source"),
                description=clean_row.get("description"),
                origin="csv",
            ))
    log.info("csv: read %d records from %s", len(events), path)
    return events
