from app.models.event import RawEvent
from app.processing.validators import (
    validate_event, normalize_company_name, normalize_category, normalize_country,
)
from app.models.event import CleanEvent, RejectedEvent


def _raw(**overrides):
    base = dict(
        event_id="EVT-1",
        company_name="Acme Corp",
        category="cybersecurity",
        severity=3,
        confidence=0.7,
        published_at="2026-07-20T10:30:00Z",
        country="India",
        source="Test Wire",
        description="A test event.",
        origin="test",
    )
    base.update(overrides)
    return RawEvent(**base)


def test_valid_record_is_accepted():
    result = validate_event(_raw())
    assert isinstance(result, CleanEvent)
    assert result.severity == 3
    assert result.category == "cybersecurity"


def test_missing_company_name_is_rejected():
    result = validate_event(_raw(company_name=""))
    assert isinstance(result, RejectedEvent)
    assert "company_name" in result.reason


def test_severity_out_of_range_is_rejected():
    for bad in (0, 7, "high"):
        result = validate_event(_raw(severity=bad))
        assert isinstance(result, RejectedEvent), f"severity={bad!r} should be rejected"


def test_confidence_out_of_range_is_rejected():
    for bad in (1.4, -0.2):
        result = validate_event(_raw(confidence=bad))
        assert isinstance(result, RejectedEvent), f"confidence={bad!r} should be rejected"


def test_unparseable_date_is_rejected():
    result = validate_event(_raw(published_at="not-a-date"))
    assert isinstance(result, RejectedEvent)


def test_numbers_arriving_as_strings_are_coerced():
    result = validate_event(_raw(severity="4", confidence="0.85"))
    assert isinstance(result, CleanEvent)
    assert result.severity == 4
    assert result.confidence == 0.85


def test_all_six_date_formats_parse():
    formats = [
        "2026-07-20T10:30:00Z",
        "2026-07-20 10:30:00",
        "2026/07/20 10:30",
        "20-07-2026",
        "July 3, 2026",
        "03 Jul 2026",
    ]
    for value in formats:
        result = validate_event(_raw(published_at=value))
        assert isinstance(result, CleanEvent), f"{value!r} should parse"


def test_one_bad_record_does_not_raise():
    # the whole point of validate_event: never throw, always return something
    weird = _raw(severity=None, confidence=None, published_at=None, company_name=None)
    result = validate_event(weird)
    assert isinstance(result, RejectedEvent)


def test_normalize_company_name_collapses_formatting_noise():
    assert normalize_company_name("  kestrel   airlines  ") == "Kestrel Airlines"
    assert normalize_company_name("Northstar Logistics,") == "Northstar Logistics"


def test_normalize_category_handles_known_variants():
    variants = ["Cyber Security", "CYBER_SECURITY", "cyber", "cyber-security"]
    for v in variants:
        assert normalize_category(v) == "cybersecurity"
    assert normalize_category("FRAUD") == "fraud_reputation"
    assert normalize_category("not_a_real_category") is None


def test_normalize_country_expands_known_acronyms():
    assert normalize_country("usa") == "United States"
    assert normalize_country(" India ") == "India"
    assert normalize_country(None) is None
