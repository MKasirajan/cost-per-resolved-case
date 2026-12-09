"""Write the worked example's call-level logs to ``examples/newsletter/logs/``.

Run from the repository root::

    uv run python examples/newsletter/make_logs.py
"""

from __future__ import annotations

from pathlib import Path

from cost_per_resolved_case.synthetic import write_jsonl
from cost_per_resolved_case.worked_example import MODEL_A, MODEL_B, scenario_records


def main() -> None:
    out = Path(__file__).parent / "logs"
    out.mkdir(exist_ok=True)
    for name, scenario in (("model_a", MODEL_A), ("model_b", MODEL_B)):
        path = out / f"{name}.jsonl"
        count = write_jsonl(scenario_records(scenario), path)
        print(f"wrote {count:,} records to {path}")


if __name__ == "__main__":
    main()
