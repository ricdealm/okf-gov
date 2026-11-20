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
  runtime: python3.11
  parameters:
    min_liquidity_ratio: 1.35
    min_credit_usd: 250000
    max_credit_usd: 2000000
  computation: ./attesters/verify_policy_bounds.py
  computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
  executor: ci-governance-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 6e36a38cbc46f95ee9732d56b202a9f7ad57608a6fba8f0d92f1c99757d22e5a
last_delta_id: delta-2026-06-15-0042
---

# Platinum Corporate Credit Line Terms

## Eligibility & Financial Covenants
- **Minimum Liquidity Ratio:** 1.35
- **Revolving Credit Limit:** USD 250,000 to USD 2,000,000
- **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).
- **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).
