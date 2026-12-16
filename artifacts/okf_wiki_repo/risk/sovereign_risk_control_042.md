---
type: Enterprise Risk Policy
title: Sovereign Risk Control RIS-042
description: Canonical governance specification for control RIS-042 in the risk domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-11T20:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-11T20:05:00Z'
sources:
- id: board-risk
  resource: urn:okf:governance:risk:ris-042
  title: Risk Governance Board
  author: Risk Governance Board
  last_modified: '2026-04-11T20:00:00Z'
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
- sovereign
- ris-042
---

## Sovereign Risk Control RIS-042

Official governance specification for control `RIS-042` in the `risk` domain.

### Canonical Parameters

* **Control Code:** `RIS-042`
* **Minimum Stress Coverage Ratio:** 1.29
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Exposure Table Schema](../schemas/credit_exposure_table.md)
* [Treasury Risk Control RIS-034](./treasury_risk_control_034.md)
