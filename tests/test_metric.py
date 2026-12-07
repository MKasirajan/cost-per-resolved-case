import pytest

from cost_per_resolved_case.metric import (
    cost_per_resolved_case,
    is_resolved,
    record_cost,
    summarise,
)
from cost_per_resolved_case.pricing import ModelPrice, Pricing
from cost_per_resolved_case.schema import CallRecord, Outcome, Step
from cost_per_resolved_case.synthetic import GeneratorConfig, generate

# Illustrative prices: 10,000 input tokens cost $0.02 on model A and $0.06 on
# model B, and 10 minutes of reviewer time cost $4.
PRICING = Pricing(
    models={
        "model-a": ModelPrice(input_per_million_tokens=2.0, output_per_million_tokens=0.0),
        "model-b": ModelPrice(input_per_million_tokens=6.0, output_per_million_tokens=0.0),
    },
    tool_call=0.01,
    reviewer_per_hour=24.0,
)


def _call(case_id: str, outcome: Outcome, model: str = "model-a", **fields: int) -> CallRecord:
    return CallRecord(
        case_id=case_id,
        step=Step.DRAFT,
        model=model,
        input_tokens=fields.pop("input_tokens", 10_000),
        outcome=outcome,
        **fields,
    )


def _review(case_id: str, minutes: float = 10.0) -> CallRecord:
    return CallRecord(
        case_id=case_id,
        step=Step.HUMAN_REVIEW,
        review_minutes=minutes,
        outcome=Outcome.ESCALATED,
    )


def _workload(model: str, cases: int, escalated: int) -> list[CallRecord]:
    """One model call per case; escalated cases also get 10 minutes of review."""
    records: list[CallRecord] = []
    for index in range(cases):
        case_id = f"case-{index:05d}"
        outcome = Outcome.ESCALATED if index < escalated else Outcome.RESOLVED
        records.append(_call(case_id, outcome, model=model))
        if outcome is Outcome.ESCALATED:
            records.append(_review(case_id))
    return records


@pytest.mark.parametrize(
    ("model", "escalated", "expected"),
    [("model-a", 300, 1.22), ("model-b", 100, 0.46)],
)
def test_newsletter_example(model: str, escalated: int, expected: float) -> None:
    # Model A: $0.02 a case in model calls, 70% resolved without a person.
    # Model B: $0.06 a case, 90%. $4 of staff time for each case passed on.
    records = _workload(model, cases=1_000, escalated=escalated)
    assert cost_per_resolved_case(records, PRICING) == pytest.approx(expected)


def test_escalated_cases_count_as_resolved() -> None:
    assert is_resolved(Outcome.RESOLVED)
    assert is_resolved(Outcome.ESCALATED)
    assert not is_resolved(Outcome.REOPENED)


def test_reopened_cases_add_cost_but_not_resolutions() -> None:
    records = [_call("case-1", Outcome.RESOLVED), _call("case-2", Outcome.REOPENED)]
    summary = summarise(records, PRICING)

    assert summary.cases == 2
    assert summary.resolved_cases == 1
    assert summary.reopened_cases == 1
    assert summary.total_cost == pytest.approx(0.04)
    assert summary.cost_per_resolved_case == pytest.approx(0.04)


def test_no_records_gives_no_metric() -> None:
    summary = summarise([], PRICING)
    assert summary.cases == 0
    assert summary.total_cost == 0.0
    assert summary.cost_per_resolved_case is None


def test_all_reopened_gives_no_metric_but_keeps_the_cost() -> None:
    records = [_call(f"case-{i}", Outcome.REOPENED) for i in range(3)]
    summary = summarise(records, PRICING)

    assert summary.resolved_cases == 0
    assert summary.reopened_cases == 3
    assert summary.total_cost == pytest.approx(0.06)
    assert summary.cost_per_resolved_case is None
    assert cost_per_resolved_case(records, PRICING) is None


def test_retries_repeat_tokens_and_tool_calls() -> None:
    once = record_cost(_call("case-1", Outcome.RESOLVED, tool_calls=2), PRICING)
    thrice = record_cost(_call("case-1", Outcome.RESOLVED, tool_calls=2, retries=2), PRICING)

    assert once.model == pytest.approx(0.02)
    assert once.tools == pytest.approx(0.02)
    assert thrice.model == pytest.approx(3 * once.model)
    assert thrice.tools == pytest.approx(3 * once.tools)


def test_review_record_costs_only_reviewer_time() -> None:
    cost = record_cost(_review("case-1", minutes=15.0), PRICING)
    assert (cost.model, cost.tools) == (0.0, 0.0)
    assert cost.review == pytest.approx(6.0)
    assert cost.total == pytest.approx(6.0)


def test_summary_splits_spend_and_counts_cases_once() -> None:
    records = [
        _call("case-1", Outcome.ESCALATED, tool_calls=1),
        _call("case-1", Outcome.ESCALATED),
        _review("case-1"),
        _call("case-2", Outcome.RESOLVED),
    ]
    summary = summarise(records, PRICING)

    assert summary.cases == 2
    assert summary.resolved_cases == 2
    assert summary.escalated_cases == 1
    assert summary.model_cost == pytest.approx(0.06)
    assert summary.tool_cost == pytest.approx(0.01)
    assert summary.review_cost == pytest.approx(4.0)
    assert summary.total_cost == pytest.approx(4.07)
    assert summary.currency == "USD"


def test_unpriced_model_raises() -> None:
    with pytest.raises(KeyError, match="model-z"):
        summarise([_call("case-1", Outcome.RESOLVED, model="model-z")], PRICING)


def test_conflicting_outcomes_raise() -> None:
    records = [_call("case-1", Outcome.RESOLVED), _call("case-1", Outcome.REOPENED)]
    with pytest.raises(ValueError, match="conflicting outcomes"):
        summarise(records, PRICING)


def test_runs_on_synthetic_logs() -> None:
    records = generate(GeneratorConfig(cases=200, seed=7))
    summary = summarise(records, PRICING)

    assert summary.cases == 200
    assert 0 < summary.resolved_cases <= 200
    assert summary.resolved_cases + summary.reopened_cases == summary.cases
    assert summary.cost_per_resolved_case is not None
    # Reopened cases add cost without adding resolutions, so the metric is
    # never lower than the plain average cost per case.
    assert summary.cost_per_resolved_case >= summary.total_cost / summary.cases
