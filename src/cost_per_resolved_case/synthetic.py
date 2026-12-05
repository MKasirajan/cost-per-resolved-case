"""Seeded generator for synthetic call-level logs.

Every number here is made up. The generator exists so the metric can be
exercised end to end without touching real data. The same config and seed
always produce the same records.
"""

from __future__ import annotations

import json
import random
from collections.abc import Iterable, Iterator
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cost_per_resolved_case.schema import CallRecord, Outcome, Step, check_consistent_outcomes


class GeneratorConfig(BaseModel):
    """Knobs for one synthetic workload."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cases: int = Field(default=1_000, ge=0)
    seed: int = 0
    model: str = Field(default="model-a", min_length=1)
    escalation_rate: float = Field(default=0.30, ge=0.0, le=1.0)
    reopen_rate: float = Field(
        default=0.05, ge=0.0, le=1.0, description="Share of the non-escalated cases reopened."
    )
    retry_rate: float = Field(
        default=0.10, ge=0.0, lt=1.0, description="Chance that any one attempt has to be redone."
    )
    input_tokens: tuple[int, int] = (800, 4_000)
    output_tokens: tuple[int, int] = (100, 600)
    tool_calls: tuple[int, int] = (1, 3)
    review_minutes: tuple[float, float] = (4.0, 12.0)

    @model_validator(mode="after")
    def _check_ranges(self) -> GeneratorConfig:
        ranges: dict[str, tuple[float, float]] = {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "tool_calls": self.tool_calls,
            "review_minutes": self.review_minutes,
        }
        for name, (low, high) in ranges.items():
            if low < 0 or high < low:
                raise ValueError(f"{name} must be a (low, high) range with 0 <= low <= high")
        return self


def generate(config: GeneratorConfig) -> list[CallRecord]:
    """Return the call records for ``config.cases`` synthetic cases."""
    rng = random.Random(config.seed)
    records: list[CallRecord] = []
    for index in range(config.cases):
        records.extend(_case_records(f"case-{index:05d}", config, rng))
    return records


def _case_records(
    case_id: str, config: GeneratorConfig, rng: random.Random
) -> Iterator[CallRecord]:
    outcome = _pick_outcome(config, rng)

    for step in (Step.TRIAGE, Step.RETRIEVE, Step.DRAFT):
        yield CallRecord(
            case_id=case_id,
            step=step,
            model=config.model,
            input_tokens=rng.randint(*config.input_tokens),
            output_tokens=rng.randint(*config.output_tokens),
            tool_calls=rng.randint(*config.tool_calls) if step is Step.RETRIEVE else 0,
            retries=_count_retries(config.retry_rate, rng),
            outcome=outcome,
        )

    if outcome is Outcome.ESCALATED:
        yield CallRecord(
            case_id=case_id,
            step=Step.HUMAN_REVIEW,
            review_minutes=round(rng.uniform(*config.review_minutes), 1),
            outcome=outcome,
        )


def _pick_outcome(config: GeneratorConfig, rng: random.Random) -> Outcome:
    if rng.random() < config.escalation_rate:
        return Outcome.ESCALATED
    if rng.random() < config.reopen_rate:
        return Outcome.REOPENED
    return Outcome.RESOLVED


def _count_retries(retry_rate: float, rng: random.Random) -> int:
    retries = 0
    while rng.random() < retry_rate:
        retries += 1
    return retries


def write_jsonl(records: Iterable[CallRecord], path: Path) -> int:
    """Write one JSON object per line and return how many records were written."""
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(record.model_dump_json() + "\n")
            count += 1
    return count


def read_jsonl(path: Path) -> list[CallRecord]:
    """Read and validate a log written by :func:`write_jsonl`."""
    records: list[CallRecord] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                records.append(CallRecord.model_validate(json.loads(line)))
            except ValueError as error:
                raise ValueError(f"{path}:{line_number}: {error}") from error
    check_consistent_outcomes(records)
    return records
