"""Integration tests for the /price API endpoint."""


import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from jose import jwt

from diffuse.api.auth import JWTBearer
from diffuse.api.main import app
from diffuse.config import settings

client = TestClient(app)


def _make_token() -> str:
    """Create a valid JWT for testing using a simple RS256 key pair."""
    # For testing, use the private key from settings, or a test key
    private_key = settings.JWT_PRIVATE_KEY_PEM
    if not private_key:
        # Generate a test-only RSA key pair inline (insecure, for tests only)
        from cryptography.hazmat.backends import default_backend
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa

        key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend(),
        )
        private_pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()
        public_pem = key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode()

        settings.JWT_PRIVATE_KEY_PEM = private_pem
        settings.JWT_PUBLIC_KEY_PEM = public_pem
        private_key = private_pem

    return jwt.encode(
        {"sub": "test-user", "exp": 9999999999},
        private_key,
        algorithm="RS256",
    )


class TestAuthRequired:
    """Tests that authentication is enforced."""

    def test_unauthenticated_request_returns_401(self):
        response = client.post(
            "/price",
            json={
                "option_type": "european_call",
                "S0": 100,
                "K": 100,
                "r": 0.05,
                "sigma": 0.2,
                "T": 1.0,
            },
        )
        assert response.status_code == 401, (
            f"Expected 401, got {response.status_code}: {response.json()}"
        )

    def test_greeks_endpoint_requires_auth(self):
        response = client.post(
            "/greeks",
            json={
                "option_type": "european_call",
                "S0": 100,
                "K": 100,
                "r": 0.05,
                "sigma": 0.2,
                "T": 1.0,
            },
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_jwt_bearer_returns_decoded_claims(self):
        token = _make_token()
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/",
                "headers": [(b"authorization", f"Bearer {token}".encode())],
            }
        )

        claims = await JWTBearer()(request)

        assert claims["sub"] == "test-user"


class TestInputValidation:
    """Tests that invalid inputs return 422."""

    def _auth_headers(self):
        return {"Authorization": f"Bearer {_make_token()}"}

    def test_nan_sigma_returns_422(self):
        # JSON cannot represent NaN, so we send a string that fails validation
        response = client.post(
            "/price",
            content='{"option_type":"european_call","S0":100,"K":100,"r":0.05,"sigma":"NaN","T":1.0}',
            headers=self._auth_headers(),
        )
        assert response.status_code == 422, f"Expected 422, got {response.status_code}"

    def test_negative_spot_returns_422(self):
        response = client.post(
            "/price",
            json={
                "option_type": "european_call",
                "S0": -100,
                "K": 100,
                "r": 0.05,
                "sigma": 0.2,
                "T": 1.0,
            },
            headers=self._auth_headers(),
        )
        assert response.status_code == 422, f"Expected 422, got {response.status_code}"

    def test_inf_sigma_returns_422(self):
        # JSON cannot represent Inf, so we send it as a string that fails validation
        response = client.post(
            "/price",
            content='{"option_type":"european_call","S0":100,"K":100,"r":0.05,"sigma":"Infinity","T":1.0}',
            headers=self._auth_headers(),
        )
        assert response.status_code == 422, f"Expected 422, got {response.status_code}"


class TestValidRequest:
    """Tests that a valid authenticated request returns 200."""

    def _auth_headers(self):
        return {"Authorization": f"Bearer {_make_token()}"}

    def test_authenticated_valid_request_returns_200(self):
        response = client.post(
            "/price",
            json={
                "option_type": "european_call",
                "S0": 100,
                "K": 100,
                "r": 0.05,
                "sigma": 0.2,
                "T": 1.0,
                "N_x": 200,
                "N_t": 200,
            },
            headers=self._auth_headers(),
        )
        assert response.status_code == 200, (
            f"Expected 200, got {response.status_code}: {response.json()}"
        )
        data = response.json()
        assert "price" in data
        assert "greeks" in data
        assert data["price"] > 0

    def test_health_endpoint_no_auth(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "version": "1.0.0"}
