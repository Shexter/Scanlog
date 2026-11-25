"""Milestone M0 readiness health check tests."""

from __future__ import annotations

from django.test import Client


def test_health_endpoint_returns_ok(client: Client) -> None:
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "scanlog-api"}
