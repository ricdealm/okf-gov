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
  runtime: wasm32-wasi
  parameters:
    min_dscr: 1.5
    collateral_coverage_pct: 110
  computation: ./attesters/verify_policy_bounds.wasm
  computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
  executor: wasmtime-hermetic-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: b379ee85ee3aec54798cab22712d49676c33b1ebfa21d955a94eeb16176dcc54
last_delta_id: delta-2026-01-15-0003
---

# Underwriting Risk Matrix

## Corporate Risk Thresholds
- **Minimum Debt-Service Coverage Ratio (DSCR):** 1.50
- **Collateral Coverage Requirement:** 110% of drawn facility
- **Exposure Ledger Table:** Persisted in [Credit Exposure Table Schema](../schemas/credit_exposure_table.md).
- **Applicable Policy:** Supports [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).
