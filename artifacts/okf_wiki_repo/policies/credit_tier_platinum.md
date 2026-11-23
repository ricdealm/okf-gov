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
  license: Internal-Canonical
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.0
    && policy.max_credit_limit_usd >= policy.min_credit_limit_usd
  parameters:
    min_liquidity_ratio: 1.35
    min_credit_limit_usd: 250000
    max_credit_limit_usd: 2000000
  executor: cel-python-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: ceb198aefb41fde5ac3c6462a8f98036dacef4045aa95393eb19da6c36dbca38
last_delta_id: delta-2026-06-15-0042
---

# Platinum Corporate Credit Line Terms

## Eligibility & Financial Covenants
- **Minimum Liquidity Ratio:** 1.35
- **Revolving Credit Limit:** USD 250,000 to USD 2,000,000
- **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).
- **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).
