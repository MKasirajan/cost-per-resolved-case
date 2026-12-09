# Worked example: the dearer model is cheaper per resolved case

This reproduces the illustrative example from the first edition of *AI Pilot to P&L*.
Every number is made up.

|  | Model A | Model B |
|---|---:|---:|
| Model calls per case | $0.02 | $0.06 |
| Resolved without a person | 70% | 90% |
| Passed to a person (at $4 of staff time each) | 30% | 10% |
| **Cost per resolved case (1,000 cases)** | **$1.22** | **$0.46** |

Model B costs three times more per call and comes out about 60% cheaper per resolved case,
because the money was never in the tokens: it was in the cases a person had to pick up.

## Run it

From the repository root:

```bash
uv run python examples/newsletter/make_logs.py
uv run cprc report examples/newsletter/logs/model_a.jsonl --pricing examples/newsletter/pricing.yaml
uv run cprc report examples/newsletter/logs/model_b.jsonl --pricing examples/newsletter/pricing.yaml
```

- `pricing.yaml` holds the illustrative prices, chosen so one call costs exactly $0.02 or $0.06.
- `make_logs.py` writes 1,000 cases per model, one draft call each, plus a 10-minute human
  review for each case passed to a person. The logs go to `logs/`, which git ignores.
- `walkthrough.ipynb` does the same in a notebook and prints both reports side by side.
