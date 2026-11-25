---
type: Enterprise Product Policy
title: Enterprise Policies Control POL-009
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
  last_modified: '2026-04-03T14:00:00Z'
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
- enterprise
- pol-009
---

## Enterprise Policies Control POL-009

Official governance specification for control `POL-009` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-009`
* **Minimum Liquidity Ratio:** 1.78
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Platinum Policies Control POL-001](./platinum_policies_control_001.md)
