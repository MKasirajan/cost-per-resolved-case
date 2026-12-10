# cost-per-resolved-case

**Status: v0.1.0 — first release. See [CHANGELOG.md](CHANGELOG.md).**

Token price is the number on the vendor's invoice. It is not the number that decides whether an AI-handled workflow pays for itself.

This repo turns one metric into code:

```
cost per resolved case = (model calls + retrieval and tools + retries + human review + rework)
                         ÷ cases resolved and not reopened (whoever closed them)
```

It companions the first edition of my LinkedIn newsletter, *AI Pilot to P&L*, which walks through the metric and an illustrative worked example where the model that costs three times more per token comes out about 60% cheaper per resolved case.

## What it does

- Generates **synthetic** call-level logs for an AI-assisted case workflow (no real or client data, ever).
- Computes cost per resolved case, end to end, from those logs.
- Breaks the cost down into a base and the six places a case leaks money: retries, tool calls, oversized context, human review, rework and reopened cases.
- Prints a one-page markdown report that a budget owner can read without opening the code.
- Reproduces the newsletter's illustrative worked example (model A: $1.22 vs model B: $0.46 per resolved case).

## Usage

Install it from a clone with `uv sync`, then run the CLI with `uv run cprc`.

### Reproduce the worked example

```bash
uv run python examples/newsletter/make_logs.py
uv run cprc report examples/newsletter/logs/model_b.jsonl \
    --pricing examples/newsletter/pricing.yaml --title "Model B"
```

Output (model B):

```markdown
# Model B

Logs: `model_b.jsonl` · Pricing: `pricing.yaml`

**Cost per resolved case: $0.46**

A case counts as resolved when it was closed and not reopened, whoever closed it.

## Cases

| | |
|---|---:|
| Cases handled | 1,000 |
| Resolved (closed, not reopened) | 1,000 |
| … of which closed by a person | 100 |
| Reopened | 0 |

## Spend

| | Total |
|---|---:|
| Model calls | $60.00 |
| Tool calls | $0.00 |
| Human review | $400.00 |
| **Total** | **$460.00** |

## Where the money leaks

| | Total | Per resolved case | Share |
|---|---:|---:|---:|
| Base (first, right-sized model calls) | $60.00 | $0.0600 | 13.0% |
| Reopened cases | $0.00 | $0.0000 | 0.0% |
| Human review | $400.00 | $0.4000 | 87.0% |
| Retries | $0.00 | $0.0000 | 0.0% |
| Rework | $0.00 | $0.0000 | 0.0% |
| Tool calls | $0.00 | $0.0000 | 0.0% |
| Oversized context | $0.00 | $0.0000 | 0.0% |
| **Total** | **$460.00** | **$0.4600** | **100.0%** |

Oversized context is not measured: no context budget was given.
```

The same command on `model_a.jsonl` prints **$1.22**: $20 of model calls plus $1,200 of staff time for the 300 cases a person picked up, over 1,000 resolved cases. Model B costs three times more per call and still comes out about 60% cheaper per resolved case. See [examples/newsletter](examples/newsletter) for the full scenario.

### Report options

```text
usage: cprc report [-h] --pricing PRICING [--context-budget TOKENS]
                   [--title TITLE] [-o OUTPUT]
                   logs

positional arguments:
  logs                  call-level log, one JSON record per line

options:
  -h, --help            show this help message and exit
  --pricing PRICING     pricing YAML file
  --context-budget TOKENS
                        input tokens a single call should need; more counts as
                        oversized context
  --title TITLE         report heading
  -o OUTPUT, --output OUTPUT
                        write the report here, not stdout
```

### Use it as a library

```python
from cost_per_resolved_case.leaks import breakdown
from cost_per_resolved_case.metric import summarise
from cost_per_resolved_case.pricing import ModelPrice, Pricing
from cost_per_resolved_case.synthetic import GeneratorConfig, generate

pricing = Pricing(
    models={"model-a": ModelPrice(input_per_million_tokens=5.0, output_per_million_tokens=25.0)},
    tool_call=0.001,
    reviewer_per_hour=24.0,
)
records = generate(GeneratorConfig(cases=1_000, seed=7))

summary = summarise(records, pricing)
print(f"{summary.resolved_cases:,} of {summary.cases:,} cases resolved")
print(f"cost per resolved case: ${summary.cost_per_resolved_case:.2f}")

parts = breakdown(records, pricing, context_budget_tokens=3_000).per_resolved_case() or {}
for name, amount in parts.items():
    print(f"{name:<18} ${amount:.4f}")
```

Output:

```text
966 of 1,000 cases resolved
cost per resolved case: $1.06
base               $0.0597
reopened           $0.0025
human_review       $0.9881
retries            $0.0075
rework             $0.0000
tool_calls         $0.0020
oversized_context  $0.0023
```

The parts add up to the cost per resolved case. Even with retries, tool calls and reopened cases in the mix, human review is over 90% of it: the lever is how many cases reach a person, not the token price.

### Log format

One JSON object per line, one line per call. Each record carries the case id, step, model, input and output tokens, tool calls, retries, human-review minutes and the case outcome (`resolved`, `reopened` or `escalated`). The schema is the `CallRecord` model in [`schema.py`](src/cost_per_resolved_case/schema.py); `cost_per_resolved_case.synthetic.write_jsonl` writes it.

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
