from datetime import datetime, timezone
from app.models.event import CleanEvent
from app.processing.spark_pipeline import (
    events_to_dataframe, add_event_risk_scores, aggregate_by_company,
)

AS_OF = datetime(2026, 7, 24, tzinfo=timezone.utc)


def _event(**overrides):
    base = dict(
        event_id="EVT-1",
        company_name="Test Co",
        category="financial",
        severity=4,
        confidence=0.8,
        published_at="2026-07-20T00:00:00Z",  # 4 days before AS_OF -> recency weight 1.0
        country="India",
        source="Test Wire",
        description="a test event",
        origin="test",
    )
    base.update(overrides)
    return CleanEvent(**base)


def test_event_risk_score_matches_formula(spark):
    # severity 4 * 20 * confidence 0.8 * recency 1.0 = 64.0
    df = events_to_dataframe(spark, [_event()])
    scored = add_event_risk_scores(df, as_of=AS_OF).collect()[0]
    assert scored["event_risk_score"] == 64.0


def test_score_is_capped_at_100(spark):
    df = events_to_dataframe(spark, [_event(severity=5, confidence=1.0)])
    scored = add_event_risk_scores(df, as_of=AS_OF).collect()[0]
    assert scored["event_risk_score"] == 100.0  # raw would be 100, at the cap


def test_recency_weight_buckets(spark):
    cases = [
        ("2026-07-22T00:00:00Z", 1.0),   # 2 days old
        ("2026-07-10T00:00:00Z", 0.8),   # 14 days old
        ("2026-05-01T00:00:00Z", 0.6),   # >30 days old
    ]
    events = [_event(event_id=f"EVT-{i}", published_at=d) for i, (d, _) in enumerate(cases)]
    df = events_to_dataframe(spark, events)
    scored = add_event_risk_scores(df, as_of=AS_OF).collect()
    by_id = {row["event_id"]: row["recency_weight"] for row in scored}
    for i, (_, expected_weight) in enumerate(cases):
        assert by_id[f"EVT-{i}"] == expected_weight


def test_company_score_averages_top_five_events(spark):
    # 6 events, one very low outlier that should be excluded from the top-5 average
    events = [_event(event_id=f"EVT-{i}", severity=5, confidence=1.0) for i in range(5)]
    events.append(_event(event_id="EVT-low", severity=1, confidence=0.1))
    df = events_to_dataframe(spark, events)
    scored = add_event_risk_scores(df, as_of=AS_OF)
    company = aggregate_by_company(scored).collect()[0]
    assert company["risk_score"] == 100.0  # average of the five capped-at-100 events
    assert company["event_count"] == 6      # but all six are still counted


def test_classification_thresholds(spark):
    # severity/confidence chosen so each company lands cleanly in one bucket
    low = _event(company_name="Low Co", severity=1, confidence=0.3)      # 6.0
    medium = _event(company_name="Medium Co", severity=3, confidence=0.9)  # 54.0
    high = _event(company_name="High Co", severity=5, confidence=0.9)     # 90.0
    df = events_to_dataframe(spark, [low, medium, high])
    scored = add_event_risk_scores(df, as_of=AS_OF)
    companies = {row["company_name"]: row["risk_level"] for row in aggregate_by_company(scored).collect()}
    assert companies["Low Co"] == "Low"
    assert companies["Medium Co"] == "Medium"
    assert companies["High Co"] == "High"
