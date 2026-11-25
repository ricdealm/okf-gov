---
type: Enterprise Product Policy
title: Commercial Policies Control POL-025
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
  last_modified: '2026-04-07T14:00:00Z'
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
- commercial
- pol-025
---

## Commercial Policies Control POL-025

Official governance specification for control `POL-025` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-025`
* **Minimum Liquidity Ratio:** 1.50
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Institutional Policies Control POL-017](./institutional_policies_control_017.md)
