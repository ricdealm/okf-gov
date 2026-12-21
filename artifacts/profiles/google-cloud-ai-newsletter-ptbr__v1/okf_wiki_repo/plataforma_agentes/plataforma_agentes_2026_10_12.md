---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-10-12
description: 'Edição 2026-10-12 (4 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Agent Development Kit (ADK) para Python: Model Consult (GA); Deferred Scheduling
  no ADK (Preview / EAP); AlloyDB AI: Ranking Nativo BM25 e Bus'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-10-12T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-10-12T10:05:00Z'
sources:
- id: newsletter-2026-10-12
  resource: https://github.com/google/adk-python/blob/main/docs/guides/tools/model_consult/model_consult_tool/index.md
  title: Boletim Google Cloud AI (2026-10-12)
  author: Google Cloud AI Newsletter
  last_modified: '2026-10-12T10:00:00Z'
tags:
- edicao-2026-10-12
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-10-12'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-10-12

### Agent Development Kit (ADK) para Python: Model Consult (GA)

Lançamento em Disponibilidade Geral (**GA**) da ferramenta nativa de roteamento agêntico `ModelConsultTool` no Agent Development Kit (ADK) para Python. O recurso desacopla a orquestração rotineira da deliberação complexa: o agente primário é executado em um modelo de alta velocidade e baixo custo (ex: Gemini 3.5 Flash-Lite) para lidar com ferramentas e transições normais, acionando dinamicamente o `model_consult` no meio do turno para obter aconselhamento estruturado de um modelo conselheiro mais potente (ex: Gemini 3.8 Flash ou 3.7 Flash) somente diante de diagnósticos críticos, planejamento multifásico ou regras ambíguas.

**Por que isso importa:** No benchmark de modernização de código legado (COBOL para Java), a estratégia elevou a taxa de sucesso de 75% para 90% a **1/3 do custo** por migração concluída e em **40% menos tempo**. No SWE-bench Pro, reduziu o custo por tarefa em **69%** e a latência em **73%** (3,7x mais rápido) em relação à execução integral no modelo frontier.

* **Documentação Pública:** [Guia do Model Consult Tool no ADK](https://github.com/google/adk-python/blob/main/docs/guides/tools/model_consult/model_consult_tool/index.md)

---

### Deferred Scheduling no ADK (Preview / EAP)

Introdução do nível de serviço diferido (`ServiceTier.DEFERRED`) para agentes multi-turnos complexos no ADK executados sobre a Google GenAI Interactions API. Permite programar tarefas agênticas assíncronas que toleram deslocamento temporal para janelas de capacidade ociosa (*off-peak*), com aplicação automática de **50% de desconto** sobre a precificação Standard PayGo (fator 0,5x). O runtime do ADK assume automaticamente a orquestração assíncrona, tolerância a falhas e absorção de erros transitórios.

**Por que isso importa:** Reduz pela metade os custos de processamento para cargas agênticas em lote (*batch*), auditorias noturnas de bases corporativas e pipelines analíticos de background que não exigem respostas síncronas imediatas.

* **Documentação Pública:** [Deferred scheduling with Gemini models](https://adk.dev/agents/models/google-gemini/)

---

### AlloyDB AI: Ranking Nativo BM25 e Busca Híbrida

Disponibilização de suporte nativo ao algoritmo de ranqueamento BM25 e busca híbrida no AlloyDB for PostgreSQL e Cloud SQL. Permite que aplicações corporativas combinem busca semântica vetorial densa com relevância textual esparsa baseada em palavras-chave dentro de uma única consulta SQL no PostgreSQL com aceleração ScaNN.

**Por que isso importa:** Simplifica radicalmente a arquitetura de *Retrieval-Augmented Generation* (RAG) para agentes inteligentes, eliminando a necessidade de manter motores de busca externos e garantindo recuperação de contexto de altíssima precisão com consistência transacional ACID.

* **Documentação Pública:** [Anúncio de Ranking BM25 no AlloyDB e Cloud SQL](https://cloud.google.com/blog/products/databases/native-bm25-search-in-alloydb-and-cloud-sql?e=48754805)

---

### BigQuery Query Execution Graph & Spanner Iceberg Runtime Catalog (GA)

Lançamento do Query Execution Graph no BigQuery para análise visual detalhada do plano de execução de queries, e suporte nativo a Runtime Catalog para Apache Iceberg no Spanner em escala global com sincronização de metadados em tempo real.

**Por que isso importa:** Acelera o diagnóstico e a otimização de consultas analíticas pesadas acionadas por agentes de dados, além de viabilizar arquiteturas de Lakehouse abertas e integradas diretamente à stack de IA corporativa do Google Cloud.

* **Documentação Pública:** [Otimização de Consultas no BigQuery com Execution Graph](https://cloud.google.com/blog/products/data-analytics/troubleshoot-and-optimize-your-bigquery-analytics-queries-with-query-execution-graph)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_10_04.md)
