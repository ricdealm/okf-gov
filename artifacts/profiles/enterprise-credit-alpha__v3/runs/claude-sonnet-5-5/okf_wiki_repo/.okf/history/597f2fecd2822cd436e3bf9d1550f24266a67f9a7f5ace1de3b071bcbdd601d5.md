---
type: Enterprise Product Policy
title: Syndicated Policies Control POL-049
description: Canonical governance specification for control POL-049 in the policies
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-13T14:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-13T14:05:00Z'
sources:
- id: board-policies
  resource: urn:okf:governance:policies:pol-049
  title: Policies Governance Board
  author: Policies Governance Board
  last_modified: '2026-04-13T14:00:00Z'
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.5
  parameters:
    min_liquidity_ratio: 1.78
  attester: k2026-risk-board
tags:
- credit
- liquidity
- policy
- covenant
- syndicated
- pol-049
---

## Syndicated Policies Control POL-049

Official governance specification for control `POL-049` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-049`
* **Minimum Liquidity Ratio:** 1.78
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Sovereign Policies Control POL-041](./sovereign_policies_control_041.md)
