---
type: Enterprise Product Policy
title: Strategic Policies Control POL-065
description: Canonical governance specification for control POL-065 in the policies
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-17T14:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-17T14:05:00Z'
sources:
- id: board-policies
  resource: urn:okf:governance:policies:pol-065
  title: Policies Governance Board
  author: Policies Governance Board
  last_modified: '2026-04-17T14:00:00Z'
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.5
  parameters:
    min_liquidity_ratio: 1.5
  attester: k2026-risk-board
tags:
- credit
- liquidity
- policy
- covenant
- strategic
- pol-065
---

## Strategic Policies Control POL-065

Official governance specification for control `POL-065` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-065`
* **Minimum Liquidity Ratio:** 1.50
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Regional Policies Control POL-057](./regional_policies_control_057.md)
