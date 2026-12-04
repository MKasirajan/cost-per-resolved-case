# cost-per-resolved-case

**Status: work in progress — first release (v0.1.0) planned for 10 Dec 2026.**

Token price is the number on the vendor's invoice. It is not the number that decides whether an AI-handled workflow pays for itself.

This repo turns one metric into code:

```
cost per resolved case = (model calls + retrieval and tools + retries + human review + rework)
                         ÷ cases resolved and not reopened (whoever closed them)
```

It companions the first edition of my LinkedIn newsletter, *AI Pilot to P&L*, which walks through the metric and an illustrative worked example where the model that costs three times more per token comes out about 60% cheaper per resolved case.

## What it will do (v0.1.0)

- Generate **synthetic** call-level logs for an AI-assisted case workflow (no real or client data, ever).
- Compute cost per resolved case, end to end, from those logs.
- Break the cost down into the six places a case leaks money: retries, tool calls, oversized context, human review, rework and reopened cases.
- Print a one-page report that a budget owner can read without opening the code.
- Reproduce the newsletter's illustrative worked example (model A: $1.22 vs model B: $0.46 per resolved case).

## Why it exists

Most AI pilots are judged on accuracy and latency. The budget review asks a different question: *what does one closed case cost, and is that number going down?* This is a small, readable reference for answering it.

## Plan

The day-by-day build plan is in [ROADMAP.md](ROADMAP.md).

## Development

Needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or later.

```bash
uv sync                  # create the environment
uv run ruff check .      # lint
uv run ruff format .     # format
uv run mypy              # type-check (strict)
uv run pytest            # tests
```

CI runs the same checks on Python 3.11, 3.12 and 3.13 for every pull request.

## License

MIT — see [LICENSE](LICENSE).
