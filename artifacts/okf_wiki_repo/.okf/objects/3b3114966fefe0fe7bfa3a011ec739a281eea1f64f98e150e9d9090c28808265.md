---
type: Enterprise Product Policy
title: Platinum Corporate Credit Line Terms
resource: https://enterprise.example.com/catalog/policies/credit_tier_platinum
canonical_domain: enterprise.example.com
tags:
- credit
- platinum
- underwriting
- corporate-terms
epistemic_status: asserted
status: active
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
stale_after: '2027-01-01T00:00:00Z'
sources:
- author: Corporate Credit Policy Board
  last_modified: '2026-06-15T10:00:00Z'
  usage_count: 1420
  license: Internal-Canonical
attester:
  runtime: wasm32-wasi
  parameters:
    min_liquidity_ratio: 1.35
    min_credit_usd: 250000
    max_credit_usd: 2000000
  computation: ./attesters/verify_policy_bounds.wasm
  computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
  executor: wasmtime-hermetic-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 3b3114966fefe0fe7bfa3a011ec739a281eea1f64f98e150e9d9090c28808265
last_delta_id: delta-2026-06-15-0042
---

# Platinum Corporate Credit Line Terms

## Eligibility & Financial Covenants
- **Minimum Liquidity Ratio:** 1.35
- **Revolving Credit Limit:** USD 250,000 to USD 2,000,000
- **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).
- **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).
