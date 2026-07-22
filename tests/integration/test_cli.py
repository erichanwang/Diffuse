"""Integration tests for CLI and frontend option contracts."""

from pathlib import Path

import pytest
from click.testing import CliRunner

from diffuse.cli.main import cli

SUPPORTED_OPTION_TYPES = ("european_call", "european_put")
UNSUPPORTED_OPTION_TYPES = ("american_put", "barrier_call", "barrier_put")
FRONTEND_SRC = Path(__file__).parents[2] / "frontend" / "src"


def _price_args(option_type: str) -> list[str]:
    return [
        "price", "--S0", "100", "--K", "100", "--sigma", "0.2", "--T", "1",
        "--N-x", "50", "--N-t", "50", "--type", option_type, "--json",
    ]


def test_price_help_exposes_only_validated_option_types() -> None:
    result = CliRunner().invoke(cli, ["price", "--help"])

    assert result.exit_code == 0
    for option_type in SUPPORTED_OPTION_TYPES:
        assert option_type in result.output
    for option_type in UNSUPPORTED_OPTION_TYPES:
        assert option_type not in result.output


@pytest.mark.parametrize("option_type", SUPPORTED_OPTION_TYPES)
def test_cli_prices_validated_option_types(option_type: str) -> None:
    result = CliRunner().invoke(cli, _price_args(option_type))

    assert result.exit_code == 0
    assert f'"option_type": "{option_type}"' in result.output


@pytest.mark.parametrize("option_type", UNSUPPORTED_OPTION_TYPES)
def test_cli_rejects_unsupported_option_types(option_type: str) -> None:
    result = CliRunner().invoke(cli, _price_args(option_type))

    assert result.exit_code == 2
    assert "Invalid value for '--type'" in result.output


def test_cli_rejects_unvalidated_put_greeks() -> None:
    result = CliRunner().invoke(cli, [*_price_args("european_put"), "--greeks"])

    assert result.exit_code != 0
    assert "European put Greeks are not yet validated" in result.output


def test_frontend_exposes_only_validated_option_types() -> None:
    types = (FRONTEND_SRC / "types.ts").read_text()
    form = (FRONTEND_SRC / "components" / "ParamsForm.tsx").read_text()
    explanation = (FRONTEND_SRC / "components" / "HowItWorks.tsx").read_text()
    public_contract = types + form + explanation

    for option_type in SUPPORTED_OPTION_TYPES:
        assert option_type in types
        assert option_type in form
    for option_type in UNSUPPORTED_OPTION_TYPES:
        assert option_type not in public_contract
    assert "greeks: Greeks | null" in types
