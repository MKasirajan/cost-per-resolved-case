"""The illustrative worked example from the newsletter, as call-level logs.

Two made-up models handle the same 1,000 cases:

- **model A** costs $0.02 a case in model calls and resolves 70% of cases
  without a person; the other 30% are passed to a person.
- **model B** costs $0.06 a case in model calls and resolves 90% without a
  person; the other 10% are passed to a person.

A case passed to a person costs $4 of staff time. Every case ends up closed
and not reopened, so all 1,000 count as resolved, whoever closed them:

- model A: (1,000 x $0.02 + 300 x $4) / 1,000 = $1.22 per resolved case
- model B: (1,000 x $0.06 + 100 x $4) / 1,000 = $0.46 per resolved case

The token counts below are chosen so the prices in
``examples/newsletter/pricing.yaml`` give exactly those per-case costs. All
numbers are illustrative, not quotes from any provider.
"""

from __future__ import annotations

from dataclasses import dataclass

from cost_per_resolved_case.schema import CallRecord, Outcome, Step

INPUT_TOKENS = 2_000
OUTPUT_TOKENS = 400
REVIEW_MINUTES = 10.0


@dataclass(frozen=True, slots=True)
class Scenario:
    """One side of the comparison."""

    model: str
    escalation_rate: float


MODEL_A = Scenario(model="model-a", escalation_rate=0.30)
MODEL_B = Scenario(model="model-b", escalation_rate=0.10)


def scenario_records(scenario: Scenario, cases: int = 1_000) -> list[CallRecord]:
    """Return one draft call per case, plus a human review for the escalated share.

    The escalated cases are the first ``round(cases * escalation_rate)`` cases,
    so the split is exact rather than random.
    """
    if cases < 0:
        raise ValueError("cases must be zero or more")
    escalated = round(cases * scenario.escalation_rate)
    records: list[CallRecord] = []
    for index in range(cases):
        case_id = f"case-{index:05d}"
        outcome = Outcome.ESCALATED if index < escalated else Outcome.RESOLVED
        records.append(
            CallRecord(
                case_id=case_id,
                step=Step.DRAFT,
                model=scenario.model,
                input_tokens=INPUT_TOKENS,
                output_tokens=OUTPUT_TOKENS,
                outcome=outcome,
            )
        )
        if outcome is Outcome.ESCALATED:
            records.append(
                CallRecord(
                    case_id=case_id,
                    step=Step.HUMAN_REVIEW,
                    review_minutes=REVIEW_MINUTES,
                    outcome=outcome,
                )
            )
    return records
