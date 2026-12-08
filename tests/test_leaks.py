import pytest

from cost_per_resolved_case.leaks import Leak, breakdown
from cost_per_resolved_case.metric import summarise
from cost_per_resolved_case.pricing import ModelPrice, Pricing
from cost_per_resolved_case.schema import CallRecord, Outcome, Step
from cost_per_resolved_case.synthetic import GeneratorConfig, generate

# Illustrative prices: 10,000 input tokens cost $0.02, a tool call $0.01 and
# 10 minutes of reviewer time $4.
PRICING = Pricing(
    models={"model-a": ModelPrice(input_per_million_tokens=2.0, output_per_million_tokens=0.0)},
    tool_call=0.01,
    reviewer_per_hour=24.0,
)


def _call(
    case_id: str,
    outcome: Outcome = Outcome.RESOLVED,
    step: Step = Step.DRAFT,
    **fields: int,
) -> CallRecord:
    return CallRecord(
        case_id=case_id,
        step=step,
        model="model-a",
        input_tokens=fields.pop("input_tokens", 10_000),
        outcome=outcome,
        **fields,
    )


def _review(case_id: str, outcome: Outcome = Outcome.ESCALATED) -> CallRecord:
    return CallRecord(case_id=case_id, step=Step.HUMAN_REVIEW, review_minutes=10.0, outcome=outcome)


def _only(leak: Leak, records: list[CallRecord]) -> float:
    """Return ``leak``'s total, checking that no other leak picked up any spend."""
    result = breakdown(records, PRICING)
    others = {other: value for other, value in result.leaks.items() if other is not leak}
    assert all(value == 0.0 for value in others.values()), others
    return result.leaks[leak]


def test_clean_call_is_all_base() -> None:
    result = breakdown([_call("case-1")], PRICING)
    assert result.base == pytest.approx(0.02)
    assert result.leak_total == 0.0
    assert result.total_cost == pytest.approx(0.02)


def test_reopened_case_takes_all_its_spend() -> None:
    records = [
        _call("case-1", Outcome.REOPENED, tool_calls=1, retries=1),
        _review("case-1", Outcome.REOPENED),
    ]
    assert _only(Leak.REOPENED, records) == pytest.approx(2 * 0.03 + 4.0)
    assert breakdown(records, PRICING).base == 0.0


def test_review_time_is_human_review() -> None:
    records = [_call("case-1", Outcome.ESCALATED), _review("case-1")]
    assert _only(Leak.HUMAN_REVIEW, records) == pytest.approx(4.0)


def test_extra_attempts_are_retries() -> None:
    result = breakdown([_call("case-1", retries=2)], PRICING)
    assert result.leaks[Leak.RETRIES] == pytest.approx(0.04)
    assert result.base == pytest.approx(0.02)


def test_second_call_of_a_step_is_rework() -> None:
    records = [_call("case-1"), _call("case-1", tool_calls=1), _call("case-2")]
    result = breakdown(records, PRICING)
    assert result.leaks[Leak.REWORK] == pytest.approx(0.03)
    assert result.base == pytest.approx(0.04)


def test_same_step_in_different_cases_is_not_rework() -> None:
    records = [_call("case-1", step=Step.TRIAGE), _call("case-2", step=Step.TRIAGE)]
    assert breakdown(records, PRICING).leaks[Leak.REWORK] == 0.0


def test_tool_spend_on_original_call_is_tool_calls() -> None:
    assert _only(Leak.TOOL_CALLS, [_call("case-1", tool_calls=3)]) == pytest.approx(0.03)


def test_input_above_budget_is_oversized_context() -> None:
    records = [_call("case-1", input_tokens=10_000)]
    result = breakdown(records, PRICING, context_budget_tokens=4_000)
    assert result.leaks[Leak.OVERSIZED_CONTEXT] == pytest.approx(0.012)
    assert result.base == pytest.approx(0.008)


def test_input_within_budget_is_not_oversized() -> None:
    result = breakdown([_call("case-1")], PRICING, context_budget_tokens=10_000)
    assert result.leaks[Leak.OVERSIZED_CONTEXT] == 0.0


def test_no_budget_means_no_oversized_context() -> None:
    result = breakdown([_call("case-1", input_tokens=1_000_000)], PRICING)
    assert result.leaks[Leak.OVERSIZED_CONTEXT] == 0.0


def test_negative_budget_raises() -> None:
    with pytest.raises(ValueError, match="context_budget_tokens"):
        breakdown([], PRICING, context_budget_tokens=-1)


def test_newsletter_model_a_is_mostly_human_review() -> None:
    # 1,000 cases at $0.02 in model calls, 300 passed to a person at $4 each.
    records: list[CallRecord] = []
    for index in range(1_000):
        outcome = Outcome.ESCALATED if index < 300 else Outcome.RESOLVED
        records.append(_call(f"case-{index}", outcome))
        if outcome is Outcome.ESCALATED:
            records.append(_review(f"case-{index}"))

    result = breakdown(records, PRICING)
    parts = result.per_resolved_case()

    assert parts is not None
    assert parts["base"] == pytest.approx(0.02)
    assert parts["human_review"] == pytest.approx(1.20)
    assert sum(parts.values()) == pytest.approx(1.22)
    assert result.share(Leak.HUMAN_REVIEW) == pytest.approx(1200 / 1220)


def test_nothing_resolved_gives_no_per_case_view() -> None:
    result = breakdown([_call("case-1", Outcome.REOPENED)], PRICING)
    assert result.per_resolved_case() is None
    assert result.share(Leak.REOPENED) == pytest.approx(1.0)


def test_empty_logs() -> None:
    result = breakdown([], PRICING)
    assert result.total_cost == 0.0
    assert result.share(Leak.RETRIES) == 0.0
    assert result.per_resolved_case() is None


def test_conflicting_outcomes_raise() -> None:
    with pytest.raises(ValueError, match="conflicting outcomes"):
        breakdown([_call("case-1"), _call("case-1", Outcome.REOPENED)], PRICING)


@pytest.mark.parametrize("budget", [None, 0, 1_500, 3_000])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_parts_add_up_to_the_total_on_synthetic_logs(budget: int | None, seed: int) -> None:
    pricing = Pricing(
        models={
            "model-a": ModelPrice(input_per_million_tokens=1.25, output_per_million_tokens=5.0)
        },
        tool_call=0.001,
        reviewer_per_hour=24.0,
    )
    records = generate(GeneratorConfig(cases=300, seed=seed, retry_rate=0.2))
    # Repeat some draft calls so rework shows up too.
    records += [r for r in records if r.step is Step.DRAFT and r.case_id.endswith("7")]

    summary = summarise(records, pricing)
    result = breakdown(records, pricing, context_budget_tokens=budget)

    assert result.total_cost == pytest.approx(summary.total_cost)
    assert result.resolved_cases == summary.resolved_cases
    assert result.cases == summary.cases
    assert result.base >= 0.0
    assert all(value >= 0.0 for value in result.leaks.values())
    assert sum(result.share(leak) for leak in Leak) + result.base / result.total_cost == (
        pytest.approx(1.0)
    )

    parts = result.per_resolved_case()
    assert parts is not None
    assert sum(parts.values()) == pytest.approx(summary.cost_per_resolved_case)
    for leak in (Leak.REOPENED, Leak.HUMAN_REVIEW, Leak.RETRIES, Leak.REWORK, Leak.TOOL_CALLS):
        assert result.leaks[leak] > 0.0
