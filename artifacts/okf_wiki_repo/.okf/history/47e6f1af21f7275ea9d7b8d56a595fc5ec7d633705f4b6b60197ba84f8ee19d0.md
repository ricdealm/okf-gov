---
type: Enterprise Risk Policy
title: Platinum Risk Control RIS-002
description: Canonical governance specification for control RIS-002 in the risk domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-01T20:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-01T20:05:00Z'
sources:
- id: board-risk
  resource: urn:okf:governance:risk:ris-002
  title: Risk Governance Board
  author: Risk Governance Board
  last_modified: '2026-04-01T20:00:00Z'
attester:
  runtime: cel
  expression: policy.min_stress_coverage_ratio >= 1.0 && policy.min_stress_coverage_ratio
    <= 3.5
  parameters:
    min_stress_coverage_ratio: 1.29
  attester: k2026-risk-board
tags:
- risk
- underwriting
- dscr
- collateral
- platinum
- ris-002
---

## Platinum Risk Control RIS-002

Official governance specification for control `RIS-002` in the `risk` domain.

### Canonical Parameters

* **Control Code:** `RIS-002`
* **Minimum Stress Coverage Ratio:** 1.29
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Exposure Table Schema](../schemas/credit_exposure_table.md)
* [Underwriting Risk Matrix](./underwriting_matrix.md)
