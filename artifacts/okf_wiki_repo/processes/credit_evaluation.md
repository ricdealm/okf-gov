---
type: Enterprise Operational Process
title: Credit Evaluation Process
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Commercial Risk Operations
  last_modified: '2026-01-20T10:00:00Z'
attester:
  runtime: cel
  expression: policy.max_committee_review_days >= 1 && policy.max_committee_review_days
    <= 10
  parameters:
    max_committee_review_days: 3
  attester: k2026-risk-board
tags:
- process
- underwriting
- approval
- credit
---

## Credit Evaluation Process

Standard end-to-end corporate credit underwriting workflow.

### Workflow Controls

* **Maximum Committee Review Days:** 3 business days
* **Dual Sign-Off Threshold:** Facilities above USD 1,000,000 require Risk Committee quorum
* **Policy Reference:** Evaluates covenants in [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* **Risk Matrix:** Validates DSCR against [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* **Service Level:** Disbursement adheres to [Revolving Credit SLA](../products/revolving_credit_sla.md)
