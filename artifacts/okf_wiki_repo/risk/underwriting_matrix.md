---
type: Enterprise Risk Policy
title: Underwriting Risk Matrix
resource: https://enterprise.example.com/catalog/risk/underwriting_matrix
canonical_domain: enterprise.example.com
tags:
- risk
- underwriting
- dscr
- collateral
epistemic_status: asserted
status: active
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
stale_after: '2027-01-01T00:00:00Z'
sources:
- author: Enterprise Risk Committee
  last_modified: '2026-01-15T09:00:00Z'
  usage_count: 875
  license: Internal-Canonical
attester:
  runtime: python3.11
  parameters:
    min_dscr: 1.5
    collateral_coverage_pct: 110
  computation: ./attesters/verify_policy_bounds.py
  computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
  executor: ci-governance-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 63f4cfb265433d865708dd269a90501cf41bb09a28456d55b579e3d173c1bbd6
last_delta_id: delta-2026-01-15-0003
---

# Underwriting Risk Matrix

## Corporate Risk Thresholds
- **Minimum Debt-Service Coverage Ratio (DSCR):** 1.50
- **Collateral Coverage Requirement:** 110% of drawn facility
- **Exposure Ledger Table:** Persisted in [Credit Exposure Table Schema](../schemas/credit_exposure_table.md).
- **Applicable Policy:** Supports [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).
