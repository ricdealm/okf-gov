# OKF-Gov Bundle Root Manifest (`root_manifest.md`)

> Periodic global RFC 6962 Merkle reconciliation over all domain-sharded ledgers (`<domain>/log.md`).

```yaml
manifest_id: root-manifest-2026-06-15-0001
generated_at: '2026-06-15T10:05:00Z'
canonical_domain: enterprise.example.com
bundle_merkle_root: e584c9a7e13ea3f9ecd68f50c20151491f8b1e096bdb9b8d53cfe8aaffd62f95
shard_heads:
  policies:
    domain: policies
    head_delta_id: delta-2026-06-15-0042
    head_delta_sha256: dd9d3a74e92097100f4831eba3f7e641f407363061f6cda16c0065c6f8826d84
    shard_merkle_root: e5a2575e0124df45e3a1543945280ca8069b5f3a10119aa0c27b9261b669ef9d
    index_sha256: 1689a8ff9d37fa63f34dd821cab1c5e7f0fd66919444233b73be7e16d3cf92a1
    delta_count: 3
  products:
    domain: products
    head_delta_id: delta-2026-02-01-0004
    head_delta_sha256: 7f4dd30a481c7045774970e7e73932baf758305373d61090325497104cc9cd8b
    shard_merkle_root: cd17fcd66aaca51e7b64744dece31cd212ee1865c286240bc732621ab612f87f
    index_sha256: ecbe2f07225ade433876a86f36e641a9da1747c04dadb659ece9dbde026e1714
    delta_count: 1
  risk:
    domain: risk
    head_delta_id: delta-2026-01-15-0003
    head_delta_sha256: c85d50bf52298921f45f98a9d59ac90ed57efc1359da771309421ac30372782a
    shard_merkle_root: ca178eeea922c15a6c0517231cfcce29de22389af115c64bae1243fc3938800e
    index_sha256: 315eda3fe4e60b5cca8287a5760979ec234e444a0b8ba4be9290b2af998449f7
    delta_count: 1
  schemas:
    domain: schemas
    head_delta_id: delta-2026-03-10-0041
    head_delta_sha256: 168811f12f53c9588e27226d93b799b92a3aeb1e4d4d6ec7fb9b2b5b61c4b34d
    shard_merkle_root: 813bb4ed176416ca35e33b6027dbdc5e0ffe457d70aebe5c73f363eeeebf594c
    index_sha256: 26a8b971de0ab2fb98250b15c746961b15df56daf30bf01cc5dc7fe795510634
    delta_count: 1
external_anchor: null
manifest_sha256: 1f88188e87e119601d892d70e84ea5ce2dbc6cb2147f3266a89b8bf3481e3087
signing_key_id: did:web:enterprise.example.com#k2026-risk-board
ed25519_signature: 5544e437cf13fba3d4ca47534856fea3e0a9d1412bfb18c2ff957dc8ee58a40ce619d0ca1a2237735732fbfb2dd8659562c0d05a5e8cab64c1f47d7b49281603
```
