from cost_per_resolved_case.leaks import breakdown
from cost_per_resolved_case.metric import summarise
from cost_per_resolved_case.pricing import ModelPrice, Pricing
from cost_per_resolved_case.report import money, render_report
from cost_per_resolved_case.schema import CallRecord, Outcome, Step

PRICING = Pricing(
    models={"model-a": ModelPrice(input_per_million_tokens=2.0, output_per_million_tokens=0.0)},
    tool_call=0.01,
    reviewer_per_hour=24.0,
)


def _call(case_id: str, outcome: Outcome = Outcome.RESOLVED, **fields: int) -> CallRecord:
    return CallRecord(
        case_id=case_id,
        step=Step.DRAFT,
        model="model-a",
        input_tokens=fields.pop("input_tokens", 10_000),
        outcome=outcome,
        **fields,
    )


def _render(records: list[CallRecord], **kwargs: object) -> str:
    budget = kwargs.get("context_budget_tokens")
    assert budget is None or isinstance(budget, int)
    return render_report(
        summarise(records, PRICING),
        breakdown(records, PRICING, context_budget_tokens=budget),
        context_budget_tokens=budget,
    )


def test_money_formats_known_and_unknown_currencies() -> None:
    assert money(1_220, "USD") == "$1,220.00"
    assert money(0.02, "usd", 4) == "$0.0200"
    assert money(3.5, "EUR") == "€3.50"
    assert money(3.5, "SGD") == "3.50 SGD"


def test_headline_and_tables() -> None:
    records = [
        _call("case-1"),
        _call("case-2", Outcome.ESCALATED),
        CallRecord(
            case_id="case-2", step=Step.HUMAN_REVIEW, review_minutes=10.0, outcome=Outcome.ESCALATED
        ),
    ]
    text = _render(records)
    assert text.startswith("# Cost per resolved case\n")
    assert "**Cost per resolved case: $2.02**" in text
    assert "| Cases handled | 2 |" in text
    assert "| … of which closed by a person | 1 |" in text
    assert "| Human review | $4.00 | $2.0000 | 99.0% |" in text
    assert "| **Total** | **$4.04** | **$2.0200** | **100.0%** |" in text
    assert "no context budget was given" in text


def test_nothing_resolved_shows_dashes_not_numbers() -> None:
    text = _render([_call("case-1", Outcome.REOPENED)])
    assert "not defined — no case was resolved" in text
    assert "| Reopened cases | $0.02 | — | 100.0% |" in text


def test_empty_logs_render() -> None:
    text = _render([])
    assert "not defined" in text
    assert "| **Total** | **$0.00** | **—** | **—** |" in text


def test_context_budget_is_reported() -> None:
    text = _render([_call("case-1", input_tokens=15_000)], context_budget_tokens=10_000)
    assert "| Oversized context | $0.01 | $0.0100 | 33.3% |" in text
    assert "input above 10,000 tokens per call" in text


def test_sources_and_title() -> None:
    records = [_call("case-1")]
    text = render_report(
        summarise(records, PRICING),
        breakdown(records, PRICING),
        title="Pilot week 1",
        sources=[("Logs", "a.jsonl"), ("Pricing", "p.yaml")],
    )
    assert text.startswith("# Pilot week 1\n\nLogs: `a.jsonl` · Pricing: `p.yaml`\n")
