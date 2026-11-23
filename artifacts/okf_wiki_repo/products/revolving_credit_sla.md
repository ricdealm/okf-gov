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
  license: Internal-Canonical
attester:
  runtime: cel
  expression: policy.turnaround_hours >= 1 && policy.turnaround_hours <= 24 && policy.disbursement_fee_pct
    >= 0.0 && policy.disbursement_fee_pct <= 2.0
  parameters:
    turnaround_hours: 4
    disbursement_fee_pct: 0.5
  executor: cel-python-runner
  attester: did:web:enterprise.example.com#k2026-auto-attester
content_sha256: ccf0d338522ff0aa5cc1a984b62477c481bbe997d957cfbe7e0b8863dd13ea59
last_delta_id: delta-2026-02-01-0004
---

# Revolving Credit SLA

## Operational Service Terms
- **Credit Drawdown Turnaround SLA:** 4 business hours
- **Disbursement Processing Fee:** 0.50%
- **Parent Product Policy:** Applies to [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md).
