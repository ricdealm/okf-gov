---
type: Treasury Liquidity Mandate
title: Syndicated Treasury Control TRE-055
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Treasury Governance Board
  last_modified: '2026-04-15T02:00:00Z'
attester:
  runtime: cel
  expression: policy.cash_reserve_pct >= 5.0 && policy.cash_reserve_pct <= 100.0
  parameters:
    cash_reserve_pct: 37.5
  attester: k2026-risk-board
tags:
- treasury
- reserve
- liquidity
- capital
- syndicated
- tre-055
---

## Syndicated Treasury Control TRE-055

Official governance specification for control `TRE-055` in the `treasury` domain.

### Canonical Parameters

* **Control Code:** `TRE-055`
* **Cash Reserve Floor:** 37.5%
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Sovereign Treasury Control TRE-047](./sovereign_treasury_control_047.md)
