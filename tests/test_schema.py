import pytest
from pydantic import ValidationError

from cost_per_resolved_case.schema import CallRecord, Outcome, Step, check_consistent_outcomes


def _model_call(**overrides: object) -> CallRecord:
    fields: dict[str, object] = {
        "case_id": "case-00001",
        "step": "draft",
        "model": "model-a",
        "input_tokens": 1_200,
        "output_tokens": 300,
        "outcome": "resolved",
    }
    fields.update(overrides)
    return CallRecord.model_validate(fields)


def test_valid_model_call_parses_enums() -> None:
    record = _model_call()
    assert record.step is Step.DRAFT
    assert record.outcome is Outcome.RESOLVED
    assert record.review_minutes == 0.0


def test_valid_human_review() -> None:
    record = CallRecord(
        case_id="case-00002",
        step=Step.HUMAN_REVIEW,
        review_minutes=7.5,
        outcome=Outcome.ESCALATED,
    )
    assert record.model is None


@pytest.mark.parametrize("field", ["input_tokens", "output_tokens", "tool_calls", "retries"])
def test_negative_counts_are_rejected(field: str) -> None:
    with pytest.raises(ValidationError):
        _model_call(**{field: -1})


def test_unknown_outcome_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _model_call(outcome="closed")


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _model_call(cost_usd=0.01)


def test_model_call_must_name_a_model() -> None:
    with pytest.raises(ValidationError, match="must name a model"):
        _model_call(model=None)


def test_model_call_cannot_carry_review_minutes() -> None:
    with pytest.raises(ValidationError, match="review minutes"):
        _model_call(review_minutes=3.0)


def test_human_review_cannot_name_a_model() -> None:
    with pytest.raises(ValidationError, match="must not name a model"):
        CallRecord(
            case_id="case-00003",
            step=Step.HUMAN_REVIEW,
            model="model-a",
            review_minutes=5.0,
            outcome=Outcome.ESCALATED,
        )


def test_human_review_cannot_carry_tokens() -> None:
    with pytest.raises(ValidationError, match="tokens"):
        CallRecord(
            case_id="case-00003",
            step=Step.HUMAN_REVIEW,
            input_tokens=10,
            outcome=Outcome.ESCALATED,
        )


def test_records_are_immutable() -> None:
    record = _model_call()
    with pytest.raises(ValidationError):
        record.retries = 2  # type: ignore[misc]


def test_conflicting_outcomes_for_one_case_are_rejected() -> None:
    records = [_model_call(step="triage"), _model_call(outcome="reopened")]
    with pytest.raises(ValueError, match="conflicting outcomes"):
        check_consistent_outcomes(records)


def test_consistent_outcomes_pass() -> None:
    check_consistent_outcomes([_model_call(step="triage"), _model_call()])
