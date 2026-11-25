---
type: Regulatory Compliance Standard
title: KYC Verification Standard
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Compliance Governance Office
  last_modified: '2026-03-15T09:00:00Z'
attester:
  runtime: json-schema
  schema:
    required:
    - type
    - status
    - beneficial_owner_threshold_pct
    properties:
      beneficial_owner_threshold_pct:
        minimum: 10
        maximum: 25
  parameters:
    beneficial_owner_threshold_pct: 25
  attester: k2026-risk-board
tags:
- compliance
- kyc
- aml
- onboarding
---

## KYC Verification Standard

Mandatory corporate identity and beneficial ownership verification controls prior to credit activation.

### Compliance Controls

* **Beneficial Owner Threshold:** 25% equity ownership
* **Annual Re-Certification Cycle:** Every 365 days
* **Related Workflow:** Enforced during [Credit Evaluation Process](../processes/credit_evaluation.md)
