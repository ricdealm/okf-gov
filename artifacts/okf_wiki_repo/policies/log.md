# OKF-Gov Domain-Sharded Merkle Temporal Delta Ledger (`policies/log.md`)

> Strictly append-only provenance ledger for this domain shard. Historical records are
> immutable; inline overwrites, truncations, or unauthorized back-dating are prohibited.

### Delta: delta-2026-01-10-0019

```yaml
delta_id: delta-2026-01-10-0019
concept_path: policies/credit_tier_platinum.md
delta_type: upsert
supersedes_delta_id: null
effective_from: '2025-01-10T00:00:00Z'
prev_delta_sha256: '0000000000000000000000000000000000000000000000000000000000000000'
shard_merkle_root: dbea7701832ec3edeb97d70018e6447d8c19fc4237884318de343f2ebb000e24
concept_content_sha256: a98d00ab45a60faf9ea7c32e1ba161c3df396708868ee73f0510854c3e0329c2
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
delta_sha256: 1a884d9d514b66191955af2a08430092fa26f892350a3293f3aa37dbfbe66cfc
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 16802f27aa57c6cf20825c238e8e91588529af65baeb0317951f5cd4439231d75189a1ae0515d601983685f0ec359d5d9751985ff7f84bca2e75ac98d8186305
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
      license: Internal-Canonical
    attester:
      runtime: cel
      expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio
        <= 3.0 && policy.max_credit_limit_usd >= policy.min_credit_limit_usd
      parameters:
        min_liquidity_ratio: 1.25
        min_credit_limit_usd: 250000
        max_credit_limit_usd: 2000000
      executor: cel-python-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: a98d00ab45a60faf9ea7c32e1ba161c3df396708868ee73f0510854c3e0329c2
    last_delta_id: delta-2026-01-10-0019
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
delta_type: upsert
supersedes_delta_id: null
effective_from: '2025-04-01T00:00:00Z'
prev_delta_sha256: 1a884d9d514b66191955af2a08430092fa26f892350a3293f3aa37dbfbe66cfc
shard_merkle_root: 7cbc6123d9ee9bf7317899f8d715a61d29bdc0cc2f1559692f23c5f974ca3830
concept_content_sha256: caf964e414e8c2a5f719df61834f0c8164ab2ab1abcf974099980490781ecd17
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
delta_sha256: bf949d744839f0bc1be9f04a5b3a7aa6be94851bd56d1ffcad17d56d2c15175a
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 8b201f76e12cd2f157c08b85384b1df68c685f4e00b670ce6e0ae3aec9c9091176674c318ef005a2f6d82ee67d21fc0bff2fdc8e8d7a00778a1a00ffc4663605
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
      license: Internal-Canonical
    attester:
      runtime: cel
      expression: policy.max_bridge_term_days > 0 && policy.max_bridge_term_days <=
        120 && policy.min_liquidity_ratio >= 1.0
      parameters:
        max_bridge_term_days: 90
        min_liquidity_ratio: 1.1
      executor: cel-python-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: caf964e414e8c2a5f719df61834f0c8164ab2ab1abcf974099980490781ecd17
    last_delta_id: delta-2025-04-01-0002
  body: '# Legacy Bridge Loan Policy (2025)


    ## Expired Facility Terms

    - **Maximum Bridge Term:** 90 days

    - **Minimum Liquidity Ratio:** 1.10'
```

### Delta: delta-2026-06-15-0042

```yaml
delta_id: delta-2026-06-15-0042
concept_path: policies/credit_tier_platinum.md
delta_type: upsert
supersedes_delta_id: delta-2026-01-10-0019
effective_from: '2026-06-15T10:00:00Z'
prev_delta_sha256: bf949d744839f0bc1be9f04a5b3a7aa6be94851bd56d1ffcad17d56d2c15175a
shard_merkle_root: e5a2575e0124df45e3a1543945280ca8069b5f3a10119aa0c27b9261b669ef9d
concept_content_sha256: ceb198aefb41fde5ac3c6462a8f98036dacef4045aa95393eb19da6c36dbca38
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
delta_sha256: dd9d3a74e92097100f4831eba3f7e641f407363061f6cda16c0065c6f8826d84
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: f74384d6c6bb5eedabc20e0118e3fe4c2da3b7d505421dc8873b8eb5ad9239a3732f464626c7c28c9d3506a9b018ffdcbefa3f0ebe2c4d0c1058f3705ead1304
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
      license: Internal-Canonical
    attester:
      runtime: cel
      expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio
        <= 3.0 && policy.max_credit_limit_usd >= policy.min_credit_limit_usd
      parameters:
        min_liquidity_ratio: 1.35
        min_credit_limit_usd: 250000
        max_credit_limit_usd: 2000000
      executor: cel-python-runner
      attester: did:web:enterprise.example.com#k2026-risk-board
    content_sha256: ceb198aefb41fde5ac3c6462a8f98036dacef4045aa95393eb19da6c36dbca38
    last_delta_id: delta-2026-06-15-0042
  body: '# Platinum Corporate Credit Line Terms


    ## Eligibility & Financial Covenants

    - **Minimum Liquidity Ratio:** 1.35

    - **Revolving Credit Limit:** USD 250,000 to USD 2,000,000

    - **Underwriting Standard:** Governed by [Underwriting Risk Matrix](../risk/underwriting_matrix.md).

    - **Service Level Agreement:** Subject to [Revolving Credit SLA](../products/revolving_credit_sla.md).'
```

