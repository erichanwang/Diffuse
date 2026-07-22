"""Tests for supported environment configuration."""

from diffuse.config import Settings


def test_supported_settings_load_from_minimal_environment(monkeypatch) -> None:
    monkeypatch.setenv("JWT_PUBLIC_KEY_PEM", "public-key")
    monkeypatch.setenv("JWT_PRIVATE_KEY_PEM", "private-key")
    monkeypatch.setenv("JWT_ALGORITHM", "RS256")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")

    configured = Settings(_env_file=None)

    assert configured.JWT_PUBLIC_KEY_PEM == "public-key"
    assert configured.JWT_PRIVATE_KEY_PEM == "private-key"
    assert configured.JWT_ALGORITHM == "RS256"
    assert configured.ACCESS_TOKEN_EXPIRE_MINUTES == 30
    assert set(Settings.model_fields) == {
        "JWT_PUBLIC_KEY_PEM",
        "JWT_PRIVATE_KEY_PEM",
        "JWT_ALGORITHM",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "ALLOWED_ORIGINS",
        "LOG_LEVEL",
        "MANIFOLD_API_BASE",
        "POLYMARKET_CLOB_BASE",
        "POLYMARKET_GAMMA_BASE",
    }
