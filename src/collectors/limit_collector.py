"""OCI limit data collector."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List

import oci

from src.auth import get_oci_client

logger = logging.getLogger(__name__)


@dataclass
class LimitCollectionResult:
    """Result of collecting OCI service limit data."""

    limits: List[dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    services_failed: List[str] = field(default_factory=list)


class LimitCollector:
    """Collects service limit definitions and current usage from OCI."""

    def collect_limits(self, tenant_id: str) -> LimitCollectionResult:
        """Collect all service limits and their current usage values.

        Uses oci.limits.LimitsClient to enumerate limit definitions and
        fetch current usage for each.  Partial failures per-service are
        captured so the caller can decide how to proceed.

        Args:
            tenant_id: The OCI compartment / tenancy OCID.

        Returns:
            LimitCollectionResult with limits, errors, and failed services.
        """
        result = LimitCollectionResult()

        try:
            limits_client = get_oci_client(oci.limits.LimitsClient)
        except Exception as exc:
            msg = f"Failed to create LimitsClient: {exc}"
            logger.error(msg)
            result.errors.append(msg)
            return result

        # Discover available services
        try:
            services_response = limits_client.list_services(
                compartment_id=tenant_id
            )
            services = services_response.data
        except Exception as exc:
            msg = f"Failed to list services: {exc}"
            logger.error(msg)
            result.errors.append(msg)
            return result

        for svc in services:
            service_name = svc.name
            try:
                self._collect_service_limits(
                    limits_client, tenant_id, service_name, result
                )
            except Exception as exc:
                msg = f"Failed to collect limits for service {service_name}: {exc}"
                logger.warning(msg)
                result.errors.append(msg)
                result.services_failed.append(service_name)

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _collect_service_limits(
        client: oci.limits.LimitsClient,
        tenant_id: str,
        service_name: str,
        result: LimitCollectionResult,
    ) -> None:
        """Fetch definitions and values for a single service."""

        definitions_response = client.list_limit_definitions(
            compartment_id=tenant_id,
            service_name=service_name,
        )
        definitions = definitions_response.data

        # Build a map: limit_name -> definition for quick lookup
        def_map: Dict[str, object] = {d.name: d for d in definitions}

        values_response = client.list_limit_values(
            compartment_id=tenant_id,
            service_name=service_name,
        )
        values = values_response.data

        for val in values:
            limit_name = val.name
            scope_type = val.scope_type if val.scope_type else "GLOBAL"
            scope_value = val.availability_domain if val.availability_domain else ""
            limit_value = val.value if val.value is not None else 0
            current_usage = 0

            # Some value entries include usage info directly
            if hasattr(val, "used") and val.used is not None:
                current_usage = val.used

            result.limits.append(
                {
                    "service_name": service_name,
                    "limit_name": limit_name,
                    "scope_type": scope_type,
                    "scope_value": scope_value,
                    "limit_value": limit_value,
                    "current_usage": current_usage,
                }
            )
