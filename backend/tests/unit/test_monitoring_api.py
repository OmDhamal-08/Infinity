"""Unit tests for Phase 6 /api/v1/monitoring/* endpoints and WebSocket events."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.config.settings import load_settings

pytestmark = pytest.mark.unit

TOKEN = "phase6-monitoring-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def test_monitoring_consent_pause_manual_rules_and_purge_endpoints() -> None:
    runtime = BackendRuntime(load_settings())
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts())

    with TestClient(app, base_url="http://127.0.0.1") as client:
        status_res = client.get("/api/v1/monitoring/status", headers=AUTH)
        assert status_res.status_code == 200
        assert status_res.json()["consent_granted"] is False

        consent_res = client.post("/api/v1/monitoring/consent", headers=AUTH)
        assert consent_res.status_code == 200
        assert consent_res.json()["consent_granted"] is True
        assert consent_res.json()["active"] is True

        pause_res = client.post(
            "/api/v1/monitoring/pause",
            headers=AUTH,
            json={"minutes": 30},
        )
        assert pause_res.status_code == 200
        assert pause_res.json()["paused"] is True

        resume_res = client.post("/api/v1/monitoring/resume", headers=AUTH)
        assert resume_res.status_code == 200
        assert resume_res.json()["paused"] is False

        manual_res = client.post(
            "/api/v1/monitoring/manual",
            headers=AUTH,
            json={"title": "Whiteboard design", "category": "productive", "duration_minutes": 45},
        )
        assert manual_res.status_code == 201
        session_id = manual_res.json()["id"]

        summary_res = client.get("/api/v1/monitoring/summary", headers=AUTH)
        assert summary_res.status_code == 200
        assert summary_res.json()["productive_seconds"] == 2700

        rule_res = client.post(
            "/api/v1/monitoring/rules",
            headers=AUTH,
            json={"kind": "domain", "pattern": "youtube.com", "category": "learning"},
        )
        assert rule_res.status_code == 200
        rule_id = rule_res.json()["id"]

        rules_list = client.get("/api/v1/monitoring/rules", headers=AUTH)
        assert rules_list.status_code == 200
        assert len(rules_list.json()) == 1

        del_rule = client.delete(f"/api/v1/monitoring/rules/{rule_id}", headers=AUTH)
        assert del_rule.status_code == 200

        del_sess = client.delete(f"/api/v1/monitoring/sessions/{session_id}", headers=AUTH)
        assert del_sess.status_code == 200

        unconfirmed_purge = client.post(
            "/api/v1/monitoring/purge",
            headers=AUTH,
            json={"confirm": False},
        )
        assert unconfirmed_purge.status_code == 400

        purge_res = client.post(
            "/api/v1/monitoring/purge",
            headers=AUTH,
            json={"confirm": True},
        )
        assert purge_res.status_code == 200
        assert purge_res.json()["summary"]["total_active_seconds"] == 0
