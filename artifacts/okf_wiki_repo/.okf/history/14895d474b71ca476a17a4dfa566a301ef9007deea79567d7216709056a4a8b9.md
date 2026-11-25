---
type: Treasury Liquidity Mandate
title: Treasury Treasury Control TRE-039
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Treasury Governance Board
  last_modified: '2026-04-11T02:00:00Z'
attester:
  runtime: cel
  expression: policy.cash_reserve_pct >= 5.0 && policy.cash_reserve_pct <= 100.0
  parameters:
    cash_reserve_pct: 40.5
  attester: k2026-risk-board
tags:
- treasury
- reserve
- liquidity
- capital
- treasury
- tre-039
---

## Treasury Treasury Control TRE-039

Official governance specification for control `TRE-039` in the `treasury` domain.

### Canonical Parameters

* **Control Code:** `TRE-039`
* **Cash Reserve Floor:** 40.5%
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Commercial Treasury Control TRE-031](./commercial_treasury_control_031.md)
