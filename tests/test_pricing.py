from pathlib import Path

import pytest
from pydantic import ValidationError

from cost_per_resolved_case.pricing import ModelPrice, Pricing, load_pricing

PRICING_YAML = """\
currency: USD
models:
  model-a:
    input_per_million_tokens: 1.25
    output_per_million_tokens: 5.00
tool_call: 0.001
reviewer_per_hour: 24.00
"""


def test_load_pricing_reads_every_field(tmp_path: Path) -> None:
    path = tmp_path / "pricing.yaml"
    path.write_text(PRICING_YAML, encoding="utf-8")

    pricing = load_pricing(path)

    assert pricing.currency == "USD"
    assert pricing.models["model-a"] == ModelPrice(
        input_per_million_tokens=1.25, output_per_million_tokens=5.0
    )
    assert pricing.tool_call == 0.001
    assert pricing.reviewer_per_hour == 24.0


def test_load_pricing_rejects_a_non_mapping(tmp_path: Path) -> None:
    path = tmp_path / "pricing.yaml"
    path.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_pricing(path)


def test_load_pricing_rejects_an_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "pricing.yaml"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_pricing(path)


def test_negative_prices_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Pricing(tool_call=-0.01)
    with pytest.raises(ValidationError):
        ModelPrice(input_per_million_tokens=-1.0, output_per_million_tokens=1.0)


def test_unknown_keys_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Pricing.model_validate({"reviewer_per_minute": 0.4})


def test_token_cost_is_per_million() -> None:
    price = ModelPrice(input_per_million_tokens=2.0, output_per_million_tokens=8.0)
    assert price.token_cost(1_000_000, 0) == pytest.approx(2.0)
    assert price.token_cost(500, 250) == pytest.approx(0.001 + 0.002)


def test_review_cost_is_per_hour() -> None:
    assert Pricing(reviewer_per_hour=24.0).review_cost(10.0) == pytest.approx(4.0)


def test_unknown_model_names_the_priced_models() -> None:
    pricing = Pricing(
        models={"model-a": ModelPrice(input_per_million_tokens=1, output_per_million_tokens=1)}
    )
    with pytest.raises(KeyError, match=r"model-z.*model-a"):
        pricing.model_price("model-z")
