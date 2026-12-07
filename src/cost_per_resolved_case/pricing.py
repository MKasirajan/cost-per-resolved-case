"""Pricing config: what a token, a tool call and a minute of reviewer time cost.

The config is a small YAML file::

    currency: USD
    models:
      model-a:
        input_per_million_tokens: 1.25
        output_per_million_tokens: 5.00
    tool_call: 0.001          # per tool call
    reviewer_per_hour: 24.00  # loaded staff cost of the person who picks up a case

Every price is a non-negative number. All prices in this repository are
illustrative, not quotes from any provider.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

_PER_MILLION = 1_000_000


class ModelPrice(BaseModel):
    """Token prices for one model."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    input_per_million_tokens: float = Field(ge=0.0)
    output_per_million_tokens: float = Field(ge=0.0)

    def token_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Cost of one attempt with the given token counts."""
        return (
            input_tokens * self.input_per_million_tokens
            + output_tokens * self.output_per_million_tokens
        ) / _PER_MILLION


class Pricing(BaseModel):
    """All the prices the metric needs."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    currency: str = Field(default="USD", min_length=1)
    models: dict[str, ModelPrice] = Field(default_factory=dict)
    tool_call: float = Field(default=0.0, ge=0.0, description="Price of one tool call.")
    reviewer_per_hour: float = Field(default=0.0, ge=0.0)

    def model_price(self, model: str) -> ModelPrice:
        """Return the prices for ``model``, or raise ``KeyError`` naming what is known."""
        try:
            return self.models[model]
        except KeyError:
            known = ", ".join(sorted(self.models)) or "none"
            raise KeyError(f"no price for model {model!r} (priced models: {known})") from None

    def review_cost(self, minutes: float) -> float:
        """Cost of ``minutes`` of reviewer time."""
        return minutes * self.reviewer_per_hour / 60


def load_pricing(path: Path) -> Pricing:
    """Read and validate a pricing YAML file."""
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping at the top level")
    return Pricing.model_validate(data)
