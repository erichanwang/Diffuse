"""Authentication and audit-log security contracts."""

import hashlib
import json
import logging
import time
from collections.abc import Iterator
from typing import get_type_hints

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from diffuse.api.auth import _verify_token
from diffuse.api.main import app
from diffuse.config import settings


@pytest.fixture(scope="module")
def rsa_keys() -> tuple[str, str]:
    """Generate one ephemeral RSA keypair for the security tests."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return private_pem, public_pem


@pytest.fixture(autouse=True)
def configured_key(monkeypatch: pytest.MonkeyPatch, rsa_keys: tuple[str, str]) -> None:
    """Point production verification at the ephemeral public key."""
    monkeypatch.setattr(settings, "JWT_PUBLIC_KEY_PEM", rsa_keys[1])
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "RS256")


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def _token(private_key: str, claims: dict[str, object]) -> str:
    return jwt.encode(claims, private_key, algorithm="RS256")


def _rejected_rest_tokens(private_key: str) -> list[tuple[str, str | None]]:
    return [
        ("missing", None),
        ("malformed", "not-a-jwt"),
        (
            "expired",
            _token(private_key, {"sub": "test-user", "exp": int(time.time()) - 60}),
        ),
        (
            "wrong-algorithm",
            jwt.encode(
                {"sub": "test-user", "exp": int(time.time()) + 3600},
                "ephemeral-hmac-test-key-at-least-32-bytes",
                algorithm="HS256",
            ),
        ),
        (
            "missing-sub",
            _token(private_key, {"exp": int(time.time()) + 3600}),
        ),
    ]


@pytest.mark.parametrize(
    "case",
    ["missing", "malformed", "expired", "wrong-algorithm", "missing-sub"],
)
def test_rest_rejects_invalid_authentication(
    client: TestClient, rsa_keys: tuple[str, str], case: str
) -> None:
    token = dict(_rejected_rest_tokens(rsa_keys[0]))[case]
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}

    response = client.post("/price", json={}, headers=headers)

    assert response.status_code == 401
    if token is not None:
        assert token not in response.text


def test_websocket_rejects_authentication_before_acceptance(
    client: TestClient,
) -> None:
    token = "not-a-jwt"

    with pytest.raises(WebSocketDisconnect) as rejected:
        with client.websocket_connect(f"/ws/price?token={token}"):
            pytest.fail("WebSocket connection was accepted")

    assert rejected.value.code == 4001
    assert token not in rejected.value.reason


def test_audit_log_excludes_bearer_token_and_request_body(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    token = "audit-secret-bearer-token"
    body = '{"private_note":"audit-secret-request-body"}'

    with caplog.at_level(logging.INFO, logger="diffuse.audit"):
        response = client.post(
            "/price",
            content=body,
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401
    messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "diffuse.audit"
    ]
    assert len(messages) == 1
    assert token not in messages[0]
    assert body not in messages[0]
    audit_record = json.loads(messages[0])
    assert audit_record["request_body_sha256"] == hashlib.sha256(body.encode()).hexdigest()


def test_verify_token_return_type_is_claim_mapping() -> None:
    assert get_type_hints(_verify_token)["return"] == dict[str, object]
