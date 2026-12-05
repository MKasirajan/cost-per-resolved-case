"""Schema for call-level logs of an AI-assisted case workflow.

One record is one call made while handling a case: a model call, a retrieval
step that uses tools, or a person reviewing the case. Every record carries the
final outcome of its case, so a log file is self-contained and can be read one
line at a time.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Step(StrEnum):
    """Where in the workflow a call happened."""

    TRIAGE = "triage"
    RETRIEVE = "retrieve"
    DRAFT = "draft"
    HUMAN_REVIEW = "human_review"


class Outcome(StrEnum):
    """How a case ended.

    - ``resolved``: closed without a person stepping in, and not reopened.
    - ``escalated``: passed to a person, who closed it.
    - ``reopened``: closed, then reopened by the customer.

    Under the metric, a case counts as resolved when it was closed and not
    reopened, whoever closed it, so both ``resolved`` and ``escalated`` cases
    count. That rule is applied by the metric engine, not here.
    """

    RESOLVED = "resolved"
    ESCALATED = "escalated"
    REOPENED = "reopened"


class CallRecord(BaseModel):
    """One call in the handling of one case."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(min_length=1)
    step: Step
    model: str | None = Field(default=None, description="Model name; None for a human review step.")
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    retries: int = Field(default=0, ge=0, description="Extra attempts after the first.")
    review_minutes: float = Field(default=0.0, ge=0.0)
    outcome: Outcome

    @model_validator(mode="after")
    def _check_step_fields(self) -> CallRecord:
        if self.step is Step.HUMAN_REVIEW:
            if self.model is not None:
                raise ValueError("a human_review record must not name a model")
            if self.input_tokens or self.output_tokens or self.tool_calls or self.retries:
                raise ValueError("a human_review record must not carry tokens, tools or retries")
        else:
            if self.model is None:
                raise ValueError(f"a {self.step.value} record must name a model")
            if self.review_minutes:
                raise ValueError("only a human_review record can carry review minutes")
        return self


def check_consistent_outcomes(records: Iterable[CallRecord]) -> None:
    """Raise ``ValueError`` if two records of the same case disagree on its outcome."""
    seen: dict[str, Outcome] = {}
    for record in records:
        previous = seen.setdefault(record.case_id, record.outcome)
        if previous is not record.outcome:
            raise ValueError(
                f"case {record.case_id!r} has conflicting outcomes: "
                f"{previous.value} and {record.outcome.value}"
            )
