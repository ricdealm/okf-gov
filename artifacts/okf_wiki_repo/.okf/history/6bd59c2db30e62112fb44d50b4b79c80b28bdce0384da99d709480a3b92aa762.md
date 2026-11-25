---
type: Treasury Liquidity Mandate
title: Sovereign Treasury Control TRE-047
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Treasury Governance Board
  last_modified: '2026-04-13T02:00:00Z'
attester:
  runtime: cel
  expression: policy.cash_reserve_pct >= 5.0 && policy.cash_reserve_pct <= 100.0
  parameters:
    cash_reserve_pct: 39.0
  attester: k2026-risk-board
tags:
- treasury
- reserve
- liquidity
- capital
- sovereign
- tre-047
---

## Sovereign Treasury Control TRE-047

Official governance specification for control `TRE-047` in the `treasury` domain.

### Canonical Parameters

* **Control Code:** `TRE-047`
* **Cash Reserve Floor:** 39.0%
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Treasury Treasury Control TRE-039](./treasury_treasury_control_039.md)
