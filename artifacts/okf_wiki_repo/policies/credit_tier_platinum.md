---
type: Enterprise Product Policy
title: Platinum Corporate Credit Line Terms
status: active
stale_after: '2027-01-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Corporate Credit Policy Board
  last_modified: '2026-06-15T10:00:00Z'
attester:
  runtime: cel
  expression: policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.0
  attester: k2026-risk-board
tags:
- credit
- platinum
- underwriting
- corporate-terms
---

## Platinum Corporate Credit Line Terms

This document specifies the official corporate underwriting parameters for Platinum Tier credit lines.

### Minimum Financial Requirements

* **Minimum Liquidity Ratio:** 1.35
* **Revolving Credit Range:** USD 250,000 to USD 2,000,000

### Related Policies

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Credit Evaluation Process](../processes/credit_evaluation.md)
