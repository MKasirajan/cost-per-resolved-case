from pathlib import Path

import pytest

from cost_per_resolved_case.cli import main
from cost_per_resolved_case.synthetic import write_jsonl
from cost_per_resolved_case.worked_example import MODEL_A, MODEL_B, Scenario, scenario_records

PRICING = Path(__file__).parents[1] / "examples" / "newsletter" / "pricing.yaml"


@pytest.mark.parametrize(("scenario", "headline"), [(MODEL_A, "$1.22"), (MODEL_B, "$0.46")])
def test_report_prints_the_worked_example(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], scenario: Scenario, headline: str
) -> None:
    logs = tmp_path / "logs.jsonl"
    write_jsonl(scenario_records(scenario), logs)
    assert main(["report", str(logs), "--pricing", str(PRICING)]) == 0
    out = capsys.readouterr().out
    assert f"**Cost per resolved case: {headline}**" in out
    assert "Logs: `logs.jsonl` · Pricing: `pricing.yaml`" in out


def test_report_to_file_with_options(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    logs = tmp_path / "logs.jsonl"
    write_jsonl(scenario_records(MODEL_A, cases=10), logs)
    target = tmp_path / "report.md"
    code = main(
        [
            "report",
            str(logs),
            "--pricing",
            str(PRICING),
            "--context-budget",
            "1500",
            "--title",
            "Model A",
            "-o",
            str(target),
        ]
    )
    assert code == 0
    assert capsys.readouterr().out == ""
    text = target.read_text(encoding="utf-8")
    assert text.startswith("# Model A\n")
    assert "input above 1,500 tokens per call" in text


def test_missing_file_is_a_clean_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["report", str(tmp_path / "nope.jsonl"), "--pricing", str(PRICING)])
    assert code == 1
    assert capsys.readouterr().err.startswith("cprc: error:")


def test_unpriced_model_is_a_clean_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logs = tmp_path / "logs.jsonl"
    records = scenario_records(MODEL_A, cases=1)
    write_jsonl([r.model_copy(update={"model": "model-z"}) for r in records], logs)
    assert main(["report", str(logs), "--pricing", str(PRICING)]) == 1
    assert "no price for model 'model-z'" in capsys.readouterr().err


def test_report_needs_pricing(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["report", "logs.jsonl"])
    assert exit_info.value.code == 2
    assert "--pricing" in capsys.readouterr().err
