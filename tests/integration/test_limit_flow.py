"""Integration test for the limit monitoring flow end-to-end."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

from src.collectors.limit_collector import LimitCollectionResult, LimitCollector
from src.models.limit import LimitMonitorResult, LimitRiskLevel
from src.services.limit_monitor import LimitMonitor


def test_limit_monitoring_end_to_end() -> None:
    """Run LimitMonitor with a mocked collector and verify the full result."""

    # Arrange: build a mock collector with varied limit data
    collector = MagicMock(spec=LimitCollector)
    collector.collect_limits.return_value = LimitCollectionResult(
        limits=[
            {
                "service_name": "compute",
                "limit_name": "vm-standard-count",
                "scope_type": "REGION",
                "scope_value": "us-phoenix-1",
                "limit_value": 100,
                "current_usage": 50,
            },
            {
                "service_name": "block-storage",
                "limit_name": "total-storage-gb",
                "scope_type": "REGION",
                "scope_value": "us-phoenix-1",
                "limit_value": 1000,
                "current_usage": 850,
            },
            {
                "service_name": "vcn",
                "limit_name": "vcn-count",
                "scope_type": "REGION",
                "scope_value": "us-phoenix-1",
                "limit_value": 10,
                "current_usage": 9,
            },
            {
                "service_name": "load-balancer",
                "limit_name": "lb-count",
                "scope_type": "REGION",
                "scope_value": "us-phoenix-1",
                "limit_value": 5,
                "current_usage": 5,
            },
        ],
        errors=["Failed to collect limits for service database: timeout"],
        services_failed=["database"],
    )

    # Act
    monitor = LimitMonitor(collector=collector, skip_quota=True)
    result = monitor.monitor("ocid1.tenancy.oc1..test")

    # Assert: result structure
    assert isinstance(result, LimitMonitorResult)

    # Completeness reflects partial failure
    assert result.completeness == "partial"
    assert result.services_failed == ["database"]
    assert result.incomplete_reasons is not None
    assert len(result.incomplete_reasons) == 1

    # All four valid limits are present
    assert len(result.limits) == 4

    by_service = {s.service_name: s for s in result.limits}

    # compute: 50/100 = 0.5 -> normal
    compute = by_service["compute"]
    assert compute.usage_ratio == Decimal("0.5000")
    assert compute.risk_level == LimitRiskLevel.NORMAL.value

    # block-storage: 850/1000 = 0.85 -> approaching
    bs = by_service["block-storage"]
    assert bs.usage_ratio == Decimal("0.8500")
    assert bs.risk_level == LimitRiskLevel.APPROACHING.value

    # vcn: 9/10 = 0.9 -> critical
    vcn = by_service["vcn"]
    assert vcn.usage_ratio == Decimal("0.9000")
    assert vcn.risk_level == LimitRiskLevel.CRITICAL.value

    # load-balancer: 5/5 = 1.0 -> exceeded
    lb = by_service["load-balancer"]
    assert lb.usage_ratio == Decimal("1.0000")
    assert lb.risk_level == LimitRiskLevel.EXCEEDED.value

    # Verify fields are correctly populated
    assert compute.scope_type == "REGION"
    assert compute.scope_value == "us-phoenix-1"
    assert compute.limit_value == Decimal("100")
    assert compute.current_usage == Decimal("50")
