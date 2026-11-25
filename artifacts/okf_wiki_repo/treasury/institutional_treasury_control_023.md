---
type: Treasury Liquidity Mandate
title: Institutional Treasury Control TRE-023
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Treasury Governance Board
  last_modified: '2026-04-07T02:00:00Z'
attester:
  runtime: cel
  expression: policy.cash_reserve_pct >= 5.0 && policy.cash_reserve_pct <= 100.0
  parameters:
    cash_reserve_pct: 43.5
  attester: k2026-risk-board
tags:
- treasury
- reserve
- liquidity
- capital
- institutional
- tre-023
---

## Institutional Treasury Control TRE-023

Official governance specification for control `TRE-023` in the `treasury` domain.

### Canonical Parameters

* **Control Code:** `TRE-023`
* **Cash Reserve Floor:** 43.5%
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Enterprise Treasury Control TRE-015](./enterprise_treasury_control_015.md)
