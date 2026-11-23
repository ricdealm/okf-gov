# OKF-Gov Domain-Sharded Merkle Temporal Delta Ledger (`products/log.md`)

> Strictly append-only provenance ledger for this domain shard. Historical records are
> immutable; inline overwrites, truncations, or unauthorized back-dating are prohibited.

### Delta: delta-2026-02-01-0004

```yaml
delta_id: delta-2026-02-01-0004
concept_path: products/revolving_credit_sla.md
delta_type: upsert
supersedes_delta_id: null
effective_from: '2026-02-01T08:00:00Z'
prev_delta_sha256: '0000000000000000000000000000000000000000000000000000000000000000'
shard_merkle_root: cd17fcd66aaca51e7b64744dece31cd212ee1865c286240bc732621ab612f87f
concept_content_sha256: ccf0d338522ff0aa5cc1a984b62477c481bbe997d957cfbe7e0b8863dd13ea59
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
delta_sha256: 7f4dd30a481c7045774970e7e73932baf758305373d61090325497104cc9cd8b
signing_key_id: did:web:enterprise.example.com#k2026-auto-attester
ed25519_signature: 72b08b696f8d331c0406bd94fe379c37864bd537a30d2a35e2085d40eb53fd845ac23a7c4b63a2d32517d69ca50cc92a1dc2928ff0567c3fd4aabc84f49c2b02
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
      license: Internal-Canonical
    attester:
      runtime: cel
      expression: policy.turnaround_hours >= 1 && policy.turnaround_hours <= 24 &&
        policy.disbursement_fee_pct >= 0.0 && policy.disbursement_fee_pct <= 2.0
      parameters:
        turnaround_hours: 4
        disbursement_fee_pct: 0.5
      executor: cel-python-runner
      attester: did:web:enterprise.example.com#k2026-auto-attester
    content_sha256: ccf0d338522ff0aa5cc1a984b62477c481bbe997d957cfbe7e0b8863dd13ea59
    last_delta_id: delta-2026-02-01-0004
  body: '# Revolving Credit SLA


    ## Operational Service Terms

    - **Credit Drawdown Turnaround SLA:** 4 business hours

    - **Disbursement Processing Fee:** 0.50%

    - **Parent Product Policy:** Applies to [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).'
```

