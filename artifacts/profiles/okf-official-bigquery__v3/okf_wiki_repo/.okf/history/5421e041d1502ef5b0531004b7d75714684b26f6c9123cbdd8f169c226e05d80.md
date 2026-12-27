---
type: Reference
title: Transactions to Outputs Join Path
description: Join path between transactions and outputs to audit target recipient
  distribution.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-08-01T13:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-08-01T13:05:00Z'
sources:
- id: bitcoin-etl
  resource: https://github.com/blockchain-etl/bitcoin-etl
  title: Bitcoin ETL Parser
  last_modified: '2026-08-01T13:00:00Z'
tags:
- bitcoin
- join
resource: https://github.com/blockchain-etl/bitcoin-etl
x-okf-upstream-bundle: crypto_bitcoin
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/joins/outputs___transactions.md
---

This join path relates a transaction to its generated outputs. Joining `transactions` with `outputs` is useful for tracking how funds are distributed (split or forwarded) from a parent transaction into target addresses.

```sql
SELECT
  t.hash AS transaction_hash,
  t.block_timestamp AS transaction_timestamp,
  o.index AS output_index,
  o.addresses,
  o.value AS output_value_satoshis
FROM
  `bigquery-public-data.crypto_bitcoin.transactions` AS t
JOIN
  `bigquery-public-data.crypto_bitcoin.outputs` AS o
ON
  t.hash = o.transaction_hash;
```
