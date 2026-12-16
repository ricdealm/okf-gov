---
type: Data Table Schema
title: Institutional Schemas Control SCH-021
description: Canonical governance specification for control SCH-021 in the schemas
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-06T14:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-06T14:05:00Z'
sources:
- id: board-schemas
  resource: urn:okf:governance:schemas:sch-021
  title: Schemas Governance Board
  author: Schemas Governance Board
  last_modified: '2026-04-06T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 55
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- institutional
- sch-021
---

## Institutional Schemas Control SCH-021

Official governance specification for control `SCH-021` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-021`
* **Audit Retention Period:** 55 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Enterprise Schemas Control SCH-013](./enterprise_schemas_control_013.md)
