---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-11-09
description: 'Edição 2026-11-09 (7 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Interface Dedicada do Memory Bank no Console Google Cloud; Throughput Provisionado
  para Modelos com Ajuste Fino Supervi; Benchmark Physical-En'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-11-09T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-11-09T10:05:00Z'
sources:
- id: newsletter-2026-11-09
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/setup
  title: Boletim Google Cloud AI (2026-11-09)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-09T10:00:00Z'
tags:
- edicao-2026-11-09
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-11-09'
x-newsletter-language: pt-BR
x-newsletter-item-count: 7
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-11-09

### Interface Dedicada do Memory Bank no Console Google Cloud

O console de gerenciamento do Google Cloud agora oferece uma página dedicada para criação, configuração e inspeção de instâncias do Banco de Memória (Memory Bank) no Agent Platform. A funcionalidade inclui controles visuais de gerenciamento de memória para agentes implantados no Agent Runtime, abrangendo perfis de memória (Memory Profiles) e revisões de memória corporativa.

**Por que isso importa:** Facilita a auditoria e a governança de memórias contextuais de agentes autônomos. Permite que equipes de arquitetura inspecionem e ajustem as informações retidas por agentes sem depender de chamadas diretas de API.

* **Documentação Pública:** [Guia de Configuração do Memory Bank](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/setup) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_06_2026)

---

### Throughput Provisionado para Modelos com Ajuste Fino Supervisionado (GA)

O suporte a Throughput Provisionado (Provisioned Throughput) para modelos com ajuste fino supervisionado (Supervised Fine-Tuning) agora está em Disponibilidade Geral (GA). As taxas de queima de capacidade incluem um fator proporcional ao preço de inferência do modelo customizado, garantindo taxa de serviço fixa garantida.

**Por que isso importa:** Garante capacidade dedicada e proteção contra picos de latência para modelos customizados em produção contínua. Assegura previsibilidade financeira para operações corporativas de alto volume.

* **Documentação Pública:** [Throughput Provisionado para Modelos Ajustados](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/supported-models#supervised-fine-tuned-model-support) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_04_2026)

---

### Benchmark Physical-Engineering’s Last Exam (PLE) para Agentes

O Google Cloud e a equipe de IA anunciaram, em colaboração com a Mercor, o benchmark aberto Physical-Engineering's Last Exam (PLE). A avaliação foi desenhada especificamente para testar o desempenho de modelos e agentes de fronteira na resolução de problemas complexos de engenharia mecânica, elétrica, civil e estrutural.

**Por que isso importa:** Estabelece um padrão de mensuração rigoroso e independente para avaliar a maturidade técnica de agentes autônomos aplicados à engenharia física, infraestrutura crítica e projetos industriais avançados.

* **Documentação Pública:** [Blog Oficial: Benchmark PLE para Agentes](https://cloud.google.com/blog/products/ai-machine-learning/introducing-physical-engineerings-last-exam-for-agents)

---

### BigQuery AI: AI.PARSE_DOCUMENT e AI.CHUNK_DOCUMENT para Document Intelligence (GA)

Lançamento em Disponibilidade Geral (GA) direta das funções escalares nativas de SQL `AI.PARSE_DOCUMENT` e `AI.CHUNK_DOCUMENT` no BigQuery. A funcionalidade traz análise de layout e segmentação semântica de documentos (PDF, DOCX e PPTX) em escala corporativa diretamente no data warehouse. O BigQuery provisiona automaticamente o processador do Document AI sem custos de ociosidade e suporta arquivos armazenados no Cloud Storage ou no Google Drive via referências a objetos (ObjectRef). A função `AI.CHUNK_DOCUMENT` oferece particionamento semântico e recursivo otimizado para pipelines de Geração Aumentada por Recuperação (Retrieval-Augmented Generation — RAG).

**Por que isso importa:** Elimina a necessidade de construir e manter pipelines complexos com ferramentas externas de OCR e scripts de chunking. Permite processar milhões de contratos, balanços e relatórios corporativos com comandos SQL simples, acelerando drasticamente iniciativas de RAG empresarial.

* **Documentação Pública:** [Sintaxe SQL: AI.PARSE_DOCUMENT](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document) • [Sintaxe SQL: AI.CHUNK_DOCUMENT](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document) • [Tutorial: Pipeline RAG com Documentos no BigQuery](https://cloud.google.com/bigquery/docs/rag-pipeline-pdf)

---

### Agregação Semântica em Escala no BigQuery com AI.AGG

Apresentação da função de agregação semântica `AI.AGG` no BigQuery. O recurso permite sumarizar, consolidar e extrair padrões semânticos em milhões de registros de texto e dados não estruturados — como registros de log, transcrições de atendimento e laudos clínicos — em segundos, operando nativamente sobre petabytes de informação.

**Por que isso importa:** Transforma grandes volumes de dados textuais dispersos em insights estruturados de negócios diretamente no BigQuery, sem movimentação externa de dados ou gargalos de inferência pontual.

* **Documentação Pública:** [Blog Oficial: Agregação Semântica com AI.AGG](https://cloud.google.com/blog/products/data-analytics/semantic-data-aggregation-with-bigquery-and-ai-agg)

---

### Previsões Zero-Shot no Pandas com o Acessador .bigquery do BigFrames

A biblioteca BigQuery DataFrames (BigFrames) disponibilizou o novo acessador `.bigquery` para a biblioteca Pandas. Cientistas de dados agora podem invocar funções de IA corporativa do BigQuery (incluindo previsões zero-shot, classificação e geração de embeddings) diretamente a partir de estruturas DataFrame nativas do Pandas, sem mover dados para o ambiente local.

**Por que isso importa:** Acelera a produtividade de equipes de ciência de dados unindo a conveniência do ecossistema Python com a escala e os controles de governança de dados do BigQuery.

* **Documentação Pública:** [Blog Oficial: AI Functions no Pandas com BigFrames](https://cloud.google.com/blog/products/data-analytics/bigquery-ai-functions-in-pandas)

---

### Avanços na Agentic Data Cloud: Sistema de Ação para Agentes Autônomos

O Google Cloud detalhou novos avanços no Agentic Data Cloud, consolidando um Sistema de Ação (System of Action) que conecta Spanner, AlloyDB e BigQuery com a Agent Platform. A arquitetura viabiliza raciocínio transacional em tempo real e orquestração de ferramentas agênticas com isolamento estrito de dados corporativos.

**Por que isso importa:** Conecta bancos de dados operacionais e analíticos a agentes inteligentes em produção com baixa latência e integridade transacional garantida, viabilizando operações autônomas confiáveis de ponta a ponta.

* **Documentação Pública:** [Blog Oficial: Novidades na Agentic Data Cloud](https://cloud.google.com/blog/products/databases/whats-new-across-googles-agentic-data-cloud)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_11_02.md)
