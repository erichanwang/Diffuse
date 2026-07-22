"""Integration tests for public option-pricing contracts."""


import jwt
import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from diffuse.api.auth import JWTBearer
from diffuse.api.main import app
from diffuse.config import settings

client = TestClient(app)
SUPPORTED_OPTION_TYPES = ("european_call", "european_put")
UNSUPPORTED_OPTION_TYPES = ("american_put", "barrier_call", "barrier_put")


def _pricing_payload(option_type: str) -> dict[str, object]:
    return {
        "option_type": option_type,
        "S0": 100,
        "K": 100,
        "r": 0.05,
        "sigma": 0.2,
        "T": 1.0,
        "N_x": 50,
        "N_t": 50,
    }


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

    @pytest.mark.parametrize("option_type", UNSUPPORTED_OPTION_TYPES)
    @pytest.mark.parametrize("path", ["/price", "/greeks", "/surface"])
    def test_unsupported_option_type_returns_422(self, path, option_type):
        payload = _pricing_payload(option_type)
        if path == "/surface":
            payload.update({
                "K_min": 90,
                "K_max": 110,
                "K_steps": 3,
                "T_min": 0.5,
                "T_max": 1.5,
                "T_steps": 3,
            })

        response = client.post(path, json=payload, headers=self._auth_headers())

        assert response.status_code == 422

    def test_put_greeks_are_rejected_before_computation(self):
        response = client.post(
            "/greeks",
            json=_pricing_payload("european_put"),
            headers=self._auth_headers(),
        )

        assert response.status_code == 422
        assert response.json() == {"detail": "European put Greeks are not yet validated"}

    def test_openapi_exposes_only_validated_option_types(self):
        schema = client.get("/openapi.json").json()

        assert schema["components"]["schemas"]["PricingRequest"]["properties"][
            "option_type"
        ]["enum"] == list(SUPPORTED_OPTION_TYPES)


class TestValidRequest:
    """Tests that a valid authenticated request returns 200."""

    def _auth_headers(self):
        return {"Authorization": f"Bearer {_make_token()}"}

    @pytest.mark.parametrize("option_type", SUPPORTED_OPTION_TYPES)
    def test_authenticated_valid_request_returns_200(self, option_type):
        response = client.post(
            "/price",
            json=_pricing_payload(option_type),
            headers=self._auth_headers(),
        )
        assert response.status_code == 200, (
            f"Expected 200, got {response.status_code}: {response.json()}"
        )
        data = response.json()
        assert "price" in data
        assert "greeks" in data
        assert data["price"] > 0
        assert (data["greeks"] is not None) is (option_type == "european_call")

    def test_put_request_uses_put_payoff(self):
        payload = _pricing_payload("european_put")
        payload.update({"S0": 50, "K": 100})

        response = client.post("/price", json=payload, headers=self._auth_headers())

        assert response.status_code == 200
        assert response.json()["price"] > 40
        assert response.json()["greeks"] is None

    @pytest.mark.parametrize("option_type", SUPPORTED_OPTION_TYPES)
    def test_surface_supports_validated_option_types(self, option_type):
        payload = _pricing_payload(option_type)
        payload.update({
            "K_min": 90,
            "K_max": 110,
            "K_steps": 3,
            "T_min": 0.5,
            "T_max": 1.5,
            "T_steps": 3,
        })

        response = client.post("/surface", json=payload, headers=self._auth_headers())

        assert response.status_code == 200
        assert response.json()["option_type"] == option_type
        assert all(point["price"] is not None for point in response.json()["points"])

    @pytest.mark.parametrize("option_type", SUPPORTED_OPTION_TYPES)
    def test_websocket_prices_validated_option_types(self, option_type):
        with client.websocket_connect(f"/ws/price?token={_make_token()}") as websocket:
            assert websocket.receive_json()["type"] == "connected"
            websocket.send_json(_pricing_payload(option_type))
            message = websocket.receive_json()

        assert message["type"] == "price"
        assert message["data"]["price"] > 0
        assert (message["data"]["greeks"] is not None) is (
            option_type == "european_call"
        )

    @pytest.mark.parametrize("option_type", UNSUPPORTED_OPTION_TYPES)
    def test_websocket_rejects_unsupported_option_types(self, option_type):
        with client.websocket_connect(f"/ws/price?token={_make_token()}") as websocket:
            assert websocket.receive_json()["type"] == "connected"
            websocket.send_json(_pricing_payload(option_type))
            message = websocket.receive_json()

        assert message["type"] == "error"
        assert "option_type" in message["message"]

    def test_health_endpoint_no_auth(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "version": "1.0.0"}
