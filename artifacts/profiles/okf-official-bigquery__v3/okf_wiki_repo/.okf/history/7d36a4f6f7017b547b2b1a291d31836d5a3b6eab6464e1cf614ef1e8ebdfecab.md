---
type: Reference
title: Transactions to Inputs Join Path
description: Join path between transactions and inputs to trace fund consumption details.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-08-01T12:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-08-01T12:05:00Z'
sources:
- id: bitcoin-etl
  resource: https://github.com/blockchain-etl/bitcoin-etl
  title: Bitcoin ETL Parser
  last_modified: '2026-08-01T12:00:00Z'
tags:
- bitcoin
- join
resource: https://github.com/blockchain-etl/bitcoin-etl
x-okf-upstream-bundle: crypto_bitcoin
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/joins/inputs___transactions.md
---

This join path connects transactions to their inputs. In the Unspent Transaction Output (UTXO) database structure, joining the main `transactions` table with the flat `inputs` table lets analysts audit the historical origin of funds being consumed in a transaction.

```sql
SELECT
  t.hash AS transaction_hash,
  t.block_timestamp AS transaction_timestamp,
  i.index AS input_index,
  i.spent_transaction_hash,
  i.spent_output_index,
  i.value AS input_value_satoshis
FROM
  `bigquery-public-data.crypto_bitcoin.transactions` AS t
JOIN
  `bigquery-public-data.crypto_bitcoin.inputs` AS i
ON
  t.hash = i.transaction_hash;
```
