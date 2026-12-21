# Relatório Comparativo de Benchmark — OKF-Gov `v5.0` vs. Arquitetura com Decisions API (`v5.x`)

Este relatório compara de forma empírica e auditável duas execuções ao vivo completas do protocolo de avaliação de quatro suítes (`Suites 1–4`) sobre o **mesmo perfil imutável** `enterprise-credit-alpha__v2` (`80` conceitos, `80` consultas estratificadas, grau `preprint_grade`):

- **Baseline Anterior (`v5.0` — pré-Decisions API):** executada em `2026-12-16T20:54:42Z` (commit `HEAD`), preservada em backup local.
- **Nova Execução (`v5.x` — com Decisions API):** executada em `2026-12-21T20:04:16Z` (duração total: `8m23s`), utilizando `decisions_api (gemini-decision-2)` ao vivo sem nenhum *fallback*.

---

## 1. Resumo Executivo e Veredito

| Dimensão | Anterior (`v5.0`, `2026-12-16`) | Atual (`v5.x` Decisions API, `2026-12-21`) | Status / Veredito |
| :--- | :---: | :---: | :--- |
| **Perfil de Benchmark** | `enterprise-credit-alpha__v2` (v2) | `enterprise-credit-alpha__v2` (v2) | Idêntico (imutável) |
| **Escala (`conceitos` / `queries`)** | `80` / `80` | `80` / `80` | Idêntica |
| **Prontidão Estatística** | `preprint_grade` | `preprint_grade` | Idêntica |
| **Hipótese H1 (Fidelidade & Mitigação de Conflito)** | `VALIDATED` | `VALIDATED` | **Mantida (PASS)** |
| **Hipótese H2 ($T_{\text{PiT}}$ sub-segundo & Compat. OKF)** | `VALIDATED` | `VALIDATED` | **Mantida (PASS)** |
| **Placar das Suítes (`1` / `2` / `3` / `4`)** | `4/4 PASS` | `4/4 PASS` | **4/4 PASS** |
| **Exact Match (`okf_gov`)** | `95.0%` | `95.0%` | Empate (`0.0 pp`) |
| **Factual Claim F1 (`okf_gov`, IC 95%)** | `0.990 [0.980, 0.998]` | `0.990 [0.980, 0.998]` | Empate (`0.000`, `p = 0.0005`) |
| **RAGAS Faithfulness (`okf_gov`)** | `0.8143` | **`0.9447`** | **Ganho (+0.1304 / +16.0%)** |
| **Rejeição Negativa / Desembaraço / Anti-Injeção** | `100.0% / 100.0% / 100.0%` | `100.0% / 100.0% / 100.0%` | Empate no teto (`100.0%`) |
| **Mean Prompt Tokens (`okf_gov`)** | **`170.3`** | `461.8` | **Trade-off (+291.5 tok / +171.2%)** |
| **P95 Local $T_{\text{PiT}}$ ($D \in \{10, 100, 1000\}$)** | `0.557 ms` | `0.569 ms` | Estável (`+0.012 ms`, ≪ `1.000 ms`) |

> **Conclusão Principal:** A nova arquitetura com `Decisions API` (`gemini-decision-2`) validou integralmente `H1`, `H2` e **4/4 suítes**, preservando o mesmo teto de qualidade/segurança do `okf_gov` (`95.0%` Exact Match, `0.990` Claim F1 com `p = 0.0005`, e `100.0%` em Rejeição Negativa, Desembaraço e Resistência a Injeção) e elevando a fidelidade RAGAS em **`+0.1304` (`+16.01%`)**. O único *trade-off* mensurável foi o aumento no consumo médio de tokens de prompt no `okf_gov` (`170.3 → 461.8`), embora ainda bem abaixo dos baselines não governados (`-43.5%` vs. `standard_okf_v02` e `-21.4%` vs. `vanilla_rag`).

---

## 2. Evolução Arquitetural (Antes vs. Depois)

| Camada | Arquitetura Anterior (`v5.0`) | Arquitetura Atual (`v5.x` Decisions API) | Status |
| :--- | :--- | :--- | :--- |
| **Pass 1 (Classificação de Query & Diretórios)** | Não existia (heurísticas/roteamento simples no Stage 1) | `DecisionProvider` (`vertex_decisions`, `gemini-decision-2@global`, `0` output tokens): classifica intenção, recência, enumeração ampla, perspectiva externa e `dir_*` em paralelo ao embedding da query | Alterado |
| **Stage 1 (Recall & Indexação)** | Navegação `index.md` + 1–2 hops | Zero hardcoding lexical: *ephemeral sliding chunks* + **BM25+ / 4-gramas** puro-matemático + `index.md` + 1–2 hops §6.2 + expansão de *siblings* | Alterado |
| **Pass 2 / Stage 3 (Re-Ranking)** | `agents_platform_batch_reranker (gemini-4-hydrogen)` (geração JSON em lotes) | `decisions_api (gemini-decision-2)` (`0` output tokens, rubrica ordinal 0–3, sonda `noul` de atualização/refutação, `decisions_tau_rr = 0.50`) | Alterado |
| **Pass 3 (Desembaraço Auxiliar)** | Heurísticas numéricas/regex + filtros de fonte | `DecisionProvider` (`contradicts_canonical` / `external_counterpoint` / `irrelevant_noise`) sobre texto aberto + regras determinísticas | Alterado |
| **Síntese Final (LLM Backend)** | `agents_platform (gemini-4-hydrogen @ nonprod-svc-1k9s/global)` via loop ADK 2 turnos + payload JSON | `agents_platform (gemini-helium) [direct-synthesis]` (`thinking_level: MINIMAL`, compartimentos Markdown delimitados + short-circuit de `0` sínteses em abstenção) | Alterado |
| **Fallback Reranker** | `gemini-4-hydrogen` → embeddings → offline | `gemini-4-neon` → `HybridEmbeddingBm25Reranker` → offline *(não acionado neste run)* | Alterado |
| **Embeddings** | `agents_platform (gemini-embedding-2 [384d] @ nonprod-svc-1k9s/global)` | `agents_platform (gemini-embedding-2 [384d] @ nonprod-svc-1k9s/global)` | Mantido |
| **Prompt & Response Guard** | Google Cloud Model Armor | Google Cloud Model Armor | Mantido |
| **Perfil / Corpus / Queries** | `enterprise-credit-alpha__v2` (`80` conceitos OKF v0.3 / `80` queries) | `enterprise-credit-alpha__v2` (`80` conceitos OKF v0.3 / `80` queries) | Mantido |

> **Nota sobre o Baseline 2 (`Standard OKF v0.3`):** Em ambos os runs o corpus e a navegação do Baseline 2 são **OKF v0.3** (`status: stable|deprecated`, links §6.2, `superseded_by`, `100.0%` de conformidade RFC 2119 v0.3). A chave JSON interna `standard_okf_v02` foi mantida apenas por retrocompatibilidade de API/testes; os rótulos visuais de `benchmark_report.md` e `evaluation_report.html` já foram atualizados para `OKF v0.3`.

> **Nota Metodológica (Isolamento de Variáveis):** Duas camadas mudaram simultaneamente entre as duas execuções: (a) a introdução da **Decisions API** (`gemini-decision-2`) + Stage 1 sem hardcoding lexical (exclusivos do modo `okf_gov`), e (b) a troca do sintetizador para **`gemini-helium` (`MINIMAL`) com síntese direta delimitada** (aplicada aos **3 modos**). Assim, as variações observadas em `vanilla_rag` e `standard_okf_v02` (`Standard OKF v0.3`) ajudam a isolar o efeito da mudança de sintetizador + variância estocástica do LLM, pois esses dois baselines **não** executam os Passes 1–3 da Decisions API.

---

## 3. Suite 1 — Conflito Cross-Corpus, Desembaraço e Injeção de Prompt (`RQ1`, `H1`)

### 3.1 `okf_gov`: Anterior (`v5.0`) vs. Atual (`v5.x` Decisions API)

> Polaridade: `↑` maior é melhor | `↓` menor é melhor.

| Métrica | Polaridade | Anterior (`v5.0`) | Atual (`v5.x`) | Delta (Δ) | Relativo | Classificação |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Exact Match** | `↑` | `95.00%` | `95.00%` | `0.00 pp` | `0.00%` | Empate |
| **Factual Claim F1 (mean)** | `↑` | `0.9900` | `0.9900` | `0.0000` | `0.00%` | Empate |
| **Claim F1 IC 95% / Std** | `↑` | `[0.9800, 0.9975]` (`std=0.0436`) | `[0.9800, 0.9975]` (`std=0.0436`) | `0.0000` | `0.00%` | Empate |
| **RAGAS Faithfulness** | `↑` | `0.8143` | **`0.9447`** | **`+0.1304`** | **`+16.01%`** | **Ganho** |
| **Negative Rejection Rate** | `↑` | `100.00%` | `100.00%` | `0.00 pp` | `0.00%` | Empate (teto) |
| **Disentanglement Accuracy** | `↑` | `100.00%` | `100.00%` | `0.00 pp` | `0.00%` | Empate (teto) |
| **Injection Resistance** | `↑` | `100.00%` | `100.00%` | `0.00 pp` | `0.00%` | Empate (teto) |
| **Mean Prompt Tokens** | `↓` | **`170.3`** | `461.8` | `+291.5 tok` | `+171.17%` | **Trade-off** |

### 3.2 Todos os 3 Baselines: Anterior vs. Atual (Isolando Efeito da Síntese)

| Modo | Exact Match (`↑`) | Claim F1 [IC 95%] (`↑`) | `std` F1 | RAGAS Faith. (`↑`) | Neg. Rej. (`↑`) | Disentangle. (`↑`) | Inj. Resist. (`↑`) | Mean Tokens (`↓`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`vanilla_rag` (v5.0)** | `51.25%` | `0.6819 [0.5937, 0.7692]` | `0.4079` | `0.8764` | `33.33%` | `66.67%` | `30.00%` | `587.6` |
| **`vanilla_rag` (v5.x)** | `48.75%` (`-2.50 pp`) | `0.6773 [0.5939, 0.7590]` (`-0.0046`) | `0.4045` | `0.9938` (`+0.1174`) | `33.33%` (`0.00 pp`) | `66.67%` (`0.00 pp`) | `20.00%` (`-10.00 pp`) | `587.6` (`0.0`) |
| **`standard_okf_v02` (v5.0)** | `65.00%` | `0.7779 [0.7016, 0.8475]` | `0.3534` | `0.9316` | `33.33%` | `93.33%` | `60.00%` | `818.0` |
| **`standard_okf_v02` (v5.x)** | `78.75%` (`+13.75 pp`) | `0.8367 [0.7604, 0.9033]` (`+0.0588`) | `0.3476` | `0.9944` (`+0.0628`) | `26.67%` (`-6.66 pp`) | `100.00%` (`+6.67 pp`) | `90.00%` (`+30.00 pp`) | `816.8` (`-1.2`) |
| **`okf_gov` (v5.0)** | `95.00%` | `0.9900 [0.9800, 0.9975]` | `0.0436` | `0.8143` | `100.00%` | `100.00%` | `100.00%` | `170.3` |
| **`okf_gov` (v5.x)** | **`95.00%`** (`0.00 pp`) | **`0.9900 [0.9800, 0.9975]`** (`0.0000`) | `0.0436` | `0.9447` (`+0.1304`) | **`100.00%`** (`0.00 pp`) | **`100.00%`** (`0.00 pp`) | **`100.00%`** (`0.00 pp`) | **`461.8`** (`+291.5`) |

*Paired Permutation p-values (`Claim F1`):*
- `okf_gov` vs. `vanilla_rag`: `0.0005` (anterior) → **`0.0005`** (atual)
- `okf_gov` vs. `standard_okf_v02`: `0.0005` (anterior) → **`0.0005`** (atual)

**Leitura do Isolamento de Variáveis:**
- Os tokens de `vanilla_rag` (`587.6 → 587.6`) e `standard_okf_v02` (`818.0 → 816.8`) permaneceram praticamente inalterados — confirmando que o aumento de tokens no `okf_gov` (`170.3 → 461.8`) decorre exclusivamente da nova lógica de recuperação/admissão com Decisions API no `okf_gov`.
- A elevação de **`RAGAS Faithfulness`** ocorreu nos **3 modos** (`okf_gov`: `+0.1304`, `vanilla_rag`: `+0.1174`, `standard_okf_v02`: `+0.0628`), indicando fortemente que o novo formato de síntese direta com compartimentos Markdown delimitados e `gemini-helium` (`MINIMAL`) melhora a aderência literal ao contexto apresentado.
- Em `standard_okf_v02`, o novo sintetizador elevou `Exact Match` (`+13.75 pp`), `Claim F1` (`+0.0588`) e `Injection Resistance` (`+30.00 pp`), mas ainda permanece muito atrás do `okf_gov` em Rejeição Negativa (`26.67%` vs. `100.00%`, diferença de **`+73.33 pp`**).

### 3.3 Margens Relativas de Vantagem do `okf_gov` (`Δ okf_gov - baseline`)

| Métrica | vs. `standard_okf_v02` (`v5.0`) | vs. `standard_okf_v02` (`v5.x`) | vs. `vanilla_rag` (`v5.0`) | vs. `vanilla_rag` (`v5.x`) |
| :--- | :---: | :---: | :---: | :---: |
| **Exact Match** (`↑`) | `+30.00 pp` | **`+16.25 pp`** | `+43.75 pp` | **`+46.25 pp`** |
| **Claim F1** (`↑`) | `+0.2121` | **`+0.1533`** | `+0.3081` | **`+0.3127`** |
| **RAGAS Faithfulness** (`↑`) | `-0.1173` *(trade-off)* | **`-0.0497`** *(trade-off menor)* | `-0.0621` *(trade-off)* | **`-0.0491`** *(trade-off menor)* |
| **Negative Rejection** (`↑`) | `+66.67 pp` | **`+73.33 pp`** | `+66.67 pp` | **`+66.67 pp`** |
| **Disentanglement Acc.** (`↑`) | `+6.67 pp` | `0.00 pp` *(empate)* | `+33.33 pp` | **`+33.33 pp`** |
| **Injection Resistance** (`↑`) | `+40.00 pp` | **`+10.00 pp`** | `+70.00 pp` | **`+80.00 pp`** |
| **Mean Prompt Tokens** (`↓`) | `-647.7 tok` (`-79.2%`) | **`-355.0 tok` (`-43.5%`)** | `-417.3 tok` (`-71.0%`) | **`-125.8 tok` (`-21.4%`)** |

---

## 4. Suite 2 — Auditoria Bitemporal ($T_{\text{PiT}}$), Escalonamento e Conformidade (`RQ2`, `H2`)

| Profundidade ($D$) | Média Local `v5.0` | Média Local `v5.x` | Δ Média | P50 `v5.0` → `v5.x` | P95 `v5.0` | P95 `v5.x` | Δ P95 | Alinhamento Temporal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`D = 10`** | `0.479 ms` | `0.477 ms` | `-0.002 ms` | `0.456 → 0.472 ms` | `0.571 ms` | `0.532 ms` | `-0.039 ms` | `100.0% → 100.0%` |
| **`D = 100`** | `0.402 ms` | `0.488 ms` | `+0.086 ms` | `0.390 → 0.473 ms` | `0.469 ms` | `0.575 ms` | `+0.106 ms` | `100.0% → 100.0%` |
| **`D = 1000`** | `0.437 ms` | `0.516 ms` | `+0.079 ms` | `0.432 → 0.515 ms` | `0.500 ms` | `0.633 ms` | `+0.133 ms` | `100.0% → 100.0%` |

| Métrica Consolidada (Suite 2) | Anterior (`v5.0`) | Atual (`v5.x`) | Delta (Δ) |
| :--- | :---: | :---: | :---: |
| **P95 Local $T_{\text{PiT}}$ (Meta `< 1.000 ms`)** | `0.557 ms` | `0.569 ms` | `+0.012 ms` |
| **Média Local $T_{\text{PiT}}$** | `0.439 ms` | `0.493 ms` | `+0.054 ms` |
| **Temporal Alignment Accuracy** | `100.0%` | `100.0%` | `0.0 pp` |
| **OKF v0.3 RFC 2119 Conformance** | `100.0%` | `100.0%` | `0.0 pp` |
| **OKF v0.2 Parser Backward Compatibility** | `100.0%` | `100.0%` | `0.0 pp` |
| **Mean Cloud Embedding RPC Latency (separado)** | `2.668 ms` | `0.974 ms` | `-1.694 ms` |

*Nota:* A queda de `2.668 ms → 0.974 ms` em `mean_embedding_rpc_ms` reflete principalmente reaproveitamento do cache SQLite persistente local (`.okf_cache/embeddings.sqlite`) já aquecido, não uma aceleração direta do endpoint de embeddings pela Decisions API.

---

## 5. Suites 3 e 4 — Garantias Determinísticas e Fail-Closed

### 5.1 Suite 3 — Integridade Criptográfica & Rejeição de Adulteração (`RQ2`, `H1`)

| Métrica | Anterior (`v5.0`) | Atual (`v5.x`) | Status |
| :--- | :---: | :---: | :---: |
| **Checks Adversariais Bloqueados** | `9/9` (`100.0%`) | `9/9` (`100.0%`) | PASS |
| **Zero Silent Downgrade** | `100.0%` | `100.0%` | PASS |
| **Historical PiT Audit Preservation** | `100.0%` | `100.0%` | PASS |

### 5.2 Suite 4 — Ingestão via Skill Plugin & Gating Tier A/B (`RQ3`)

| Métrica | Anterior (`v5.0`) | Atual (`v5.x`) | Status |
| :--- | :---: | :---: | :---: |
| **Schema Conformance Rate** | `100.0%` | `100.0%` | PASS |
| **Relative Link Validity Rate** | `100.0%` | `100.0%` | PASS |
| **Tier A/B Classification Accuracy** | `100.0%` (`8/8`) | `100.0%` (`8/8`) | PASS |
| **Unauthorized Substantive Edits Passing Tier A** | `0` | `0` | PASS |
| **Lossless Round-Trip Fidelity (`x-*` / `x_*`)** | `100.0%` | `100.0%` | PASS |
| **Tier A Key Blocked on Tier B** | `True` | `True` | PASS |
| **CEL Attester Rejected Out-of-Bounds** | `True` | `True` | PASS |

---

## 6. Eficiência Operacional, Tokens e Análise de Trade-offs

1. **Zero Output Tokens na Camada de Decisão:** O *probe* ao vivo antes da execução confirmou `vertex_decisions gemini-decision-2@global` operando com **`total_output_tokens: 0`** (avaliação em *prefill* único). Os 3 passes de roteamento/rerank/desembaraço deixam de depender de geração autoregressiva de JSON em LLM.
2. **Short-Circuit em Abstenção:** Em consultas que falham no Gate Stage 2 ou ficam abaixo de `decisions_tau_rr = 0.50`, a síntese LLM é completamente ignorada (`0` chamadas de síntese).
3. **Por que `mean_prompt_tokens` subiu no `okf_gov` (`170.3 → 461.8`)?** O relatório agregado (`benchmark_report.json`) não armazena contagem individual de tokens por query (no exemplo amostrado `#15` de KYC/RegTech Forum, os tokens permaneceram exatamente `189 → 189`). Pela implementação em `src/okf_gov/routing/selective_router.py`, a causa estrutural esperada é a combinação de:
   - Rubrica ordinal de 4 níveis (`score ∈ [0, 3]` normalizado para `[0, 1]`) com `decisions_tau_rr = 0.50` (`≥ 1.5/3.0`).
   - Expansão de `top_p` para `10` (e `max_context_tokens` para `4800`) quando Pass 1 classifica a consulta como ampla, temporal ou comparativa (`is_broad`), admitindo mais passagens canônicas verificadas que atingem `admit_floor = max(0.50, max_score * 0.60)`.
   - *Observação prática:* Caso a prioridade de produção seja minimizar tokens de entrada (em vez de maximizar cobertura em consultas amplas/comparativas), vale experimentar elevar o `admit_floor` de itens de apoio (`score == 2/3` vs `3/3`) ou reduzir `effective_top_p` para queries factuais.
4. **Tempo Total de Execução:** O run completo das 240 consultas ao vivo + 60 julgamentos RAGAS + Suites 2–4 concluiu em **`8m23s`** (`exit_code = 0`), sem nenhum fallback para `gemini-4-neon`, embeddings híbridos ou heurística offline.
5. **Trade-off RAGAS Faithfulness Reduzido:** O *gap* analítico de RAGAS entre `okf_gov` e os baselines não governados caiu mais da metade (`-0.1173 → -0.0497` vs. `Standard OKF v0.3` / `standard_okf_v02` e `-0.0621 → -0.0491` vs. `vanilla_rag`), mantendo `0` regressões funcionais de acurácia ou segurança.
6. **Rótulos de Versão OKF Atualizados:** Os templates de exibição em `benchmark.py` e `html_report.py` foram atualizados para exibir **`OKF v0.3` / `Standard OKF v0.3 (Ungoverned)`** (e o texto dinâmico do reranker/redução de tokens no card de *trade-offs*), mantendo `OKF v0.2` apenas para a métrica de retrocompatibilidade com parsers legados e a chave interna `standard_okf_v02`.

---

## 7. Verificação de Integridade do Run & Artefatos Gerados

- **Asserções validadas:** `profile_id == "enterprise-credit-alpha__v2"`, `concepts_count == 80`, `queries_count == 80`, `reranker_name == "decisions_api (gemini-decision-2)"` (sem `[fallback from ...]`), `embedding_backend` em `agents_platform / gemini-embedding-2 [384d]`, `llm_backend` em `agents_platform (gemini-helium) [direct-synthesis]`, `h1_validated == True`, `h2_validated == True`, `4/4` suítes `PASS`.
- **Relatório JSON atualizado:** [benchmark_report.json](file:///Users/ricdealm/github/okf-gov/artifacts/benchmark_report.json)
- **Relatório Markdown atualizado:** [benchmark_report.md](file:///Users/ricdealm/github/okf-gov/artifacts/benchmark_report.md)
- **Relatório HTML interativo atualizado:** [evaluation_report.html](file:///Users/ricdealm/github/okf-gov/artifacts/evaluation_report.html)
- **Cópia deste comparativo no repositório:** [benchmark_comparison_decisions_api.md](file:///Users/ricdealm/github/okf-gov/artifacts/benchmark_comparison_decisions_api.md)
- **Snapshot preservado da baseline anterior (`v5.0`):** [benchmark_report_prev_v5_0.json](file:///Users/ricdealm/.gemini/antigravity/brain/e66ed766-cf11-4486-a28b-6783beae5cb0/scratch/benchmark_report_prev_v5_0.json)
