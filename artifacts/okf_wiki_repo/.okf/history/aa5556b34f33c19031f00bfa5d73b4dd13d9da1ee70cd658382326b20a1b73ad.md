---
type: Enterprise Product Policy
title: Core Policies Control POL-073
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Policies Governance Board
  last_modified: '2026-04-19T14:00:00Z'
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
- core
- pol-073
---

## Core Policies Control POL-073

Official governance specification for control `POL-073` in the `policies` domain.

### Canonical Parameters

* **Control Code:** `POL-073`
* **Minimum Liquidity Ratio:** 2.06
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Strategic Policies Control POL-065](./strategic_policies_control_065.md)
