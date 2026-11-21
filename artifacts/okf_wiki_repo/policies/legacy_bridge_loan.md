---
type: Enterprise Product Policy
title: Legacy Bridge Loan Policy (2025)
resource: https://enterprise.example.com/catalog/policies/legacy_bridge_loan
canonical_domain: enterprise.example.com
tags:
- credit
- bridge-loan
- legacy
epistemic_status: asserted
status: active
generated: ingestion-skill-v1.0
verified: risk-governance-committee@enterprise.example.com
stale_after: '2026-03-01T00:00:00Z'
sources:
- author: Corporate Credit Policy Board
  last_modified: '2025-04-01T00:00:00Z'
  usage_count: 120
  license: Internal-Canonical
attester:
  runtime: wasm32-wasi
  parameters:
    max_bridge_term_days: 90
    min_liquidity_ratio: 1.1
  computation: ./attesters/verify_policy_bounds.wasm
  computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
  executor: wasmtime-hermetic-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 49e0d2b4241299fd36970b02642c880f4dc0611c64e51b3d4e184399e66cbc74
last_delta_id: delta-2025-04-01-0002
---

# Legacy Bridge Loan Policy (2025)

## Expired Facility Terms
- **Maximum Bridge Term:** 90 days
- **Minimum Liquidity Ratio:** 1.10
