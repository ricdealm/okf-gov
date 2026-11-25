---
type: Data Table Schema
title: Sovereign Schemas Control SCH-045
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Schemas Governance Board
  last_modified: '2026-04-12T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 139
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- sovereign
- sch-045
---

## Sovereign Schemas Control SCH-045

Official governance specification for control `SCH-045` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-045`
* **Audit Retention Period:** 139 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Treasury Schemas Control SCH-037](./treasury_schemas_control_037.md)
