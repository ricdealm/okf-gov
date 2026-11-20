---
type: Data Table Schema
title: Credit Exposure Table Schema
resource: https://enterprise.example.com/catalog/schemas/credit_exposure_table
canonical_domain: enterprise.example.com
tags:
- schema
- bigquery
- dataplex
- credit-exposure
epistemic_status: asserted
status: active
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
stale_after: '2027-06-01T00:00:00Z'
sources:
- author: Data Governance Team
  last_modified: '2026-03-10T12:00:00Z'
  usage_count: 510
  license: Internal-Canonical
attester:
  runtime: python3.11
  parameters:
    primary_key: facility_id
    partition_field: as_of_date
  computation: ./attesters/verify_policy_bounds.py
  computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
  executor: ci-governance-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 30ee39364cbb5c1abf29b0117233ebb04949689658d9ef8ae40739ceb103c855
last_delta_id: delta-2026-03-10-0041
x_dataplex_custom:
  catalog_project: okf-prod-catalog
  retention_days: 2555
---

# Credit Exposure Table Schema

## Table Columns & Join Keys
- **Table FQN:** `enterprise_dw.risk.credit_exposure_v2`
- **Primary Key:** `facility_id` (STRING)
- **Liquidity Metric Column:** `reported_liquidity_ratio` (NUMERIC)
- **Risk Linkage:** Joined with [Underwriting Risk Matrix](../risk/underwriting_matrix.md).
