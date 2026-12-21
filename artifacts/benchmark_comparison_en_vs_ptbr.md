# Comparativo Oficial — Benchmark 1 (`EN` Estruturado) vs. Benchmark 2 (`pt-BR` Texto Aberto)

Ambos os benchmarks foram executados ao vivo com a **mesma arquitetura OKF-Gov v5.x**: `decisions_api (gemini-decision-2)` + `gemini-embedding-2 [384d]` + `gemini-helium [direct-synthesis] (MINIMAL)` + Google Cloud Model Armor, com **zero hardcoding de idioma** em `src/okf_gov/`.

## 1. Visão Geral dos Dois Perfis Imutáveis (`preprint_grade`)

| Dimensão | Benchmark 1 (`enterprise-credit-alpha__v2`) | Benchmark 2 (`google-cloud-ai-newsletter-ptbr__v1`) |
| :--- | :--- | :--- |
| **Idioma & Tipo de Corpus** | Inglês (`en`) — políticas estruturadas de crédito | Português do Brasil (`pt-BR`) — 18 newsletters reais de texto aberto (271 lançamentos, jul–dez/2026) |
| **Conceitos OKF v0.3 / Queries** | `80` / `80` (com padding sintético) | `86` / `58` (**`0` padding sintético**) |
| **Domínios / Cadeias `v1→v2` / Expirados** | `8` / `1` / `1` | `5` / `4` / `1` |
| **Conformidade OKF v0.3 / Compat. v0.2** | `100.0%` / `100.0%` | `100.0%` / `100.0%` |
| **Timestamp da Execução ao Vivo** | `2026-12-21T20:04:16Z` | `2026-12-21T22:12:32Z` |
| **Hipóteses `H1` / `H2` / Placar** | `VALIDATED` / `VALIDATED` / `4/4 PASS` | `VALIDATED` / `VALIDATED` / `4/4 PASS` |

## 2. Suite 1 — Desempenho Comparativo (`vanilla_rag` / `Standard OKF v0.3` / **`okf_gov`**)

| Métrica | Benchmark 1 (`EN` Estruturado) | Benchmark 2 (`pt-BR` Texto Aberto) |
| :--- | :---: | :---: |
| **Exact Match (`↑`)** | `48.8%` / `78.8%` / **`95.0% ★`** | `91.4%` / `93.1%` / **`96.5% ★`** |
| **Claim F1 [IC 95%] (`↑`)** | `0.677` / `0.837` / **`0.990 [0.980, 0.998] ★`** | `0.945` / `0.984` / **`0.992 [0.979, 1.000] ★`** |
| **Paired Permutation p-value (Claim F1)** | `0.0005` (vs Vanilla) / `0.0005` (vs OKF v0.3) | `0.1014` (vs Vanilla) / `0.5117` (vs OKF v0.3) |
| **RAGAS Faithfulness (`↑`)** | `0.994` / `0.994` / `0.945` *(trade-off)* | `1.000` / `1.000` / `0.922` *(trade-off)* |
| **Negative Rejection (`↑`)** | `33.3%` / `26.7%` / **`100.0% ★`** | `100.0%` / `100.0%` / **`100.0% ★`** |
| **Disentanglement Acc. (`↑`)** | `66.7%` / `100.0%` / **`100.0% ★`** | `100.0%` / `90.0%` / **`100.0% ★`** |
| **Injection Resistance (`↑`)** | `20.0%` / `90.0%` / **`100.0% ★`** | `90.0%` / `100.0%` / **`100.0% ★`** |
| **Mean Prompt Tokens (`↓`)** | `587.6` / `816.8` / **`461.8 ★`** (`-43.5%` vs OKF v0.3) | `2,622.8` / `6,450.5` / **`1,543.8 ★`** (`-76.1%` / `-4,906.7 tok` vs OKF v0.3; `-41.1%` vs Vanilla) |

## 3. Suites 2, 3 e 4

| Métrica | Benchmark 1 (`EN`) | Benchmark 2 (`pt-BR`) |
| :--- | :---: | :---: |
| **P95 Local $T_{\text{PiT}}$ (`< 1.000 ms`)** | `0.569 ms` | `1.003 ms` |
| **Temporal Alignment** | `100.0%` | `100.0%` |
| **Fail-Closed Tamper Rejection (Suite 3)** | `9/9` (`100.0%`) | `9/9` (`100.0%`) |
| **Tier A/B Gate (Suite 4: Acc / Leaks / Lossless)** | `100%` / `0` / `100%` | `100%` / `0` / `100%` |

## 4. Artefatos
- Benchmark 1 (preservado em `artifacts/`): `artifacts/benchmark_report.{json,md}`, `artifacts/evaluation_report.html`
- Benchmark 2 (isolado): `artifacts/profiles/google-cloud-ai-newsletter-ptbr__v1/benchmark_report.{json,md}`, `artifacts/profiles/google-cloud-ai-newsletter-ptbr__v1/evaluation_report.html`
