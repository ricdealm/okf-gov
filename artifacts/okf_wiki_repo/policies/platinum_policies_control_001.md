---
type: Enterprise Product Policy
title: Platinum Policies Control POL-001
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
  last_modified: '2026-04-01T14:00:00Z'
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
- platinum
- pol-001
---

## Platinum Policies Control POL-001

Official governance specification for control `POL-001` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-001`
* **Minimum Liquidity Ratio:** 1.22
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Legacy Bridge Loan Policy (2025)](./legacy_bridge_loan.md)
