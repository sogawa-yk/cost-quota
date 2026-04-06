"""T019: Unit tests for /health endpoint."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


class TestHealthEndpoint:
    """Test GET /health endpoint."""

    def test_health_returns_200(self):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_returns_healthy_status(self):
        response = client.get("/health")
        data = response.json()
        assert data["status"] == "healthy"

    def test_health_returns_version(self):
        response = client.get("/health")
        data = response.json()
        assert "version" in data
        assert data["version"] == "0.1.0"

    def test_health_returns_checks(self):
        response = client.get("/health")
        data = response.json()
        assert "checks" in data
        assert "database" in data["checks"]
        assert "oci_api" in data["checks"]
