"""A one-page markdown report a budget owner can read without opening the code."""

from __future__ import annotations

from collections.abc import Sequence

from cost_per_resolved_case.leaks import Leak, LeakBreakdown
from cost_per_resolved_case.metric import CostSummary

LEAK_LABELS: dict[Leak, str] = {
    Leak.REOPENED: "Reopened cases",
    Leak.HUMAN_REVIEW: "Human review",
    Leak.RETRIES: "Retries",
    Leak.REWORK: "Rework",
    Leak.TOOL_CALLS: "Tool calls",
    Leak.OVERSIZED_CONTEXT: "Oversized context",
}

_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£"}


def money(amount: float, currency: str, places: int = 2) -> str:
    """Format ``amount`` as money, with a symbol for common currencies."""
    figure = f"{amount:,.{places}f}"
    symbol = _SYMBOLS.get(currency.upper())
    return f"{symbol}{figure}" if symbol else f"{figure} {currency}"


def render_report(
    summary: CostSummary,
    leaks: LeakBreakdown,
    *,
    title: str = "Cost per resolved case",
    sources: Sequence[tuple[str, str]] = (),
    context_budget_tokens: int | None = None,
) -> str:
    """Render the summary and leak breakdown as one page of markdown.

    ``sources`` are ``(label, value)`` pairs shown under the title, for example
    the log and pricing files the numbers came from.
    """
    currency = summary.currency
    lines = [f"# {title}", ""]
    if sources:
        lines += [" · ".join(f"{label}: `{value}`" for label, value in sources), ""]

    headline = summary.cost_per_resolved_case
    if headline is None:
        lines.append("**Cost per resolved case: not defined — no case was resolved.**")
    else:
        lines.append(f"**Cost per resolved case: {money(headline, currency)}**")
    lines += [
        "",
        "A case counts as resolved when it was closed and not reopened, whoever closed it.",
        "",
        "## Cases",
        "",
        "| | |",
        "|---|---:|",
        f"| Cases handled | {summary.cases:,} |",
        f"| Resolved (closed, not reopened) | {summary.resolved_cases:,} |",
        f"| … of which closed by a person | {summary.escalated_cases:,} |",
        f"| Reopened | {summary.reopened_cases:,} |",
        "",
        "## Spend",
        "",
        "| | Total |",
        "|---|---:|",
        f"| Model calls | {money(summary.model_cost, currency)} |",
        f"| Tool calls | {money(summary.tool_cost, currency)} |",
        f"| Human review | {money(summary.review_cost, currency)} |",
        f"| **Total** | **{money(summary.total_cost, currency)}** |",
        "",
        "## Where the money leaks",
        "",
        "| | Total | Per resolved case | Share |",
        "|---|---:|---:|---:|",
    ]

    per_case = leaks.per_resolved_case()
    total = leaks.total_cost

    def row(label: str, key: str, amount: float) -> str:
        each = "—" if per_case is None else money(per_case[key], currency, 4)
        share = f"{amount / total:.1%}" if total else "—"
        return f"| {label} | {money(amount, currency)} | {each} | {share} |"

    lines.append(row("Base (first, right-sized model calls)", "base", leaks.base))
    lines += [row(LEAK_LABELS[leak], leak.value, leaks.leaks[leak]) for leak in Leak]
    each_total = "—" if headline is None else money(headline, currency, 4)
    share_total = "100.0%" if total else "—"
    lines += [
        f"| **Total** | **{money(total, currency)}** | **{each_total}** | **{share_total}** |",
        "",
    ]

    if context_budget_tokens is None:
        lines.append("Oversized context is not measured: no context budget was given.")
    else:
        lines.append(f"Oversized context is input above {context_budget_tokens:,} tokens per call.")
    lines.append("")
    return "\n".join(lines)
