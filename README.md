# SignalWatch

Turns messy public-event data into company risk intelligence. Built for the
Velaris Intelligence SDE Intern take-home.

## 1. Overview

Two messy sources (a paginated REST API + a CSV), 150 records, deliberately
full of duplicates, bad values, and six different date formats. The pipeline:

```
collect (API + CSV) → clean & normalize → dedupe → score & aggregate (PySpark) → serve (REST API)
```

Event-level risk scores and company-level aggregation follow the formula in
the brief exactly. Everything that can go wrong with a record (bad severity,
unparseable date, missing company name...) is caught, logged with a reason,
and written to `outputs/rejects.json` - one bad row never kills the run.

## 2. Architecture

```
app/
  config.py            constants: paths, category aliases, scoring rules
  pipeline.py           orchestrates the six steps end to end
  models/event.py       RawEvent / CleanEvent / RejectedEvent dataclasses
  ingestion/
    api_client.py        paginated GETs against the mock API, retry + backoff,
                          falls back to reading events_api.json if the server
                          is unreachable
    csv_reader.py         reads events.csv
  processing/
    validators.py         type coercion, field validation, normalization
    dedup.py               company + category + description dedup
    spark_pipeline.py      PySpark: event scoring + company aggregation
    analytics.py           NumPy stats + the matplotlib chart
  api/
    main.py                FastAPI app, all 5 endpoints
    store.py               tiny in-memory store, preloads from outputs/ on boot
    schemas.py              pydantic response models
data/                events.csv, events_api.json, mock_api.py (as supplied)
outputs/             everything the pipeline writes
tests/               pytest suite
run_pipeline.py      CLI entry point, runs the pipeline without the API
```

**Why this shape:** each pipeline stage is a pure function that takes the
previous stage's output and returns the next one (`RawEvent → CleanEvent /
RejectedEvent → deduped list → Spark DataFrame → summary`). That's what makes
it testable without spinning up the API or the mock server for most tests.

## 3. Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Needs a JVM on the PATH for PySpark (Java 11/17/21 all work).

### Run the pipeline standalone

```bash
python data/mock_api.py &          # optional - falls back to events_api.json if skipped
python run_pipeline.py
```

Writes everything to `outputs/`: `events_scored.json`, `company_risk_scores.
{json,csv,parquet}`, `rejects.json`, `top_company_risks.png`.

### Run the API

```bash
python data/mock_api.py &          # same as above, optional
uvicorn app.api.main:app --reload
```

Then `POST http://127.0.0.1:8000/ingest` to run the pipeline and populate the
store, or just hit the `GET` endpoints straight away - they preload the last
run's output from `outputs/` on startup.

To point at a mock API running somewhere other than `localhost:9000`:
```bash
export SIGNALWATCH_API_URL=http://127.0.0.1:9100
```

### Tests

```bash
pytest
```
27 tests, ~30s (most of that is Spark session startup, shared across tests via
a session-scoped fixture in `tests/conftest.py`).

## 4. API docs

| Method | Endpoint | Notes |
|---|---|---|
| GET | `/health` | `{"status": "healthy"}` |
| POST | `/ingest` | runs the full pipeline, returns the summary |
| GET | `/companies` | filters: `risk_level`, `country`, `minimum_score`, `limit` |
| GET | `/companies/{company_name}` | case-insensitive match, 404 if not found |
| GET | `/events` | needs **at least two** of `company`, `category`, `min_score`, `country`, `date_from`/`date_to` - fewer than two returns 400 |

Interactive docs at `/docs` once the server is running (FastAPI's default).

## 5. Risk-scoring explanation

Straight from the brief, implemented in `processing/spark_pipeline.py`:

```
Event Risk Score   = min(100, severity × 20 × confidence × recency_weight)
Company Risk Score = average of that company's five highest event scores
                      (all of them if the company has fewer than five)
```

Recency weight: 1.0 for ≤7 days old, 0.8 for 8-30 days, 0.6 beyond that, all
measured against a configurable `as_of` date that defaults to `now()` (a
UTC-aware `datetime`, passed straight into `run_pipeline()`). Classification:
Low 0-39.99, Medium 40-69.99, High 70-100. All scores rounded to 2dp.

**On low-confidence records:** kept, not filtered. The formula already
multiplies by confidence, so a weak signal (confidence 0.1) naturally pulls
its own event score down instead of needing a separate cutoff.

## 6. Deduplication strategy

Two records are the same event if they share **company + category +
description**, after normalizing away formatting noise (case, whitespace,
punctuation) - not `event_id`, because 7 of the 10 planted duplicates arrive
with a brand-new `event_id`. Keying on it would only catch 3.

When a group of duplicates is found, the record with the **highest
confidence** is kept (ties broken by "most recent"). Keeping "first seen"
would be equally defensible - I chose highest-confidence because it's the
more informative record to carry into scoring.

## 7. Assumptions

- Company name normalization fixes whitespace/casing/trailing punctuation
  but does **not** merge different legal suffixes (`Ltd.` vs `Pvt Ltd`) -
  that's a business-registry lookup, not a formatting fix, and merging them
  automatically risks silently combining two different entities.
- Country values are mapped through a small alias table (`USA`/`U.S.A.` →
  `United States`, etc.) and title-cased otherwise. Not exhaustive - see
  known limitations.
- `event_id` is optional in the cleaned output; several source records ship
  with it blank, matching `DATA_DICTIONARY.md`.
- The in-memory store is intentionally not a database. The brief scopes
  SQLite/Postgres as a Level 2 stretch goal; an in-memory store keeps Level 1
  runnable with zero setup, and it persists results to `outputs/` between
  restarts so the GET endpoints aren't empty after a redeploy.

## 8. Known limitations

- Country alias table is small (`USA`, `UK`, `UAE`, `AUS`) - a country with
  a variant not in the list is just title-cased, not normalized.
- The in-memory store isn't safe for concurrent writers; fine for a take-home,
  not for production traffic.
- No auth on the API - out of scope per the brief's Level 3 list.
- Dedup found 8 of the ~10 planted duplicate pairs on this dataset. The two
  misses are pairs with genuinely different descriptions (different city,
  different amount) that just *read* similar - I checked them by hand and
  they're distinct events, not a stricter-key miss.

## 9. What I'd improve with more time

- Swap the in-memory store for SQLite so `/ingest` results survive a crash,
  not just a clean restart.
- Make the country alias table data-driven (a small JSON file) instead of a
  Python dict, so it's editable without a redeploy.
- Add an integration test that spins up `mock_api.py` in a subprocess and
  exercises the real retry/pagination path, instead of only testing the
  fallback-to-disk path in CI.
- Cache the Spark session across `/ingest` calls instead of starting a new
  one per request - right now each ingest pays ~15s of Spark startup cost.

## AI tools used

Built with Claude (Anthropic) as a pair-programmer for scaffolding the
project structure, the PySpark aggregation logic, and the test suite. I
reviewed and ran everything against the supplied data pack myself - happy to
walk through any part of it, debug a record live, or change the scoring rule
on the spot.
