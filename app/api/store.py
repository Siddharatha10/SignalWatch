"""
Tiny in-memory store. POST /ingest fills it; the GET endpoints read from it.
Not a database - the brief scopes SQLite/Postgres/Mongo as a Level 2 stretch
goal, and an in-memory store keeps Level 1 easy to run with zero setup.
On startup we try to reload the last run's outputs from disk so GET
endpoints have something to serve even before /ingest is called again.
"""
import json
import os

from app.config import OUTPUT_DIR
from app.utils.logger import get_logger

log = get_logger(__name__)


class Store:
    def __init__(self) -> None:
        self.companies: list[dict] = []
        self.events: list[dict] = []
        self.rejects: list[dict] = []
        self.stats: dict = {}
        self.last_summary: dict | None = None

    def update(self, result: dict) -> None:
        self.companies = result["companies"]
        self.events = result["events"]
        self.rejects = result["rejects"]
        self.stats = result["stats"]
        self.last_summary = result["summary"]

    def load_from_disk(self) -> None:
        companies_path = os.path.join(OUTPUT_DIR, "company_risk_scores.json")
        events_path = os.path.join(OUTPUT_DIR, "events_scored.json")
        if os.path.exists(companies_path) and os.path.exists(events_path):
            with open(companies_path, encoding="utf-8") as fh:
                self.companies = json.load(fh)
            with open(events_path, encoding="utf-8") as fh:
                self.events = json.load(fh)
            log.info("store: preloaded %d companies / %d events from outputs/",
                      len(self.companies), len(self.events))


store = Store()
