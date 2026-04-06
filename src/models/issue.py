"""Pydantic models for issue domain objects."""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class AffectedResource(BaseModel):
    resource_id: str
    resource_type: str


class OwnerCandidate(BaseModel):
    candidate: str
    source: str  # defined_tag / created_by / audit_log
    confidence_score: Optional[Decimal] = None


class CostImpact(BaseModel):
    delta_amount: Decimal
    delta_ratio: Decimal
    currency: str = "USD"


class LimitImpact(BaseModel):
    usage_ratio: Decimal
    headroom: Decimal
    risk_level: str


class Issue(BaseModel):
    issue_id: str
    issue_type: str  # cost_spike / cost_high_persistent / limit_near_exhaustion / cleanup_candidate
    severity: str  # high / medium / low
    priority_score: int = Field(ge=0, le=100)
    summary: str
    affected_resources: List[AffectedResource] = []
    owner_candidates: List[OwnerCandidate] = []
    main_evidence: List[str] = []
    recommended_action: str
    requires_notification: bool = False
    cost_impact: Optional[CostImpact] = None
    limit_impact: Optional[LimitImpact] = None
    cleanup_score: Optional[int] = None
