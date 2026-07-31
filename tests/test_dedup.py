from app.models.event import CleanEvent
from app.processing.dedup import deduplicate


def _event(**overrides):
    base = dict(
        event_id="EVT-1",
        company_name="Northstar Logistics",
        category="supply_chain",
        severity=4,
        confidence=0.85,
        published_at="2026-07-20T10:30:00Z",
        country="India",
        source="Test Wire",
        description="operations were disrupted by a transport strike.",
        origin="test",
    )
    base.update(overrides)
    event = CleanEvent(**base)
    event.dedup_key = f"{event.company_name.lower()}|{event.category}|{event.description}"
    return event


def test_exact_duplicate_is_dropped():
    a = _event(event_id="EVT-1")
    b = _event(event_id="EVT-2")  # different id, same content - still a duplicate per the brief
    deduped, dropped = deduplicate([a, b])
    assert len(deduped) == 1
    assert dropped == 1


def test_different_company_is_not_a_duplicate():
    a = _event(company_name="Northstar Logistics")
    b = _event(company_name="Cobalt Financial Group")
    b.dedup_key = f"{b.company_name.lower()}|{b.category}|{b.description}"
    deduped, dropped = deduplicate([a, b])
    assert len(deduped) == 2
    assert dropped == 0


def test_higher_confidence_record_is_kept():
    weak = _event(event_id="EVT-1", confidence=0.4)
    strong = _event(event_id="EVT-2", confidence=0.9)
    deduped, _ = deduplicate([weak, strong])
    assert deduped[0].confidence == 0.9


def test_empty_input_returns_empty_output():
    deduped, dropped = deduplicate([])
    assert deduped == []
    assert dropped == 0
