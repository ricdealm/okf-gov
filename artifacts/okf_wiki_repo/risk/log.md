# OKF-Gov Domain-Sharded Merkle Temporal Delta Ledger (`risk/log.md`)

> Strictly append-only provenance ledger for this domain shard. Historical records are
> immutable; inline overwrites, truncations, or unauthorized back-dating are prohibited.

### Delta: delta-2026-01-15-0003

```yaml
delta_id: delta-2026-01-15-0003
concept_path: risk/underwriting_matrix.md
delta_type: upsert
supersedes_delta_id: null
effective_from: '2026-01-15T09:00:00Z'
prev_delta_sha256: '0000000000000000000000000000000000000000000000000000000000000000'
shard_merkle_root: ca178eeea922c15a6c0517231cfcce29de22389af115c64bae1243fc3938800e
concept_content_sha256: 19f0ddc1195d77cb58355ef6c9bca0ef232ca7890166973bd9d287f03e5674df
epistemic_status: asserted
governance_tier: TIER_B_STEWARD
workflow_state: OBSERVED
author: Enterprise Risk Committee
proposed_by: ingestion-skill-v1.2
approved_by: risk-governance-committee@enterprise.example.com
rationale: Registered underwriting risk matrix with DSCR >= 1.50 and 110% collateral
  rules
diff:
- field: body.thresholds.min_dscr
  old_value: null
  new_value: 1.5
delta_sha256: c85d50bf52298921f45f98a9d59ac90ed57efc1359da771309421ac30372782a
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: a19092dd0fbd9ab69716eedc38bff5058ea9df5c8224bc0cf09c75a206eea88e6f5e82962f9b1808fc3374392b405a957dcbe971c04737cf78416ba3ec7c0a05
concept_snapshot:
  frontmatter:
    type: Enterprise Risk Policy
    title: Underwriting Risk Matrix
    resource: https://enterprise.example.com/catalog/risk/underwriting_matrix
    canonical_domain: enterprise.example.com
    tags:
    - risk
    - underwriting
    - dscr
    - collateral
    epistemic_status: asserted
    status: active
    generated: ingestion-skill-v1.2
    verified: risk-governance-committee@enterprise.example.com
    stale_after: '2027-01-01T00:00:00Z'
    sources:
    - author: Enterprise Risk Committee
      last_modified: '2026-01-15T09:00:00Z'
      license: Internal-Canonical
    attester:
      runtime: wasm32-wasi
      parameters:
        min_dscr: 1.5
        collateral_coverage_pct: 110
      computation: ./attesters/verify_policy_bounds.wasm
      computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
      executor: wasmtime-hermetic-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 19f0ddc1195d77cb58355ef6c9bca0ef232ca7890166973bd9d287f03e5674df
    last_delta_id: delta-2026-01-15-0003
  body: '# Underwriting Risk Matrix


    ## Corporate Risk Thresholds

    - **Minimum Debt-Service Coverage Ratio (DSCR):** 1.50

    - **Collateral Coverage Requirement:** 110% of drawn facility

    - **Exposure Ledger Table:** Persisted in [Credit Exposure Table Schema](../schemas/credit_exposure_table.md).

    - **Applicable Policy:** Supports [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).'
```

