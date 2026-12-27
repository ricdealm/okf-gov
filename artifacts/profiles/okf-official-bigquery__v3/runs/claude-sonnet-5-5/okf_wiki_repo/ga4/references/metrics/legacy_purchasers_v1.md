---
type: Reference
title: Legacy Purchasers Metric (Deprecated)
description: Deprecated GA4 purchaser definition replaced by the governed purchasers
  metric.
status: deprecated
superseded_by: ./purchasers.md
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-05T10:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-05T10:05:00Z'
sources:
- id: legacy-ga4
  resource: https://github.com/open-knowledge-format/open-knowledge-format/tree/dfef2d1572aba0f9a1b7d305f6cf02836b62cce1/bundles/ga4
  title: Legacy GA4 Purchasers Definition
  last_modified: '2026-07-05T10:00:00Z'
tags:
- ga4
- deprecated
- legacy
x-okf-upstream-bundle: ga4
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
---

This legacy purchaser metric counted raw `event_name = 'purchase'` rows without deduplicating `user_pseudo_id` and is **deprecated**. Use [Purchasers Audience Metric](./purchasers.md) instead.
