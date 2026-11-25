---
type: Data Table Schema
title: Strategic Schemas Control SCH-069
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Schemas Governance Board
  last_modified: '2026-04-18T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 43
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- strategic
- sch-069
---

## Strategic Schemas Control SCH-069

Official governance specification for control `SCH-069` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-069`
* **Audit Retention Period:** 43 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Regional Schemas Control SCH-061](./regional_schemas_control_061.md)
