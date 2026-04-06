"""Mock data for E2E testing without real OCI access.

Provides realistic test scenarios:
- Cost spike: Compute costs +60%, Block Volume +35%
- Limit exhaustion: Compute VM at 95%, GPU at 88%
- Cleanup candidates: Old idle instances, unused volumes
"""

from __future__ import annotations

from src.collectors.cost_collector import CostCollectionResult
from src.collectors.limit_collector import LimitCollectionResult


def get_mock_cost_data() -> CostCollectionResult:
    """Return realistic cost data with significant deltas."""
    return CostCollectionResult(
        metrics=[
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Compute",
                "cost_amount": 8500.0,
                "previous_cost_amount": 5300.0,  # +60%
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Block Volume",
                "cost_amount": 3200.0,
                "previous_cost_amount": 2370.0,  # +35%
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Object Storage",
                "cost_amount": 1200.0,
                "previous_cost_amount": 1150.0,  # +4% (stable)
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Networking",
                "cost_amount": 950.0,
                "previous_cost_amount": 900.0,  # +5% (stable)
            },
            {
                "dimension_type": "SERVICE",
                "dimension_value": "Database",
                "cost_amount": 2800.0,
                "previous_cost_amount": 1600.0,  # +75%
            },
        ],
        errors=[],
        missing_periods=[],
    )


def get_mock_limit_data() -> LimitCollectionResult:
    """Return realistic limit data with various risk levels."""
    return LimitCollectionResult(
        limits=[
            {
                "service_name": "Compute",
                "limit_name": "vm-standard-e4-flex-count",
                "scope_type": "REGION",
                "scope_value": "ap-tokyo-1",
                "limit_value": 100,
                "current_usage": 95,  # 95% → critical
            },
            {
                "service_name": "Compute",
                "limit_name": "gpu-a10-count",
                "scope_type": "AD",
                "scope_value": "AP-TOKYO-1-AD-1",
                "limit_value": 8,
                "current_usage": 7,  # 87.5% → approaching
            },
            {
                "service_name": "Block Volume",
                "limit_name": "total-storage-gbs",
                "scope_type": "REGION",
                "scope_value": "ap-tokyo-1",
                "limit_value": 50000,
                "current_usage": 47500,  # 95% → critical
            },
            {
                "service_name": "VCN",
                "limit_name": "vcn-count",
                "scope_type": "REGION",
                "scope_value": "ap-tokyo-1",
                "limit_value": 50,
                "current_usage": 12,  # 24% → normal
            },
            {
                "service_name": "Load Balancer",
                "limit_name": "lb-flexible-count",
                "scope_type": "REGION",
                "scope_value": "ap-tokyo-1",
                "limit_value": 20,
                "current_usage": 20,  # 100% → exceeded
            },
        ],
        errors=[],
        services_failed=[],
    )


def get_mock_ri_resources():
    """Return realistic RI resource data for cleanup evaluation."""
    return [
        {
            "resource_id": "ocid1.instance.oc1.ap-tokyo-1.aaa111old",
            "resource_type": "compute.instance",
            "signals": {
                "created_at_old": True,
                "no_recent_change": True,
                "stopped_or_idle": True,
                "few_dependencies": True,
                "low_usage_signal": True,
                "relatively_high_cost": True,
            },
        },
        {
            "resource_id": "ocid1.instance.oc1.ap-tokyo-1.aaa222idle",
            "resource_type": "compute.instance",
            "signals": {
                "created_at_old": True,
                "no_recent_change": True,
                "stopped_or_idle": True,
                "few_dependencies": False,
                "low_usage_signal": True,
                "relatively_high_cost": False,
            },
        },
        {
            "resource_id": "ocid1.volume.oc1.ap-tokyo-1.bbb333unused",
            "resource_type": "blockstorage.volume",
            "signals": {
                "created_at_old": True,
                "no_recent_change": True,
                "stopped_or_idle": False,
                "few_dependencies": True,
                "low_usage_signal": None,
                "relatively_high_cost": True,
            },
        },
        {
            "resource_id": "ocid1.instance.oc1.ap-tokyo-1.ccc444recent",
            "resource_type": "compute.instance",
            "signals": {
                "created_at_old": False,
                "no_recent_change": False,
                "stopped_or_idle": False,
                "few_dependencies": False,
                "low_usage_signal": False,
                "relatively_high_cost": False,
            },
        },
    ]
