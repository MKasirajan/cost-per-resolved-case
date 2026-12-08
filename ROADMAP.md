# Roadmap

One step per working day. Each step lands as its own pull request, reviewed and merged by me.

## v0.1.0 — 4 to 10 Dec 2026

- [x] **1. Project skeleton (Fri 4 Dec)** — `pyproject.toml` (uv, Python 3.11+), `src/` layout, ruff + mypy + pytest config, GitHub Actions CI running lint, type-check and tests, one placeholder test.
- [x] **2. Synthetic data generator (Sat 5 Dec)** — seeded generator for call-level logs: case id, step, model, input/output tokens, tool calls, retries, human-review minutes, outcome (resolved / reopened / escalated). Pydantic models for the schema. Tests for determinism and schema.
- [x] **3. Metric engine (Mon 7 Dec)** — pricing config (YAML) for tokens, tools and reviewer time; function that computes cost per resolved case from the logs. Resolved = closed and not reopened, whoever closed it. Unit tests including edge cases (zero resolved, all reopened).
- [x] **4. Leak breakdown (Tue 8 Dec)** — attribute cost to the six leaks (retries, tool calls, oversized context, human review, rework, reopened cases) and show each leak's share per resolved case. Tests that the parts add up to the total.
- [ ] **5. Report and worked example (Wed 9 Dec)** — CLI (`cprc report logs.jsonl --pricing pricing.yaml`) printing a one-page text/markdown report; `examples/` scenario reproducing the newsletter example (model A $1.22 vs model B $0.46); short notebook.
- [ ] **6. Docs and release (Thu 10 Dec)** — README usage section with real output, CHANGELOG, tag v0.1.0. Ready to make public after a final review.

## Later (January 2027)

- Sensitivity view: which leak moves the number most.
- Export to CSV for a finance sheet.
- Link the six-gates assessment in `pilot-to-production-gates`.

## Working rules

- Synthetic data only. No client, employer or production data, names or numbers.
- Every step keeps CI green; tests ship with the code they test.
- Plain-English PR descriptions: what changed, why, how to check it.
