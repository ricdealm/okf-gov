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
  runtime: wasm32-wasi
  parameters:
    primary_key: facility_id
    partition_field: as_of_date
  computation: ./attesters/verify_policy_bounds.wasm
  computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
  executor: wasmtime-hermetic-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 00d885509eb8a043c41a1de765f0496b7e06dbca0550f6a7315620e2d785d6af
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
