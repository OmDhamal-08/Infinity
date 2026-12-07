"""Unit tests for local API security: Bearer auth, Host validation, and CORS."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import allowed_cors_origins, build_allowed_hosts
from infinity.config.settings import load_settings

pytestmark = pytest.mark.unit

TEST_TOKEN = "test-secret-bearer-token-123456"


def _make_client(*, environment: str = "development") -> TestClient:
    settings = load_settings(environment=environment)
    runtime = BackendRuntime(settings)
    app = create_app(
        runtime,
        TEST_TOKEN,
        allowed_hosts=build_allowed_hosts(include_testserver=True),
    )
    return TestClient(app)


def test_missing_or_invalid_bearer_token_returns_401() -> None:
    with _make_client() as client:
        assert client.get("/api/v1/health").status_code == 401
        assert (
            client.get("/api/v1/health", headers={"Authorization": "Bearer wrong"}).status_code
            == 401
        )
        assert (
            client.get(
                "/api/v1/health",
                headers={"Authorization": f"Bearer {TEST_TOKEN}"},
            ).status_code
            == 200
        )


def test_host_header_blocks_dns_rebinding() -> None:
    with _make_client() as client:
        resp = client.get(
            "/api/v1/health",
            headers={
                "Host": "evil.attacker.example",
                "Authorization": f"Bearer {TEST_TOKEN}",
            },
        )
        assert resp.status_code == 400
        assert "Invalid Host" in resp.json()["detail"]


def test_cors_restricts_origins_strictly() -> None:
    assert "http://tauri.localhost" in allowed_cors_origins("production")
    assert "http://localhost:1420" not in allowed_cors_origins("production")
    assert "http://localhost:1420" in allowed_cors_origins("development")

    with _make_client(environment="production") as client:
        allowed = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://tauri.localhost",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed.headers.get("access-control-allow-origin") == "http://tauri.localhost"

        blocked = client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://malicious.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" not in blocked.headers


def test_empty_token_rejected_on_app_creation() -> None:
    runtime = BackendRuntime(load_settings())
    with pytest.raises(ValueError, match="token"):
        create_app(runtime, "   ")
