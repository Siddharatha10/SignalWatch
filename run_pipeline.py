#!/usr/bin/env python3
"""
Run the full SignalWatch pipeline once, from the command line.

    python run_pipeline.py            # tries the mock API, falls back to disk
    python run_pipeline.py --no-api   # reads events_api.json directly

Writes everything to outputs/ and prints the /ingest-style summary.
"""
import argparse
import json

from app.pipeline import run_pipeline

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-api", action="store_true",
                         help="skip the HTTP call and read events_api.json directly")
    args = parser.parse_args()

    result = run_pipeline(use_api=not args.no_api)
    print(json.dumps(result["summary"], indent=2))
    print(f"\nstats: {result['stats']}")
    print(f"chart: {result['chart_path']}")
