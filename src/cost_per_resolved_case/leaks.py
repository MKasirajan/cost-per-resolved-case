"""Leak breakdown: where the money behind each resolved case goes.

Total cost is split into a base and six leaks. Every dollar lands in exactly
one bucket, so the parts always add up to the total that
:func:`cost_per_resolved_case.metric.summarise` reports.

Spend is assigned by the first rule that matches, in this order:

1. **reopened** — everything spent on a case that was reopened. The case was
   paid for but does not count as resolved.
2. **human_review** — reviewer time on the cases a person picked up.
3. **retries** — the extra attempts of a call (tokens and tool calls), after
   the first.
4. **rework** — the first attempt of a step that the case had already been
   through, for example a second draft. The first call of each step in log
   order is the original; later calls of that step are rework.
5. **tool_calls** — tool spend on the first attempt of an original call.
6. **oversized_context** — input tokens above a context budget, on the first
   attempt of an original call, priced at the model's input rate. Off unless
   a budget is given.

Whatever is left is the **base**: the first, right-sized model call of each
step of a case that stayed resolved.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from cost_per_resolved_case.metric import is_resolved
from cost_per_resolved_case.pricing import Pricing
from cost_per_resolved_case.schema import CallRecord, Outcome, Step, check_consistent_outcomes

_PER_MILLION = 1_000_000


class Leak(StrEnum):
    """The six places a case leaks money, in the order spend is assigned."""

    REOPENED = "reopened"
    HUMAN_REVIEW = "human_review"
    RETRIES = "retries"
    REWORK = "rework"
    TOOL_CALLS = "tool_calls"
    OVERSIZED_CONTEXT = "oversized_context"


@dataclass(frozen=True, slots=True)
class LeakBreakdown:
    """Total cost split into a base and the six leaks."""

    currency: str
    cases: int
    resolved_cases: int
    base: float
    leaks: Mapping[Leak, float]

    @property
    def leak_total(self) -> float:
        return sum(self.leaks.values())

    @property
    def total_cost(self) -> float:
        return self.base + self.leak_total

    def share(self, leak: Leak) -> float:
        """This leak's share of total cost, from 0 to 1 (0 when nothing was spent)."""
        if self.total_cost == 0:
            return 0.0
        return self.leaks[leak] / self.total_cost

    def per_resolved_case(self) -> dict[str, float] | None:
        """Base and each leak divided by resolved cases; ``None`` if none were resolved.

        Keys are ``"base"`` followed by each leak's value, in assignment order.
        The values add up to the cost per resolved case.
        """
        if self.resolved_cases == 0:
            return None
        parts = {"base": self.base / self.resolved_cases}
        for leak in Leak:
            parts[leak.value] = self.leaks[leak] / self.resolved_cases
        return parts


def breakdown(
    records: Iterable[CallRecord],
    pricing: Pricing,
    *,
    context_budget_tokens: int | None = None,
) -> LeakBreakdown:
    """Split the cost of ``records`` into a base and the six leaks.

    ``context_budget_tokens`` is the most input a single call should need; input
    above it counts as oversized context. Leave it as ``None`` to switch that
    leak off.

    Raises ``ValueError`` for a negative budget or conflicting case outcomes,
    and ``KeyError`` if a record names a model with no price.
    """
    if context_budget_tokens is not None and context_budget_tokens < 0:
        raise ValueError("context_budget_tokens must be zero or more")

    records = list(records)
    check_consistent_outcomes(records)

    leaks = dict.fromkeys(Leak, 0.0)
    base = 0.0
    outcomes: dict[str, Outcome] = {}
    seen_steps: set[tuple[str, Step]] = set()

    for record in records:
        outcomes[record.case_id] = record.outcome

        if record.step is Step.HUMAN_REVIEW:
            review = pricing.review_cost(record.review_minutes)
            leak = Leak.REOPENED if record.outcome is Outcome.REOPENED else Leak.HUMAN_REVIEW
            leaks[leak] += review
            continue

        assert record.model is not None  # guaranteed by CallRecord's validator
        price = pricing.model_price(record.model)
        model_once = price.token_cost(record.input_tokens, record.output_tokens)
        tools_once = record.tool_calls * pricing.tool_call
        attempt = model_once + tools_once

        if record.outcome is Outcome.REOPENED:
            leaks[Leak.REOPENED] += (1 + record.retries) * attempt
            continue

        leaks[Leak.RETRIES] += record.retries * attempt

        key = (record.case_id, record.step)
        if key in seen_steps:
            leaks[Leak.REWORK] += attempt
            continue
        seen_steps.add(key)

        leaks[Leak.TOOL_CALLS] += tools_once

        oversized = 0.0
        if context_budget_tokens is not None:
            excess = max(0, record.input_tokens - context_budget_tokens)
            oversized = excess * price.input_per_million_tokens / _PER_MILLION
        leaks[Leak.OVERSIZED_CONTEXT] += oversized
        base += model_once - oversized

    return LeakBreakdown(
        currency=pricing.currency,
        cases=len(outcomes),
        resolved_cases=sum(is_resolved(outcome) for outcome in outcomes.values()),
        base=base,
        leaks=MappingProxyType(leaks),
    )
