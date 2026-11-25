"""Bounded-Autonomy Governance Gateway & Fail-Closed Deterministic Tier A/B AST Gate (Section 3.3)."""

from okf_gov.governance.gateway import (
    DifferentialGovernanceGateway,
    GovernanceGateway,
    GovernanceOutcome,
    NegativeAuthorityViolation,
    ProposalContract,
    StructuralDiffAssessment,
    classify_structural_vs_substantive_change,
)

__all__ = [
    "DifferentialGovernanceGateway",
    "GovernanceGateway",
    "GovernanceOutcome",
    "NegativeAuthorityViolation",
    "ProposalContract",
    "StructuralDiffAssessment",
    "classify_structural_vs_substantive_change",
]
