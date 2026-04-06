"""T020: Unit tests for /agent-card endpoint."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


class TestAgentCardEndpoint:
    """Test GET /agent-card endpoint."""

    def test_agent_card_returns_200(self):
        response = client.get("/agent-card")
        assert response.status_code == 200

    def test_agent_card_returns_name(self):
        response = client.get("/agent-card")
        data = response.json()
        assert data["name"] == "CQ"

    def test_agent_card_returns_version(self):
        response = client.get("/agent-card")
        data = response.json()
        assert data["version"] == "0.1.0"

    def test_agent_card_returns_skills(self):
        response = client.get("/agent-card")
        data = response.json()
        assert "skills" in data
        skill_names = [s["name"] for s in data["skills"]]
        assert "cost-analysis" in skill_names
        assert "cost-forecast" in skill_names
        assert "limit-monitor" in skill_names
        assert "cleanup-evaluation" in skill_names
        assert "issue-ranking" in skill_names

    def test_agent_card_returns_endpoints(self):
        response = client.get("/agent-card")
        data = response.json()
        assert data["endpoints"]["tasks"] == "/tasks"
        assert data["endpoints"]["health"] == "/health"

    def test_agent_card_has_description(self):
        response = client.get("/agent-card")
        data = response.json()
        assert "description" in data
        assert len(data["description"]) > 0
