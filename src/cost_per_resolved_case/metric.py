"""The metric engine: cost per resolved case from call-level logs.

    cost per resolved case = total cost of every case handled
                             / cases closed and not reopened

The numerator counts every case, including the ones that were reopened: that
money was spent. The denominator counts a case as resolved when it was closed
and not reopened, whoever closed it, so cases a person closed after an
escalation count too.

How each record is costed:

- A model call costs its tokens at the model's prices, plus its tool calls.
  ``retries`` are extra attempts after the first, and each attempt is assumed
  to use the same tokens and tool calls, so the record costs
  ``(1 + retries)`` times one attempt.
- A human review costs its minutes at the reviewer rate.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from cost_per_resolved_case.pricing import Pricing
from cost_per_resolved_case.schema import CallRecord, Outcome, Step, check_consistent_outcomes

_RESOLVED_OUTCOMES = frozenset({Outcome.RESOLVED, Outcome.ESCALATED})


@dataclass(frozen=True, slots=True)
class RecordCost:
    """What one record cost, split by kind of spend."""

    model: float = 0.0
    tools: float = 0.0
    review: float = 0.0

    @property
    def total(self) -> float:
        return self.model + self.tools + self.review


@dataclass(frozen=True, slots=True)
class CostSummary:
    """Totals for one set of logs."""

    currency: str
    cases: int
    resolved_cases: int
    escalated_cases: int
    reopened_cases: int
    model_cost: float
    tool_cost: float
    review_cost: float

    @property
    def total_cost(self) -> float:
        return self.model_cost + self.tool_cost + self.review_cost

    @property
    def cost_per_resolved_case(self) -> float | None:
        """Total cost over resolved cases, or ``None`` when nothing was resolved."""
        if self.resolved_cases == 0:
            return None
        return self.total_cost / self.resolved_cases


def is_resolved(outcome: Outcome) -> bool:
    """True when a case was closed and not reopened, whoever closed it."""
    return outcome in _RESOLVED_OUTCOMES


def record_cost(record: CallRecord, pricing: Pricing) -> RecordCost:
    """Cost one record under ``pricing``."""
    if record.step is Step.HUMAN_REVIEW:
        return RecordCost(review=pricing.review_cost(record.review_minutes))

    assert record.model is not None  # guaranteed by CallRecord's validator
    attempts = 1 + record.retries
    price = pricing.model_price(record.model)
    return RecordCost(
        model=attempts * price.token_cost(record.input_tokens, record.output_tokens),
        tools=attempts * record.tool_calls * pricing.tool_call,
    )


def summarise(records: Iterable[CallRecord], pricing: Pricing) -> CostSummary:
    """Cost every record and count cases by outcome.

    Raises ``ValueError`` if two records of one case disagree on its outcome,
    and ``KeyError`` if a record names a model with no price.
    """
    records = list(records)
    check_consistent_outcomes(records)

    outcomes: dict[str, Outcome] = {}
    model_cost = tool_cost = review_cost = 0.0
    for record in records:
        outcomes[record.case_id] = record.outcome
        cost = record_cost(record, pricing)
        model_cost += cost.model
        tool_cost += cost.tools
        review_cost += cost.review

    case_outcomes = list(outcomes.values())
    return CostSummary(
        currency=pricing.currency,
        cases=len(case_outcomes),
        resolved_cases=sum(is_resolved(outcome) for outcome in case_outcomes),
        escalated_cases=case_outcomes.count(Outcome.ESCALATED),
        reopened_cases=case_outcomes.count(Outcome.REOPENED),
        model_cost=model_cost,
        tool_cost=tool_cost,
        review_cost=review_cost,
    )


def cost_per_resolved_case(records: Iterable[CallRecord], pricing: Pricing) -> float | None:
    """Total cost over cases closed and not reopened; ``None`` if none were."""
    return summarise(records, pricing).cost_per_resolved_case
