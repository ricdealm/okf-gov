# OKF-Gov Domain-Sharded Merkle Temporal Delta Ledger (`schemas/log.md`)

> Strictly append-only provenance ledger for this domain shard. Historical records are
> immutable; inline overwrites, truncations, or unauthorized back-dating are prohibited.

### Delta: delta-2026-03-10-0041

```yaml
delta_id: delta-2026-03-10-0041
concept_path: schemas/credit_exposure_table.md
delta_type: upsert
supersedes_delta_id: null
effective_from: '2026-03-10T12:00:00Z'
prev_delta_sha256: '0000000000000000000000000000000000000000000000000000000000000000'
shard_merkle_root: 813bb4ed176416ca35e33b6027dbdc5e0ffe457d70aebe5c73f363eeeebf594c
concept_content_sha256: 8f95d2e9145ff29102627c3474371755064a8baea83a893819377640d9a0113e
epistemic_status: asserted
governance_tier: TIER_B_STEWARD
workflow_state: OBSERVED
author: Data Governance Team
proposed_by: ingestion-skill-v1.2
approved_by: risk-governance-committee@enterprise.example.com
rationale: Added Dataplex credit_exposure_v2 table schema with custom producer metadata
diff:
- field: body.schema.table_fqn
  old_value: null
  new_value: enterprise_dw.risk.credit_exposure_v2
delta_sha256: 168811f12f53c9588e27226d93b799b92a3aeb1e4d4d6ec7fb9b2b5b61c4b34d
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 6739da326293ae704b53f98a07fb1e42efdc275307d22e5a370d2e63ef3f24b8cdadb181bb2266c0dcadc2f3afe365bfe314c8ae7cb30c49394c53c261d1de03
concept_snapshot:
  frontmatter:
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
      license: Internal-Canonical
    attester:
      runtime: cel
      expression: policy.primary_key == 'facility_id' && policy.partition_field ==
        'as_of_date'
      parameters:
        primary_key: facility_id
        partition_field: as_of_date
      executor: cel-python-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 8f95d2e9145ff29102627c3474371755064a8baea83a893819377640d9a0113e
    last_delta_id: delta-2026-03-10-0041
    x_dataplex_custom:
      catalog_project: okf-prod-catalog
      retention_days: 2555
  body: '# Credit Exposure Table Schema


    ## Table Columns & Join Keys

    - **Table FQN:** `enterprise_dw.risk.credit_exposure_v2`

    - **Primary Key:** `facility_id` (STRING)

    - **Liquidity Metric Column:** `reported_liquidity_ratio` (NUMERIC)

    - **Risk Linkage:** Joined with [Underwriting Risk Matrix](../risk/underwriting_matrix.md).'
```

