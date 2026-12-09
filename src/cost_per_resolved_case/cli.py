"""Command line: ``cprc report logs.jsonl --pricing pricing.yaml``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from cost_per_resolved_case import __version__
from cost_per_resolved_case.leaks import breakdown
from cost_per_resolved_case.metric import summarise
from cost_per_resolved_case.pricing import load_pricing
from cost_per_resolved_case.report import render_report
from cost_per_resolved_case.synthetic import read_jsonl


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cprc",
        description="Cost per resolved case for an AI-assisted workflow, from call-level logs.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    report = commands.add_parser("report", help="print a one-page markdown report")
    report.add_argument("logs", type=Path, help="call-level log, one JSON record per line")
    report.add_argument("--pricing", type=Path, required=True, help="pricing YAML file")
    report.add_argument(
        "--context-budget",
        type=int,
        metavar="TOKENS",
        help="input tokens a single call should need; more counts as oversized context",
    )
    report.add_argument("--title", default="Cost per resolved case", help="report heading")
    report.add_argument("-o", "--output", type=Path, help="write the report here, not stdout")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the exit code."""
    args = build_parser().parse_args(argv)
    try:
        pricing = load_pricing(args.pricing)
        records = read_jsonl(args.logs)
        text = render_report(
            summarise(records, pricing),
            breakdown(records, pricing, context_budget_tokens=args.context_budget),
            title=args.title,
            sources=[("Logs", args.logs.name), ("Pricing", args.pricing.name)],
            context_budget_tokens=args.context_budget,
        )
    except (OSError, ValueError, KeyError) as error:
        message = error.args[0] if isinstance(error, KeyError) and error.args else error
        print(f"cprc: error: {message}", file=sys.stderr)
        return 1

    if args.output is None:
        sys.stdout.write(text)
    else:
        args.output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
