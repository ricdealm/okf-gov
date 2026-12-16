---
type: Enterprise Product Policy
title: Institutional Policies Control POL-017
description: Canonical governance specification for control POL-017 in the policies
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-05T14:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-05T14:05:00Z'
sources:
- id: board-policies
  resource: urn:okf:governance:policies:pol-017
  title: Policies Governance Board
  author: Policies Governance Board
  last_modified: '2026-04-05T14:00:00Z'
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.5
  parameters:
    min_liquidity_ratio: 2.34
  attester: k2026-risk-board
tags:
- credit
- liquidity
- policy
- covenant
- institutional
- pol-017
---

## Institutional Policies Control POL-017

Official governance specification for control `POL-017` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-017`
* **Minimum Liquidity Ratio:** 2.34
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Enterprise Policies Control POL-009](./enterprise_policies_control_009.md)
