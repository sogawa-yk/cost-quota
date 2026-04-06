"""OCI Quota and Resource Availability collector.

Fetches:
1. Quota policies (via QuotasClient from HOME REGION)
2. Resource availability per limit/compartment/AD (via LimitsClient.get_resource_availability)

Uses API Key authentication since Instance Principal lacks Limits/Quotas permissions.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import oci

from src.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class QuotaStatement:
    """Parsed quota statement."""
    service: str
    limit_pattern: str
    value: int
    compartment_path: str
    is_zero: bool = False


@dataclass
class ResourceAvailability:
    """Resource availability for a specific limit."""
    service_name: str
    limit_name: str
    scope_type: str  # AD / REGION
    scope_value: str
    compartment_id: str
    compartment_name: str
    available: Optional[int]
    used: Optional[int]
    effective_quota_value: Optional[int]
    service_limit: Optional[int]  # tenancy-level limit


@dataclass
class QuotaCollectionResult:
    """Result of collecting quota and availability data."""
    quotas: List[Dict[str, Any]] = field(default_factory=list)
    availabilities: List[ResourceAvailability] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class QuotaCollector:
    """Collects OCI quota policies and resource availability."""

    def __init__(self) -> None:
        self._config = self._load_api_key_config()

    @staticmethod
    def _load_api_key_config() -> Optional[dict]:
        """Load OCI API Key config from mounted secret or file."""
        settings = get_settings()
        try:
            config = oci.config.from_file(
                file_location=settings.oci_config_file,
                profile_name=settings.oci_config_profile,
            )
            oci.config.validate_config(config)
            return config
        except Exception as e:
            logger.warning("Failed to load OCI API Key config: %s", e)
            return None

    def collect_quotas(self, tenancy_id: str) -> QuotaCollectionResult:
        """Collect all quota policies from the tenancy (HOME REGION required)."""
        result = QuotaCollectionResult()

        if not self._config:
            result.errors.append("OCI API Key config not available")
            return result

        try:
            # QuotasClient must use HOME REGION
            home_region = self._get_home_region(tenancy_id)
            if not home_region:
                result.errors.append("Failed to determine home region")
                return result

            config = dict(self._config)
            config["region"] = home_region

            quotas_client = oci.limits.QuotasClient(config)
            quotas = oci.pagination.list_call_get_all_results(
                quotas_client.list_quotas,
                compartment_id=tenancy_id,
            ).data

            for q in quotas:
                detail = quotas_client.get_quota(q.id).data
                parsed_statements = [
                    self._parse_statement(s) for s in (detail.statements or [])
                ]
                result.quotas.append({
                    "quota_id": q.id,
                    "name": q.name,
                    "compartment_id": q.compartment_id,
                    "statements": detail.statements or [],
                    "parsed": [
                        vars(ps) for ps in parsed_statements if ps is not None
                    ],
                })

            logger.info(
                "Collected %d quota policies with %d total statements",
                len(result.quotas),
                sum(len(q["statements"]) for q in result.quotas),
            )

        except Exception as e:
            logger.error("Failed to collect quotas: %s", e)
            result.errors.append(f"Quota collection failed: {e}")

        return result

    def collect_resource_availability(
        self,
        tenancy_id: str,
        service_name: str,
        limit_names: List[str],
        compartment_id: Optional[str] = None,
    ) -> List[ResourceAvailability]:
        """Get resource availability for specific limits."""
        if not self._config:
            return []

        results = []
        target_compartment = compartment_id or tenancy_id

        try:
            limits_client = oci.limits.LimitsClient(self._config)
            identity = oci.identity.IdentityClient(self._config)

            # Get ADs for region
            ads = identity.list_availability_domains(
                compartment_id=tenancy_id
            ).data
            ad_names = [ad.name for ad in ads]

            for limit_name in limit_names:
                for ad_name in ad_names:
                    try:
                        avail = limits_client.get_resource_availability(
                            service_name=service_name,
                            limit_name=limit_name,
                            compartment_id=target_compartment,
                            availability_domain=ad_name,
                        ).data

                        results.append(ResourceAvailability(
                            service_name=service_name,
                            limit_name=limit_name,
                            scope_type="AD",
                            scope_value=ad_name,
                            compartment_id=target_compartment,
                            compartment_name="",
                            available=avail.available,
                            used=avail.used,
                            effective_quota_value=avail.effective_quota_value,
                            service_limit=None,
                        ))
                    except Exception as e:
                        if "InvalidParameter" not in str(e):
                            logger.warning(
                                "Failed to get availability for %s/%s: %s",
                                service_name, limit_name, e,
                            )

        except Exception as e:
            logger.error("Failed to collect resource availability: %s", e)

        return results

    def _get_home_region(self, tenancy_id: str) -> Optional[str]:
        """Get the tenancy's home region."""
        if not self._config:
            return None
        try:
            identity = oci.identity.IdentityClient(self._config)
            tenancy = identity.get_tenancy(tenancy_id).data
            # home_region_key is like "IAD", need to map to region name
            regions = identity.list_region_subscriptions(tenancy_id).data
            for r in regions:
                if r.is_home_region:
                    return r.region_name
        except Exception as e:
            logger.error("Failed to get home region: %s", e)
        return None

    @staticmethod
    def _parse_statement(statement: str) -> Optional[QuotaStatement]:
        """Parse a quota statement string into structured data.

        Examples:
            "set compute-core quotas /*-core-count*/ to 3 in compartment member:yuki.sogawa"
            "zero compute-core quotas /*gpu*/ in compartment member"
        """
        # Pattern: set SERVICE quotas PATTERN to VALUE in compartment PATH
        set_match = re.match(
            r"set\s+([\w-]+)\s+quotas?\s+(.+?)\s+to\s+(\d+)\s+in\s+compartment\s+(.+)",
            statement.strip(),
            re.IGNORECASE,
        )
        if set_match:
            return QuotaStatement(
                service=set_match.group(1),
                limit_pattern=set_match.group(2).strip(),
                value=int(set_match.group(3)),
                compartment_path=set_match.group(4).strip(),
            )

        # Pattern: zero SERVICE quotas PATTERN in compartment PATH
        zero_match = re.match(
            r"zero\s+([\w-]+)\s+quotas?\s+(.+?)\s+in\s+compartment\s+(.+)",
            statement.strip(),
            re.IGNORECASE,
        )
        if zero_match:
            return QuotaStatement(
                service=zero_match.group(1),
                limit_pattern=zero_match.group(2).strip(),
                value=0,
                compartment_path=zero_match.group(3).strip(),
                is_zero=True,
            )

        return None
