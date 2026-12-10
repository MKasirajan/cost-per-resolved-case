"""Keep the numbers shown in README.md honest."""

import pytest

from cost_per_resolved_case.leaks import breakdown
from cost_per_resolved_case.metric import summarise
from cost_per_resolved_case.pricing import ModelPrice, Pricing
from cost_per_resolved_case.synthetic import GeneratorConfig, generate


def test_library_example_matches_readme() -> None:
    pricing = Pricing(
        models={
            "model-a": ModelPrice(input_per_million_tokens=5.0, output_per_million_tokens=25.0)
        },
        tool_call=0.001,
        reviewer_per_hour=24.0,
    )
    records = generate(GeneratorConfig(cases=1_000, seed=7))

    summary = summarise(records, pricing)
    assert summary.cases == 1_000
    assert summary.resolved_cases == 966
    assert summary.cost_per_resolved_case is not None
    assert f"{summary.cost_per_resolved_case:.2f}" == "1.06"

    parts = breakdown(records, pricing, context_budget_tokens=3_000).per_resolved_case()
    assert parts is not None
    shown = {name: f"{amount:.4f}" for name, amount in parts.items()}
    assert shown == {
        "base": "0.0597",
        "reopened": "0.0025",
        "human_review": "0.9881",
        "retries": "0.0075",
        "rework": "0.0000",
        "tool_calls": "0.0020",
        "oversized_context": "0.0023",
    }
    assert sum(parts.values()) == pytest.approx(summary.cost_per_resolved_case)
