---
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
---

# Revolving Credit SLA

## Operational Service Terms
- **Credit Drawdown Turnaround SLA:** 4 business hours
- **Disbursement Processing Fee:** 0.50%
- **Parent Product Policy:** Applies to [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).
