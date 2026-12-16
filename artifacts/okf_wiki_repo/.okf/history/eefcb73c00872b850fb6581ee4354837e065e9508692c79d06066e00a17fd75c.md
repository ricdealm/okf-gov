---
type: Enterprise Risk Policy
title: Syndicated Risk Control RIS-050
description: Canonical governance specification for control RIS-050 in the risk domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-13T20:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-13T20:05:00Z'
sources:
- id: board-risk
  resource: urn:okf:governance:risk:ris-050
  title: Risk Governance Board
  author: Risk Governance Board
  last_modified: '2026-04-13T20:00:00Z'
attester:
  runtime: cel
  expression: policy.min_stress_coverage_ratio >= 1.0 && policy.min_stress_coverage_ratio
    <= 3.5
  parameters:
    min_stress_coverage_ratio: 1.85
  attester: k2026-risk-board
tags:
- risk
- underwriting
- dscr
- collateral
- syndicated
- ris-050
---

## Syndicated Risk Control RIS-050

Official governance specification for control `RIS-050` in the `risk` domain.

### Canonical Parameters

* **Control Code:** `RIS-050`
* **Minimum Stress Coverage Ratio:** 1.85
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Exposure Table Schema](../schemas/credit_exposure_table.md)
* [Sovereign Risk Control RIS-042](./sovereign_risk_control_042.md)
