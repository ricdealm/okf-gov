---
type: Enterprise Risk Policy
title: Regional Risk Control RIS-058
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Risk Governance Board
  last_modified: '2026-04-15T20:00:00Z'
attester:
  runtime: cel
  expression: policy.min_stress_coverage_ratio >= 1.0 && policy.min_stress_coverage_ratio
    <= 3.5
  parameters:
    min_stress_coverage_ratio: 2.41
  attester: k2026-risk-board
tags:
- risk
- underwriting
- dscr
- collateral
- regional
- ris-058
---

## Regional Risk Control RIS-058

Official governance specification for control `RIS-058` in the `risk` domain.

### Canonical Parameters

* **Control Code:** `RIS-058`
* **Minimum Stress Coverage Ratio:** 2.41
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Exposure Table Schema](../schemas/credit_exposure_table.md)
* [Syndicated Risk Control RIS-050](./syndicated_risk_control_050.md)
