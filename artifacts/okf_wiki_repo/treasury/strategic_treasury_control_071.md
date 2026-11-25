---
type: Treasury Liquidity Mandate
title: Strategic Treasury Control TRE-071
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Treasury Governance Board
  last_modified: '2026-04-19T02:00:00Z'
attester:
  runtime: cel
  expression: policy.cash_reserve_pct >= 5.0 && policy.cash_reserve_pct <= 100.0
  parameters:
    cash_reserve_pct: 34.5
  attester: k2026-risk-board
tags:
- treasury
- reserve
- liquidity
- capital
- strategic
- tre-071
---

## Strategic Treasury Control TRE-071

Official governance specification for control `TRE-071` in the `treasury` domain.

### Canonical Parameters

* **Control Code:** `TRE-071`
* **Cash Reserve Floor:** 34.5%
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Regional Treasury Control TRE-063](./regional_treasury_control_063.md)
