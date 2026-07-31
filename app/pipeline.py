"""
The whole SignalWatch pipeline, start to finish. This is the one function
the API layer, the CLI, and the tests all call - so there's exactly one
place that defines "what does a full run mean".
"""
import csv
import json
import os
from datetime import datetime, timezone

from app.config import OUTPUT_DIR
from app.ingestion.api_client import fetch_all_events, read_events_from_disk
from app.ingestion.csv_reader import read_csv_events
from app.processing.validators import validate_all
from app.processing.dedup import deduplicate
from app.processing.spark_pipeline import (
    get_spark, events_to_dataframe, add_event_risk_scores, aggregate_by_company,
)
from app.processing.analytics import company_score_stats, plot_top_companies
from app.utils.logger import get_logger

log = get_logger(__name__)


def _write_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)


def _write_csv(path: str, rows: list[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not rows:
        open(path, "w").close()
        return
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_pipeline(as_of: datetime | None = None, use_api: bool = True) -> dict:
    """Runs all six steps from the brief and writes everything to outputs/."""
    as_of = as_of or datetime.now(timezone.utc)

    # 1. Collect
    api_events = fetch_all_events() if use_api else read_events_from_disk()
    csv_events = read_csv_events(os.path.join(os.path.dirname(OUTPUT_DIR), "data", "events.csv"))
    raw_events = api_events + csv_events
    log.info("collected %d raw records (%d api + %d csv)",
              len(raw_events), len(api_events), len(csv_events))

    # 2. Clean (validate + normalize)
    clean_events, rejected = validate_all(raw_events)
    log.info("validated: %d clean, %d rejected", len(clean_events), len(rejected))

    # 3. Dedupe
    deduped_events, duplicate_count = deduplicate(clean_events)
    log.info("dedup: %d unique events, %d duplicates dropped", len(deduped_events), duplicate_count)

    # 4 + 5. Process & score in PySpark
    spark = get_spark()
    try:
        df = events_to_dataframe(spark, deduped_events)
        scored_df = add_event_risk_scores(df, as_of=as_of)
        company_df = aggregate_by_company(scored_df)

        events_out = [row.asDict() for row in scored_df.collect()]
        companies_out = [row.asDict() for row in company_df.collect()]

        # 6. Serve - write JSON / CSV / Parquet outputs
        scored_df.write.mode("overwrite").parquet(os.path.join(OUTPUT_DIR, "events_scored.parquet"))
        company_df.write.mode("overwrite").parquet(os.path.join(OUTPUT_DIR, "company_risk_scores.parquet"))
    finally:
        spark.stop()

    _write_json(os.path.join(OUTPUT_DIR, "events_scored.json"), events_out)
    _write_json(os.path.join(OUTPUT_DIR, "company_risk_scores.json"), companies_out)
    _write_csv(os.path.join(OUTPUT_DIR, "company_risk_scores.csv"), companies_out)
    _write_json(os.path.join(OUTPUT_DIR, "rejects.json"),
                [{"raw": r.raw, "reason": r.reason} for r in rejected])

    stats = company_score_stats([c["risk_score"] for c in companies_out])
    chart_path = plot_top_companies(companies_out)

    summary = {
        "status": "completed",
        "received_records": len(raw_events),
        "valid_records": len(clean_events),
        "rejected_records": len(rejected),
        "duplicate_records": duplicate_count,
        "companies_processed": len(companies_out),
    }
    log.info("done: %s", summary)

    return {
        "summary": summary,
        "companies": companies_out,
        "events": events_out,
        "rejects": [{"raw": r.raw, "reason": r.reason} for r in rejected],
        "stats": stats,
        "chart_path": chart_path,
        "as_of": as_of.isoformat(),
    }
