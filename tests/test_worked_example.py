from pathlib import Path

import pytest

from cost_per_resolved_case.leaks import Leak, breakdown
from cost_per_resolved_case.metric import summarise
from cost_per_resolved_case.pricing import load_pricing
from cost_per_resolved_case.schema import Outcome, Step
from cost_per_resolved_case.worked_example import MODEL_A, MODEL_B, Scenario, scenario_records

PRICING = load_pricing(Path(__file__).parents[1] / "examples" / "newsletter" / "pricing.yaml")


@pytest.mark.parametrize(
    ("scenario", "model_cost", "review_cost", "expected"),
    [(MODEL_A, 20.0, 1_200.0, 1.22), (MODEL_B, 60.0, 400.0, 0.46)],
)
def test_reproduces_the_newsletter_numbers(
    scenario: Scenario, model_cost: float, review_cost: float, expected: float
) -> None:
    summary = summarise(scenario_records(scenario), PRICING)
    assert summary.cases == 1_000
    assert summary.resolved_cases == 1_000
    assert summary.model_cost == pytest.approx(model_cost)
    assert summary.review_cost == pytest.approx(review_cost)
    assert summary.cost_per_resolved_case == pytest.approx(expected)


def test_dearer_model_is_about_sixty_percent_cheaper_per_resolved_case() -> None:
    a = summarise(scenario_records(MODEL_A), PRICING).cost_per_resolved_case
    b = summarise(scenario_records(MODEL_B), PRICING).cost_per_resolved_case
    assert a is not None and b is not None
    assert 1 - b / a == pytest.approx(0.62, abs=0.01)


def test_escalated_split_is_exact() -> None:
    records = scenario_records(MODEL_A, cases=10)
    reviews = [r for r in records if r.step is Step.HUMAN_REVIEW]
    assert len(reviews) == 3
    assert all(r.outcome is Outcome.ESCALATED for r in reviews)


def test_leak_breakdown_puts_the_staff_time_under_human_review() -> None:
    result = breakdown(scenario_records(MODEL_A), PRICING)
    assert result.base == pytest.approx(20.0)
    assert result.leaks[Leak.HUMAN_REVIEW] == pytest.approx(1_200.0)
    assert result.share(Leak.HUMAN_REVIEW) == pytest.approx(1_200 / 1_220)


def test_negative_cases_rejected() -> None:
    with pytest.raises(ValueError, match="zero or more"):
        scenario_records(MODEL_A, cases=-1)
