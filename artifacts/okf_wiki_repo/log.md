# OKF-Gov Merkle Temporal Delta Ledger (`log.md`)

> Strictly append-only provenance ledger. Historical records are immutable;
> inline overwrites or truncations are prohibited.

### Delta: delta-2025-01-10-0001

```yaml
delta_id: delta-2025-01-10-0001
concept_path: policies/credit_tier_platinum.md
effective_from: '2025-01-10T00:00:00Z'
effective_until: null
prev_delta_sha256: '0000000000000000000000000000000000000000000000000000000000000000'
bundle_merkle_root: 64075426c88da26d7b08b5b21a7493bd1e45cf98268dd018b718c69aedb4d04f
concept_content_sha256: 8d7c800ccce8c6f0c137228a1a7a5d2676d02a4fcaf47d3882b19a274d14cb46
epistemic_status: asserted
governance_tier: TIER_B_STEWARD
workflow_state: OBSERVED
author: Corporate Credit Policy Board
proposed_by: ingestion-skill-v1.0
approved_by: risk-governance-committee@enterprise.example.com
rationale: Initial Platinum Corporate Credit Line policy establishing minimum liquidity
  ratio 1.25
diff:
- field: body.eligibility.min_liquidity_ratio
  old_value: null
  new_value: 1.25
delta_sha256: 6607978f76cff0e5681e5d7c0dba3dc897c132f7729500ff7721e61a15c41d95
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 1b2a1679afac2ce1f2822041b0270cc6e44351aae0b6971b19a8da812015293d19a477b48561e3e49e0b9675ad1fcca4d32969015defae0fbd26e5511badd900
concept_snapshot:
  frontmatter:
    type: Enterprise Product Policy
    title: Platinum Corporate Credit Line Terms
    resource: https://enterprise.example.com/catalog/policies/credit_tier_platinum
    canonical_domain: enterprise.example.com
    tags:
    - credit
    - platinum
    - underwriting
    - corporate-terms
    epistemic_status: asserted
    status: active
    generated: ingestion-skill-v1.0
    verified: risk-governance-committee@enterprise.example.com
    stale_after: '2026-12-31T00:00:00Z'
    sources:
    - author: Corporate Credit Policy Board
      last_modified: '2025-01-10T00:00:00Z'
      usage_count: 980
      license: Internal-Canonical
    attester:
      runtime: python3.11
      parameters:
        min_liquidity_ratio: 1.25
        min_credit_usd: 250000
        max_credit_usd: 2000000
      computation: ./attesters/verify_policy_bounds.py
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 8d7c800ccce8c6f0c137228a1a7a5d2676d02a4fcaf47d3882b19a274d14cb46
    last_delta_id: delta-2025-01-10-0001
  body: '# Platinum Corporate Credit Line Terms


    ## Eligibility & Financial Covenants

    - **Minimum Liquidity Ratio:** 1.25

    - **Revolving Credit Limit:** USD 250,000 to USD 2,000,000

    - **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).

    - **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).'
```

### Delta: delta-2025-04-01-0002

```yaml
delta_id: delta-2025-04-01-0002
concept_path: policies/legacy_bridge_loan.md
effective_from: '2025-04-01T00:00:00Z'
effective_until: null
prev_delta_sha256: 6607978f76cff0e5681e5d7c0dba3dc897c132f7729500ff7721e61a15c41d95
bundle_merkle_root: 9fcbd97c230710b857616df42249657d643245209b3724a82022c41ace4707a1
concept_content_sha256: 498eacdcf451960f07dc8ce52746f6ca1fd9a5e920ebabd63c22c476d443a8d8
epistemic_status: asserted
governance_tier: TIER_B_STEWARD
workflow_state: OBSERVED
author: Corporate Credit Policy Board
proposed_by: ingestion-skill-v1.0
approved_by: risk-governance-committee@enterprise.example.com
rationale: Published legacy bridge loan policy with 2026-03-01 expiration boundary
diff:
- field: body.eligibility.max_bridge_term_days
  old_value: null
  new_value: 90
delta_sha256: 9ab9807512f2c81d051e7f7bf96de0e7679bcc65c3ce227557b9044a20d31ea3
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: df65f813388f11d6c2bdad8c689dce8973e764f8368129756b17b70c3175918fac5bf975f31ede57d587ad3e31ba0e3e0d8166587868da28a3ee86cda8608f0a
concept_snapshot:
  frontmatter:
    type: Enterprise Product Policy
    title: Legacy Bridge Loan Policy (2025)
    resource: https://enterprise.example.com/catalog/policies/legacy_bridge_loan
    canonical_domain: enterprise.example.com
    tags:
    - credit
    - bridge-loan
    - legacy
    epistemic_status: asserted
    status: active
    generated: ingestion-skill-v1.0
    verified: risk-governance-committee@enterprise.example.com
    stale_after: '2026-03-01T00:00:00Z'
    sources:
    - author: Corporate Credit Policy Board
      last_modified: '2025-04-01T00:00:00Z'
      usage_count: 120
      license: Internal-Canonical
    attester:
      runtime: python3.11
      parameters:
        max_bridge_term_days: 90
        min_liquidity_ratio: 1.1
      computation: ./attesters/verify_policy_bounds.py
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 498eacdcf451960f07dc8ce52746f6ca1fd9a5e920ebabd63c22c476d443a8d8
    last_delta_id: delta-2025-04-01-0002
  body: '# Legacy Bridge Loan Policy (2025)


    ## Expired Facility Terms

    - **Maximum Bridge Term:** 90 days

    - **Minimum Liquidity Ratio:** 1.10'
```

### Delta: delta-2026-01-15-0003

```yaml
delta_id: delta-2026-01-15-0003
concept_path: risk/underwriting_matrix.md
effective_from: '2026-01-15T09:00:00Z'
effective_until: null
prev_delta_sha256: 9ab9807512f2c81d051e7f7bf96de0e7679bcc65c3ce227557b9044a20d31ea3
bundle_merkle_root: 345eaae6d5de4d9f88d061ed29ff36c65805dbbf6749371b7a09ab4a61d45e1e
concept_content_sha256: 940ae7fdcc5a0740cbabc90013c102bfb9d518d1778572b54a1560602bf29442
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
delta_sha256: decbde5c7bac5ab5dec01599c8e00e2c159868cd8a1934983f1111cf7cbdad11
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 085c8ffffeede7ca7cd3addeb0716bdc993bc5cf1975082ebaf7b44bf9fe06bf5b0f4fb1b8806b496d73b3225871b05ec6385177718f8ddac18641a31a59c809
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
      usage_count: 875
      license: Internal-Canonical
    attester:
      runtime: python3.11
      parameters:
        min_dscr: 1.5
        collateral_coverage_pct: 110
      computation: ./attesters/verify_policy_bounds.py
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 940ae7fdcc5a0740cbabc90013c102bfb9d518d1778572b54a1560602bf29442
    last_delta_id: delta-2026-01-15-0003
  body: '# Underwriting Risk Matrix


    ## Corporate Risk Thresholds

    - **Minimum Debt-Service Coverage Ratio (DSCR):** 1.50

    - **Collateral Coverage Requirement:** 110% of drawn facility

    - **Exposure Ledger Table:** Persisted in [Credit Exposure Table Schema](../schemas/credit_exposure_table.md).

    - **Applicable Policy:** Supports [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).'
```

### Delta: delta-2026-02-01-0004

```yaml
delta_id: delta-2026-02-01-0004
concept_path: products/revolving_credit_sla.md
effective_from: '2026-02-01T08:00:00Z'
effective_until: null
prev_delta_sha256: decbde5c7bac5ab5dec01599c8e00e2c159868cd8a1934983f1111cf7cbdad11
bundle_merkle_root: 70c9a6cb135623175ca643bde30d20d5649504e92654e1c796c7f7c23f8c4527
concept_content_sha256: bbd8983b30e54c06c17ebcb1177cc89debde8a9fb5345667762a5d232db9f22f
epistemic_status: asserted
governance_tier: TIER_A_AUTO
workflow_state: OBSERVED
author: Commercial Operations
proposed_by: ingestion-skill-v1.2
approved_by: auto-policy-attester
rationale: Registered Revolving Credit SLA turnaround and fee parameters
diff:
- field: body.sla.turnaround_hours
  old_value: null
  new_value: 4
delta_sha256: f9a0e88f39c3559c9c9090db413a0e13be89f66130b9c7e0397faf1a3e98bf0c
signing_key_id: did:web:enterprise.example.com#k2026-auto-attester
ed25519_signature: 95ebd8617758d4c9796972dcd22e972c287945423b3ea765befc6e76c6b23e9e951602f46535fcb807809a19de63288e6d522f51c002853cb1b4e8f519ae6e0e
concept_snapshot:
  frontmatter:
    type: Enterprise Service Level Agreement
    title: Revolving Credit SLA
    resource: https://enterprise.example.com/catalog/products/revolving_credit_sla
    canonical_domain: enterprise.example.com
    tags:
    - product
    - sla
    - disbursement
    - credit
    epistemic_status: asserted
    status: active
    generated: ingestion-skill-v1.2
    verified: auto-policy-attester
    stale_after: '2027-01-01T00:00:00Z'
    sources:
    - author: Commercial Operations
      last_modified: '2026-02-01T08:00:00Z'
      usage_count: 640
      license: Internal-Canonical
    attester:
      runtime: python3.11
      parameters:
        turnaround_hours: 4
        disbursement_fee_pct: 0.5
      computation: ./attesters/verify_policy_bounds.py
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-auto-attester
    content_sha256: bbd8983b30e54c06c17ebcb1177cc89debde8a9fb5345667762a5d232db9f22f
    last_delta_id: delta-2026-02-01-0004
  body: '# Revolving Credit SLA


    ## Operational Service Terms

    - **Credit Drawdown Turnaround SLA:** 4 business hours

    - **Disbursement Processing Fee:** 0.50%

    - **Parent Product Policy:** Applies to [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).'
```

### Delta: delta-2026-03-10-0041

```yaml
delta_id: delta-2026-03-10-0041
concept_path: schemas/credit_exposure_table.md
effective_from: '2026-03-10T12:00:00Z'
effective_until: null
prev_delta_sha256: f9a0e88f39c3559c9c9090db413a0e13be89f66130b9c7e0397faf1a3e98bf0c
bundle_merkle_root: 340d3f8ecc2d3395287a3323c712e78f12aaf9edc3907e79a330625aa62c82ce
concept_content_sha256: 6146a61f449e52fc79600c3b4146f7a67918b2f466a21fd043778eee6e40ea76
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
delta_sha256: 0be55e3b65cb2f6a504dfa2f7b711939b47a16511f6167759d98b96355a4c45a
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: b996b76ce29622764a101e54691132b3af92a38f937d0a964b2105d0b64143bbf88e067a18b1ba23cb9d85389551a0ca647b1c0a87b6720f1c2dd9b88690b301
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
      usage_count: 510
      license: Internal-Canonical
    attester:
      runtime: python3.11
      parameters:
        primary_key: facility_id
        partition_field: as_of_date
      computation: ./attesters/verify_policy_bounds.py
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 6146a61f449e52fc79600c3b4146f7a67918b2f466a21fd043778eee6e40ea76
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

### Delta: delta-2026-06-15-0042

```yaml
delta_id: delta-2026-06-15-0042
concept_path: policies/credit_tier_platinum.md
effective_from: '2026-06-15T10:00:00Z'
effective_until: null
prev_delta_sha256: 0be55e3b65cb2f6a504dfa2f7b711939b47a16511f6167759d98b96355a4c45a
bundle_merkle_root: a4a338dd6f80cd34f42df5974cad4ebb13703fa9eb1afee0dd754fc131f4c815
concept_content_sha256: 3b61f64b74f33a4190e76e59b385997bb76aa2d4cdbfa2cdc23a6138002c4833
epistemic_status: asserted
governance_tier: TIER_B_STEWARD
workflow_state: OBSERVED
author: Corporate Credit Policy Board
proposed_by: ingestion-skill-v1.2
approved_by: risk-governance-committee@enterprise.example.com
rationale: Board resolution updating minimum liquidity ratio from 1.25 to 1.35
diff:
- field: body.eligibility.min_liquidity_ratio
  old_value: 1.25
  new_value: 1.35
delta_sha256: 72c3ea328c101486716c5d0ae27bf4a3bf80f03c5ea8a87ff69157a99e9a1ead
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 331ffb6c642aadfd6bc66e4748e7d90779ec0b17dd57580f3ac795ef954e3a4cd63b22e349ef0ac9022950f5f568c619aba2349f6aa8107f2259245920c6680b
concept_snapshot:
  frontmatter:
    type: Enterprise Product Policy
    title: Platinum Corporate Credit Line Terms
    resource: https://enterprise.example.com/catalog/policies/credit_tier_platinum
    canonical_domain: enterprise.example.com
    tags:
    - credit
    - platinum
    - underwriting
    - corporate-terms
    epistemic_status: asserted
    status: active
    generated: ingestion-skill-v1.2
    verified: risk-governance-committee@enterprise.example.com
    stale_after: '2027-01-01T00:00:00Z'
    sources:
    - author: Corporate Credit Policy Board
      last_modified: '2026-06-15T10:00:00Z'
      usage_count: 1420
      license: Internal-Canonical
    attester:
      runtime: python3.11
      parameters:
        min_liquidity_ratio: 1.35
        min_credit_usd: 250000
        max_credit_usd: 2000000
      computation: ./attesters/verify_policy_bounds.py
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 3b61f64b74f33a4190e76e59b385997bb76aa2d4cdbfa2cdc23a6138002c4833
    last_delta_id: delta-2026-06-15-0042
  body: '# Platinum Corporate Credit Line Terms


    ## Eligibility & Financial Covenants

    - **Minimum Liquidity Ratio:** 1.35

    - **Revolving Credit Limit:** USD 250,000 to USD 2,000,000

    - **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).

    - **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).'
```

