---
type: Enterprise Service Level Agreement
title: Revolving Credit SLA
description: Operational drawdown turnaround and fee schedule for revolving corporate
  credit lines.
status: stable
stale_after: '2027-01-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-02-01T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-02-01T08:05:00Z'
sources:
- id: revolving-sla-spec
  resource: https://enterprise.example.com/products/revolving-sla
  title: Commercial Operations SLA Schedule
  author: team:commercial-ops
  last_modified: '2026-02-01T08:00:00Z'
attester:
  runtime: cel
  expression: policy.turnaround_hours >= 1 && policy.turnaround_hours <= 24 && policy.disbursement_fee_pct
    <= 2.0
  parameters:
    turnaround_hours: 4
    disbursement_fee_pct: 0.5
  attester: k2026-risk-board
tags:
- product
- sla
- disbursement
- credit
---

## Revolving Credit SLA

Operational disbursement commitments for approved corporate credit lines[^revolving-sla-spec].

### Operational Service Terms

* **Credit Drawdown Turnaround SLA:** 4 business hours
* **Disbursement Processing Fee:** 0.50%
* **Parent Product Policy:** Applies to [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
