"""
Central place for every constant the pipeline needs.
Nothing here does any work - it's just numbers and paths so they aren't
scattered across five files.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "outputs")

CSV_PATH = os.path.join(DATA_DIR, "events.csv")
JSON_FALLBACK_PATH = os.path.join(DATA_DIR, "events_api.json")

# mock_api.py settings - only used if RUN_MODE=api
API_BASE_URL = os.environ.get("SIGNALWATCH_API_URL", "http://127.0.0.1:9000")
API_EVENTS_PATH = "/api/v1/events"
API_PAGE_SIZE = 50
API_MAX_RETRIES = 3
API_RETRY_BACKOFF_SECONDS = 1.0
API_TIMEOUT_SECONDS = 5

# Canonical categories the validator maps everything into.
CANONICAL_CATEGORIES = {
    "cybersecurity",
    "legal_regulatory",
    "financial",
    "supply_chain",
    "leadership",
    "fraud_reputation",
}

# Messy source values -> canonical value.
# Keys are already normalised: lowercased, spaces/dashes collapsed to "_".
# See utils.normalize_category_key() - it must produce the same shape.
CATEGORY_ALIASES = {
    "cyber_security": "cybersecurity",
    "cyber": "cybersecurity",
    "financial_distress": "financial",
    "finance": "financial",
    "leadership_change": "leadership",
    "management": "leadership",
    "fraud": "fraud_reputation",
    "reputation": "fraud_reputation",
    "regulatory": "legal_regulatory",
    "legal": "legal_regulatory",
}

# Risk scoring, straight from the brief.
RECENCY_WEIGHTS = (
    (7, 1.0),    # 0-7 days
    (30, 0.8),   # 8-30 days
    (float("inf"), 0.6),  # more than 30 days
)

RISK_LEVELS = (
    (39.99, "Low"),
    (69.99, "Medium"),
    (100.0, "High"),
)

TOP_N_EVENTS_FOR_COMPANY_SCORE = 5
