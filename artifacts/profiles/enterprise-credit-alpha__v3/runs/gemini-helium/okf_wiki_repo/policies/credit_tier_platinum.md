---
type: Enterprise Product Policy
title: Platinum Corporate Credit Line Terms
description: Official corporate underwriting covenants and facility limits for Platinum
  Tier credit lines.
status: stable
supersedes:
- /policies/legacy_credit_line_2024.md
stale_after: '2027-01-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-06-15T10:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-06-15T10:05:12Z'
sources:
- id: credit-board-res42
  resource: https://enterprise.example.com/governance/board-resolution-42
  title: 'Corporate Credit Policy Board Resolution #42'
  author: human:credit-chair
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

This document specifies the official corporate underwriting parameters for Platinum Tier credit lines[^credit-board-res42].

### Minimum Financial Requirements

* **Minimum Liquidity Ratio:** 1.35
* **Revolving Credit Range:** USD 250,000 to USD 2,000,000

### Related Policies

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Credit Evaluation Process](../processes/credit_evaluation.md)
