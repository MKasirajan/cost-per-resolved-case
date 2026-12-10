import cost_per_resolved_case


def test_package_exposes_version() -> None:
    assert cost_per_resolved_case.__version__.startswith("0.")


def test_version_is_first_release() -> None:
    assert cost_per_resolved_case.__version__ == "0.1.0"
