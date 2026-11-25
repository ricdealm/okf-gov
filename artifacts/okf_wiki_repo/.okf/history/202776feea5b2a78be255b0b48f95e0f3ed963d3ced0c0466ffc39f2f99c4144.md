---
type: Enterprise Product Policy
title: Sovereign Policies Control POL-041
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
  last_modified: '2026-04-11T14:00:00Z'
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.5
  parameters:
    min_liquidity_ratio: 1.22
  attester: k2026-risk-board
tags:
- credit
- liquidity
- policy
- covenant
- sovereign
- pol-041
---

## Sovereign Policies Control POL-041

Official governance specification for control `POL-041` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-041`
* **Minimum Liquidity Ratio:** 1.22
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Treasury Policies Control POL-033](./treasury_policies_control_033.md)
