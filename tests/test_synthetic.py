from collections import Counter, defaultdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from cost_per_resolved_case.schema import CallRecord, Outcome, Step
from cost_per_resolved_case.synthetic import GeneratorConfig, generate, read_jsonl, write_jsonl


def _outcomes_by_case(records: list[CallRecord]) -> dict[str, Outcome]:
    return {record.case_id: record.outcome for record in records}


def test_same_seed_gives_identical_records() -> None:
    config = GeneratorConfig(cases=200, seed=42)
    assert generate(config) == generate(config)


def test_different_seeds_give_different_records() -> None:
    assert generate(GeneratorConfig(cases=200, seed=1)) != generate(
        GeneratorConfig(cases=200, seed=2)
    )


def test_every_case_gets_triage_retrieve_draft_in_order() -> None:
    records = generate(GeneratorConfig(cases=50, seed=3))
    steps: dict[str, list[Step]] = defaultdict(list)
    for record in records:
        steps[record.case_id].append(record.step)
    assert len(steps) == 50
    for case_steps in steps.values():
        assert case_steps[:3] == [Step.TRIAGE, Step.RETRIEVE, Step.DRAFT]


def test_only_escalated_cases_get_a_human_review() -> None:
    records = generate(GeneratorConfig(cases=300, seed=4))
    outcomes = _outcomes_by_case(records)
    reviewed = {r.case_id for r in records if r.step is Step.HUMAN_REVIEW}
    escalated = {case for case, outcome in outcomes.items() if outcome is Outcome.ESCALATED}
    assert reviewed == escalated


def test_tool_calls_only_on_retrieve_and_within_range() -> None:
    config = GeneratorConfig(cases=100, seed=5, tool_calls=(2, 4))
    for record in generate(config):
        if record.step is Step.RETRIEVE:
            assert 2 <= record.tool_calls <= 4
        else:
            assert record.tool_calls == 0


def test_token_and_review_values_stay_in_range() -> None:
    config = GeneratorConfig(cases=200, seed=6)
    for record in generate(config):
        if record.step is Step.HUMAN_REVIEW:
            low, high = config.review_minutes
            assert low <= record.review_minutes <= high
        else:
            assert config.input_tokens[0] <= record.input_tokens <= config.input_tokens[1]
            assert config.output_tokens[0] <= record.output_tokens <= config.output_tokens[1]
            assert record.model == config.model


def test_outcome_mix_follows_the_configured_rates() -> None:
    config = GeneratorConfig(cases=5_000, seed=7, escalation_rate=0.30, reopen_rate=0.10)
    counts = Counter(_outcomes_by_case(generate(config)).values())
    assert counts[Outcome.ESCALATED] / config.cases == pytest.approx(0.30, abs=0.02)
    # reopen_rate applies to the cases that were not escalated: 0.7 * 0.1 = 0.07
    assert counts[Outcome.REOPENED] / config.cases == pytest.approx(0.07, abs=0.015)


def test_zero_rates_give_no_escalations_reopens_or_retries() -> None:
    config = GeneratorConfig(cases=100, seed=8, escalation_rate=0, reopen_rate=0, retry_rate=0)
    records = generate(config)
    assert {r.outcome for r in records} == {Outcome.RESOLVED}
    assert all(r.retries == 0 for r in records)


def test_zero_cases_gives_empty_log() -> None:
    assert generate(GeneratorConfig(cases=0)) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"escalation_rate": 1.5},
        {"retry_rate": 1.0},
        {"cases": -1},
        {"input_tokens": (500, 100)},
        {"review_minutes": (-1.0, 5.0)},
    ],
)
def test_bad_config_is_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        GeneratorConfig.model_validate(overrides)


def test_jsonl_round_trip(tmp_path: Path) -> None:
    records = generate(GeneratorConfig(cases=25, seed=9))
    path = tmp_path / "logs.jsonl"
    assert write_jsonl(records, path) == len(records)
    assert read_jsonl(path) == records


def test_read_jsonl_reports_the_bad_line(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    good = generate(GeneratorConfig(cases=1, seed=10))[0].model_dump_json()
    path.write_text(good + "\n" + '{"case_id": "x"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"logs\.jsonl:2"):
        read_jsonl(path)
