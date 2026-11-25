---
type: Enterprise Product Policy
title: Regional Policies Control POL-057
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
  last_modified: '2026-04-15T14:00:00Z'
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
- regional
- pol-057
---

## Regional Policies Control POL-057

Official governance specification for control `POL-057` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-057`
* **Minimum Liquidity Ratio:** 2.34
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Syndicated Policies Control POL-049](./syndicated_policies_control_049.md)
