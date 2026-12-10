# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/).

## [0.1.0] — 2026-12-10

First release.

### Added

- Call-level log schema (Pydantic) and a seeded synthetic log generator, with JSONL read and write.
- Pricing config in YAML for model tokens, tool calls and reviewer time.
- Metric engine: cost per resolved case, where resolved means closed and not reopened, whoever closed it. Handles zero resolved and all-reopened cases.
- Leak breakdown: splits spend into a base and six leaks (reopened cases, human review, retries, rework, tool calls, oversized context), with per-resolved-case figures that add up to the total.
- `cprc report` CLI printing a one-page markdown report.
- Worked example in `examples/newsletter/` reproducing the newsletter's illustrative numbers (model A $1.22 vs model B $0.46 per resolved case), with a notebook.
- CI on Python 3.11, 3.12 and 3.13: ruff lint and format, strict mypy, pytest.

[0.1.0]: https://github.com/MKasirajan/cost-per-resolved-case/releases/tag/v0.1.0
