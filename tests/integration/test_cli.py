"""Integration tests for CLI and frontend option contracts."""

import re
from pathlib import Path

import pytest
from click.testing import CliRunner

from diffuse.cli.main import cli

SUPPORTED_OPTION_TYPES = ("european_call", "european_put")
UNSUPPORTED_OPTION_TYPES = ("american_put", "barrier_call", "barrier_put")
FRONTEND_SRC = Path(__file__).parents[2] / "frontend" / "src"
REPO_ROOT = Path(__file__).parents[2]
MARKET_CLAIM_PATTERN = re.compile(
    r"arbitrage|mispric|opportunit|trad(?:e|ing) (?:recommendation|signal)|fair value",
    re.IGNORECASE,
)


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


def test_cli_exposes_no_market_opportunity_commands() -> None:
    runner = CliRunner()

    for args in (["--help"], ["markets", "--help"], ["markets", "poly", "--help"]):
        result = runner.invoke(cli, args)
        assert result.exit_code == 0
        help_text = result.output.lower()
        for term in (
            "arb",
            "mispriced",
            "opportunity",
            "trade recommendation",
            "trade signal",
            "trading signal",
        ):
            assert term not in help_text


def test_public_copy_makes_no_unsupported_market_claims() -> None:
    paths = [REPO_ROOT / "README.md", *sorted((REPO_ROOT / "src").rglob("*.py"))]
    paths.extend(sorted(FRONTEND_SRC.rglob("*.ts")))
    paths.extend(sorted(FRONTEND_SRC.rglob("*.tsx")))

    violations = {
        str(path.relative_to(REPO_ROOT)): MARKET_CLAIM_PATTERN.findall(path.read_text())
        for path in paths
        if MARKET_CLAIM_PATTERN.search(path.read_text())
    }

    assert violations == {}
