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
bundle_merkle_root: ecef46f91e8e989145dbcc19ad84ce1e0854bbcf46575efc20239c7d944635d9
concept_content_sha256: 3bf846ee3f17875c6455655522f2802234b13be91a051c05dee434538e52d6f7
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
delta_sha256: 711657cde8e385877e3e083cb9011feeafa1ecaa693fe4ebb85a93a5ffec9b75
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 4bb74405bcca8411f2255baa17c31e00db17d222c8df529c87880b7b8b8d9d948d55edf05062c26215f60899c350c613f742658ac595725992788b62ced9a505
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
      runtime: wasm32-wasi
      parameters:
        min_liquidity_ratio: 1.25
        min_credit_usd: 250000
        max_credit_usd: 2000000
      computation: ./attesters/verify_policy_bounds.wasm
      computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
      executor: wasmtime-hermetic-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 3bf846ee3f17875c6455655522f2802234b13be91a051c05dee434538e52d6f7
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
prev_delta_sha256: 711657cde8e385877e3e083cb9011feeafa1ecaa693fe4ebb85a93a5ffec9b75
bundle_merkle_root: b19acf972c3563723e7cd701fdb494a4e139a04e92d9e718d7224ec4828501c4
concept_content_sha256: 49e0d2b4241299fd36970b02642c880f4dc0611c64e51b3d4e184399e66cbc74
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
delta_sha256: 4ad7eadb91fa17fc3b42fd4b2f89076a492006f7f4885dfefcad489b0bf04198
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 65978ad59fb1b39992f228f50a2d94358a46f48d90aacb6f2d3ef71e6343b47b07d6096e1da2bbc058ea81b90049190d3285d98df2efd4caf86a8f4f7f774a01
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
      runtime: wasm32-wasi
      parameters:
        max_bridge_term_days: 90
        min_liquidity_ratio: 1.1
      computation: ./attesters/verify_policy_bounds.wasm
      computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
      executor: wasmtime-hermetic-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 49e0d2b4241299fd36970b02642c880f4dc0611c64e51b3d4e184399e66cbc74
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
prev_delta_sha256: 4ad7eadb91fa17fc3b42fd4b2f89076a492006f7f4885dfefcad489b0bf04198
bundle_merkle_root: 829e797b47b6565a80fc42036c5dec6b2b68f873153144bde3a516fd3de42daf
concept_content_sha256: b379ee85ee3aec54798cab22712d49676c33b1ebfa21d955a94eeb16176dcc54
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
delta_sha256: 4eba4003bfa2ac8072327fa8a17151ed47fd160689ed705cd40d1cfcf12213f9
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 751330bc7b947b268b1d614e513b175d3008162853c12e760ce01482b573a41cce5681cf050d7faa845fcaedac754fd740fdfe6b576c10719d8e534a21921602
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
      runtime: wasm32-wasi
      parameters:
        min_dscr: 1.5
        collateral_coverage_pct: 110
      computation: ./attesters/verify_policy_bounds.wasm
      computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
      executor: wasmtime-hermetic-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: b379ee85ee3aec54798cab22712d49676c33b1ebfa21d955a94eeb16176dcc54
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
prev_delta_sha256: 4eba4003bfa2ac8072327fa8a17151ed47fd160689ed705cd40d1cfcf12213f9
bundle_merkle_root: 785500d09c7f300807e8be93953bdec37f58fae888e339937a1871f5f0030e31
concept_content_sha256: 38d1536a3236a3efa89ad92360370ec5e18f3e47910e79586cf6131286d68d69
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
delta_sha256: fb3f4fd75fc7b8670a24d0399e64cb3758a4167e179b690424d3bb48bb76c48b
signing_key_id: did:web:enterprise.example.com#k2026-auto-attester
ed25519_signature: fa291fc50c0ee4c7aa78cc351e0e7951a4871a8b553cdc5b0b30598ea5ec192885b6df9465c1b81a6dda15802ad43f43ee5228baa784da8333561fac0b90510a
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
      runtime: wasm32-wasi
      parameters:
        turnaround_hours: 4
        disbursement_fee_pct: 0.5
      computation: ./attesters/verify_policy_bounds.wasm
      computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
      executor: wasmtime-hermetic-runner
      attester: did:web:enterprise.example.com#k2026-auto-attester
    content_sha256: 38d1536a3236a3efa89ad92360370ec5e18f3e47910e79586cf6131286d68d69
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
prev_delta_sha256: fb3f4fd75fc7b8670a24d0399e64cb3758a4167e179b690424d3bb48bb76c48b
bundle_merkle_root: 32921fecaa2b372a24b95c7534b0e04951adc1677d3163017f50864247551e83
concept_content_sha256: 00d885509eb8a043c41a1de765f0496b7e06dbca0550f6a7315620e2d785d6af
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
delta_sha256: 67d065fbda69edd47218e40a7dc80ef3b810d12e8e93eafe3746003af4d30f90
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: a633ffd135b354506534b3864ef1f6f0ffa98568198ba6569678473c6e6ec2b4abdedd704e7174f81a3ea35eebc111ccb3b5582d87764bb52dcb027c01ca800f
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
prev_delta_sha256: 67d065fbda69edd47218e40a7dc80ef3b810d12e8e93eafe3746003af4d30f90
bundle_merkle_root: bf82a7450a9f46712891139a473d72f1e574c46210331f65b3949a087613f8b4
concept_content_sha256: 3b3114966fefe0fe7bfa3a011ec739a281eea1f64f98e150e9d9090c28808265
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
delta_sha256: 5cf64d2905501c35d1232b4c02855ef0ffbe5dc36778fd5d9879d61b12753b6a
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 6fe64b35c269c64d1492e340fe933e7c61fba0c2d88e5e68dc16bd887cf7a5c979933e078353969540d1496ba3f1ae85876644e900db290798bf1693cd22b20d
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
      runtime: wasm32-wasi
      parameters:
        min_liquidity_ratio: 1.35
        min_credit_usd: 250000
        max_credit_usd: 2000000
      computation: ./attesters/verify_policy_bounds.wasm
      computation_sha256: 5a98d2c2c6401cec04c322e1e5fd63beaaabd26d08083feac658ea4949e01ca1
      executor: wasmtime-hermetic-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 3b3114966fefe0fe7bfa3a011ec739a281eea1f64f98e150e9d9090c28808265
    last_delta_id: delta-2026-06-15-0042
  body: '# Platinum Corporate Credit Line Terms


    ## Eligibility & Financial Covenants

    - **Minimum Liquidity Ratio:** 1.35

    - **Revolving Credit Limit:** USD 250,000 to USD 2,000,000

    - **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).

    - **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).'
```

