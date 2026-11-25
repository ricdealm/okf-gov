---
type: Data Table Schema
title: Regional Schemas Control SCH-061
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Schemas Governance Board
  last_modified: '2026-04-16T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 135
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- regional
- sch-061
---

## Regional Schemas Control SCH-061

Official governance specification for control `SCH-061` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-061`
* **Audit Retention Period:** 135 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Syndicated Schemas Control SCH-053](./syndicated_schemas_control_053.md)
