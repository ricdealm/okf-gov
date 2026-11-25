---
type: Enterprise Product Policy
title: Treasury Policies Control POL-033
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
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
