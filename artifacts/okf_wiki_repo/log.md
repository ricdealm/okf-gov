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
bundle_merkle_root: 32016ccbd27f7d1fdb4ebdedb7224b64c9360ead13d242a698f6812b2c055375
concept_content_sha256: a2a0b442d7ea5b0ce6051af465f4124178516cac8d8d09a997b2fa829c6110be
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
delta_sha256: 27278435d0c618b51b00cb9b432c8685b73b577233cc3fef26ef74d0353ecc0a
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 33e873cc6bae8a6d2dd8033a1b8bf3ae8fdfbdd72031d14215831a77347c4c9f0b379303e77512e9ecc164ab11fed796ab967b6423dae0c64884dca59e689509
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
      computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: a2a0b442d7ea5b0ce6051af465f4124178516cac8d8d09a997b2fa829c6110be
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
prev_delta_sha256: 27278435d0c618b51b00cb9b432c8685b73b577233cc3fef26ef74d0353ecc0a
bundle_merkle_root: 6cb02c0f433a6d5796eb448e42bda78714a1139d10edf0e814c9fc20f061ce75
concept_content_sha256: 9614447f58874549783b9827773f93fda165b0571a1d5056250f655ce741ac67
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
delta_sha256: 91bc299284b69103cb571915bf9b6cc3e12aac2dfbd7274aebd343754789c8d1
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 499e2838b918e21a5f98d440781e0a6fe5c4857258e31ec927abc2444969f616178418903b82bcc39aeb0d59d6fb89b03bc38ad82c730774f2e76dd73bd8940a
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
      computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 9614447f58874549783b9827773f93fda165b0571a1d5056250f655ce741ac67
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
prev_delta_sha256: 91bc299284b69103cb571915bf9b6cc3e12aac2dfbd7274aebd343754789c8d1
bundle_merkle_root: 5a7509641bd3f587efdf1596637c04fea82f0b5b224cc7a74686fe493366d10f
concept_content_sha256: 63f4cfb265433d865708dd269a90501cf41bb09a28456d55b579e3d173c1bbd6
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
delta_sha256: 27141d0f69cdfc0cdb964292aa0cfe2b4f6e67b68b637ede430831b937f87fde
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 35d006e5b6def2f968a2dd1d06cc3acb46e21eaf652337592f79c7e56254f51c1cb7732dc00ed008da93c5d91536029c56271d75b6082de3eaa06c8e81f0340b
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
      computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 63f4cfb265433d865708dd269a90501cf41bb09a28456d55b579e3d173c1bbd6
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
prev_delta_sha256: 27141d0f69cdfc0cdb964292aa0cfe2b4f6e67b68b637ede430831b937f87fde
bundle_merkle_root: dfd9961949343ac84e05ae3da692714decf73795ae41bdafc69ddc04f5e7a178
concept_content_sha256: 00b3a40174409a7ef90af4ed9d3b504559d17fa13473cd98fc5df36796f86024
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
delta_sha256: f18cf7888593021a26999a909ffb4f57c86b49cb0b31e6f38ebc435b9c326ff3
signing_key_id: did:web:enterprise.example.com#k2026-auto-attester
ed25519_signature: 0a0c58c615a82982509b7b477bd14f93f20de512b11084b77a3025053040471e5782d1ba4016fba57c1cdd0ae76e7462fe3d9d4d80634d4e1540a49ccbc64207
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
      computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-auto-attester
    content_sha256: 00b3a40174409a7ef90af4ed9d3b504559d17fa13473cd98fc5df36796f86024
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
prev_delta_sha256: f18cf7888593021a26999a909ffb4f57c86b49cb0b31e6f38ebc435b9c326ff3
bundle_merkle_root: 73d43f0d558a9854b9b1f47f9223435d49f9b2f0880898e4be2c9d8a80500c10
concept_content_sha256: 30ee39364cbb5c1abf29b0117233ebb04949689658d9ef8ae40739ceb103c855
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
delta_sha256: 471d303afa9c8df6aa4e87136fd8d218b6ca6e785a2f7157f2e861a2e4d7aed1
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: ebaebab9dc2537df92c1a2d75a62ad33719f664a2b1825329a8c95167754ef85494564e2e61cb2fb88e57f2fdef42932c22f799e617d430a27cd974740b62908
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
      computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 30ee39364cbb5c1abf29b0117233ebb04949689658d9ef8ae40739ceb103c855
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
prev_delta_sha256: 471d303afa9c8df6aa4e87136fd8d218b6ca6e785a2f7157f2e861a2e4d7aed1
bundle_merkle_root: ef6f835cf0c99f3f2cfc3de668f2a4fabfea272a6b16d4c2375b516e3ea29a21
concept_content_sha256: 6e36a38cbc46f95ee9732d56b202a9f7ad57608a6fba8f0d92f1c99757d22e5a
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
delta_sha256: 5a9ce560a2b0175b2bbc5339696e7b945b36f18bfa19d150e81045be12b4c160
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 48e6e08445f6e064aed995622c40f3b4ba148dddc7027b05e5194e6d3dc5d075da047744e5cc74e9b7ba666a6897c6701bfa8850e09b6307ad7b36500b77050a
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
      computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
      executor: ci-governance-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: 6e36a38cbc46f95ee9732d56b202a9f7ad57608a6fba8f0d92f1c99757d22e5a
    last_delta_id: delta-2026-06-15-0042
  body: '# Platinum Corporate Credit Line Terms


    ## Eligibility & Financial Covenants

    - **Minimum Liquidity Ratio:** 1.35

    - **Revolving Credit Limit:** USD 250,000 to USD 2,000,000

    - **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).

    - **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).'
```

