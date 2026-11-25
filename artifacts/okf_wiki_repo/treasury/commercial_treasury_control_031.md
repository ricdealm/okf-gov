---
type: Treasury Liquidity Mandate
title: Commercial Treasury Control TRE-031
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Treasury Governance Board
  last_modified: '2026-04-09T02:00:00Z'
attester:
  runtime: cel
  expression: policy.cash_reserve_pct >= 5.0 && policy.cash_reserve_pct <= 100.0
  parameters:
    cash_reserve_pct: 42.0
  attester: k2026-risk-board
tags:
- treasury
- reserve
- liquidity
- capital
- commercial
- tre-031
---

## Commercial Treasury Control TRE-031

Official governance specification for control `TRE-031` in the `treasury` domain.

### Canonical Parameters

* **Control Code:** `TRE-031`
* **Cash Reserve Floor:** 42.0%
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Institutional Treasury Control TRE-023](./institutional_treasury_control_023.md)
