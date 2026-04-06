from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.models.cleanup import (
    CleanupEvaluationResult,
    InventoryCandidate,
    InventorySignals,
)
from src.services.scoring import CleanupScorer


class CleanupEvaluator:
    """Evaluates a list of resources and produces scored cleanup candidates.

    The evaluator applies the ``CleanupScorer`` to each resource's
    inventory signals, ranks them by score (descending), and returns
    a ``CleanupEvaluationResult`` with completeness metadata.
    """

    def __init__(self) -> None:
        self.scorer = CleanupScorer()

    def evaluate(
        self, resources: List[Dict[str, Any]]
    ) -> CleanupEvaluationResult:
        """Evaluate cleanup candidates from resource inventory signals.

        Each resource dict should have:
        - resource_id: str
        - resource_type: str
        - signals: dict with InventorySignals fields
        """
        candidates: List[InventoryCandidate] = []
        errors: List[str] = []

        for resource in resources:
            try:
                signals = InventorySignals(**resource.get("signals", {}))
                score, breakdown = self.scorer.calculate_cleanup_score(signals)
                confidence = self.scorer.calculate_confidence(signals)

                candidate = InventoryCandidate(
                    resource_id=resource["resource_id"],
                    resource_type=resource["resource_type"],
                    cleanup_score=score,
                    confidence=confidence,
                    signals=signals,
                    scoring_breakdown=breakdown,
                )
                candidates.append(candidate)
            except Exception as e:
                errors.append(
                    f"Failed to evaluate {resource.get('resource_id', 'unknown')}: {str(e)}"
                )

        # Sort by score descending
        candidates.sort(key=lambda c: c.cleanup_score, reverse=True)

        completeness = "complete" if not errors else "partial"
        incomplete_reasons = errors if errors else None

        return CleanupEvaluationResult(
            candidates=candidates,
            total_evaluated=len(candidates),
            completeness=completeness,
            incomplete_reasons=incomplete_reasons,
        )
