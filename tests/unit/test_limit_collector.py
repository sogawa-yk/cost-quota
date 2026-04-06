"""Unit tests for the LimitCollector (mock-based)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.collectors.limit_collector import LimitCollector


def _mock_service(name: str) -> SimpleNamespace:
    return SimpleNamespace(name=name)


def _mock_definition(name: str) -> SimpleNamespace:
    return SimpleNamespace(name=name)


def _mock_value(
    name: str,
    value: int = 100,
    used: int = 50,
    scope_type: str = "REGION",
    availability_domain: str = "",
) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        value=value,
        used=used,
        scope_type=scope_type,
        availability_domain=availability_domain,
    )


class TestLimitCollector:
    """Mock-based tests for LimitCollector."""

    @patch("src.collectors.limit_collector.get_oci_client")
    def test_successful_collection(self, mock_get_client: MagicMock) -> None:
        client = MagicMock()
        mock_get_client.return_value = client

        client.list_services.return_value = SimpleNamespace(
            data=[_mock_service("compute")]
        )
        client.list_limit_definitions.return_value = SimpleNamespace(
            data=[_mock_definition("vm-standard-count")]
        )
        client.list_limit_values.return_value = SimpleNamespace(
            data=[_mock_value("vm-standard-count", value=100, used=60)]
        )

        collector = LimitCollector()
        result = collector.collect_limits("ocid1.tenancy.oc1..test")

        assert len(result.limits) == 1
        assert result.limits[0]["service_name"] == "compute"
        assert result.limits[0]["limit_name"] == "vm-standard-count"
        assert result.limits[0]["limit_value"] == 100
        assert result.limits[0]["current_usage"] == 60
        assert result.errors == []
        assert result.services_failed == []

    @patch("src.collectors.limit_collector.get_oci_client")
    def test_partial_failure(self, mock_get_client: MagicMock) -> None:
        client = MagicMock()
        mock_get_client.return_value = client

        # Two services: compute succeeds, network fails
        client.list_services.return_value = SimpleNamespace(
            data=[_mock_service("compute"), _mock_service("network")]
        )

        def list_definitions(compartment_id, service_name):
            if service_name == "network":
                raise RuntimeError("API timeout")
            return SimpleNamespace(data=[_mock_definition("vm-standard-count")])

        def list_values(compartment_id, service_name):
            if service_name == "network":
                raise RuntimeError("API timeout")
            return SimpleNamespace(
                data=[_mock_value("vm-standard-count", value=100, used=30)]
            )

        client.list_limit_definitions.side_effect = list_definitions
        client.list_limit_values.side_effect = list_values

        collector = LimitCollector()
        result = collector.collect_limits("ocid1.tenancy.oc1..test")

        assert len(result.limits) == 1
        assert result.limits[0]["service_name"] == "compute"
        assert "network" in result.services_failed
        assert len(result.errors) == 1

    @patch("src.collectors.limit_collector.get_oci_client")
    def test_total_failure(self, mock_get_client: MagicMock) -> None:
        mock_get_client.side_effect = RuntimeError("Cannot authenticate")

        collector = LimitCollector()
        result = collector.collect_limits("ocid1.tenancy.oc1..test")

        assert result.limits == []
        assert len(result.errors) == 1
        assert "Cannot authenticate" in result.errors[0]
