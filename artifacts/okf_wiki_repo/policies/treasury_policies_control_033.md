---
type: Enterprise Product Policy
title: Treasury Policies Control POL-033
description: Canonical governance specification for control POL-033 in the policies
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-09T14:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-09T14:05:00Z'
sources:
- id: board-policies
  resource: urn:okf:governance:policies:pol-033
  title: Policies Governance Board
  author: Policies Governance Board
  last_modified: '2026-04-09T14:00:00Z'
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.5
  parameters:
    min_liquidity_ratio: 2.06
  attester: k2026-risk-board
tags:
- credit
- liquidity
- policy
- covenant
- treasury
- pol-033
---

## Treasury Policies Control POL-033

Official governance specification for control `POL-033` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-033`
* **Minimum Liquidity Ratio:** 2.06
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Commercial Policies Control POL-025](./commercial_policies_control_025.md)
