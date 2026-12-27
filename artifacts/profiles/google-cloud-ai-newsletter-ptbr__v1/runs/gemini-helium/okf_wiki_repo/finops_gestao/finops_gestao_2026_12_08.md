---
type: Referência de FinOps e Licenciamento
title: FinOps e Gestão de Modelos — 2026-12-08
description: 'Edição 2026-12-08 (4 itens) em FinOps e Gestão de Modelos: Gemini 3.8
  Flash: Supervised Fine-Tuning (GA) com Inferência; Painel de Métricas de AI Developer
  Tools no Gemini Enterpris; BigQuery AI: Document Intelligence Na'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-12-08T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-12-08T10:05:00Z'
sources:
- id: newsletter-2026-12-08
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/supervised-tuning
  title: Boletim Google Cloud AI (2026-12-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-08T10:00:00Z'
tags:
- edicao-2026-12-08
- finops_gestao
- newsletter
- pt-br
x-newsletter-edition: '2026-12-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## FinOps e Gestão de Modelos — Edição 2026-12-08

### Gemini 3.8 Flash: Supervised Fine-Tuning (GA) com Inferência ao Preço do Modelo Base

Disponibilidade Geral (**GA**) de Ajuste Fino Supervisionado (*Supervised Fine-Tuning — SFT*) para o modelo **Gemini 3.8 Flash** (`gemini-3.8-flash`) no Gemini Enterprise Agent Platform.

• **Eliminação do Markup de Servidor:** Modelos sintonizados agora são servidos exatamente a **1,0x da taxa de lista do modelo base** (eliminando o sobrecusto anterior de 1,5x) em Standard PayGo, Priority PayGo e Provisioned Throughput (PT), sendo elegíveis aos planos de economia flexível (*Flexible Savings Plans — FSP*).
• **Custo de Treinamento Previsível:** Treinamento fixado em **US$ 10,00 por 1M de tokens de treino** nas regiões Estados Unidos e Europa.
• **Personalização Multimodal:** Suporte a dados customizados em texto, chamadas de ferramentas (*function calling*), imagens, documentos em PDF, áudio e vídeo.
• **Compromisso de Longo Prazo:** Suporte estendido (*Long GA*) garantido até pelo menos 02 de setembro de 2027, com isolamento por VPC Service Controls e chaves CMEK.

**Por que isso importa:** Democratiza a especialização de modelos corporativos para tarefas verticais estritas (como jargões jurídicos e tabelas financeiras), permitindo colocar modelos sintonizados em produção massiva sem penalidade de custo por chamada.

* **Documentação Pública:** [Guia de Supervised Tuning](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/supervised-tuning) • [Visão Geral do Gemini 3.8 Flash](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)

---

### Painel de Métricas de AI Developer Tools no Gemini Enterprise (GA)

Lançamento de painel executivo e operacional de FinOps no console administrativo do Gemini Enterprise para governança das ferramentas de desenvolvimento de IA (Google Antigravity, Antigravity CLI e extensões de IDE).

• **Três Visões Analíticas:** Engajamento/Adoção de desenvolvedores (usuários ativos e aceitação de código), Custo/Atribuição de Tokens (consumo por repositório e modelo) e Detalhamento por Usuário (via Cloud Logging em Preview).
• **Gestão Financeira Proativa:** Permite auditar padrões de uso, identificar gargalos de cotas e aplicar políticas de contenção antes do vencimento de ciclos contratuais.

**Por que isso importa:** Oferece transparência total sobre o retorno de investimento (ROI) e o consumo de recursos de desenvolvimento de IA, garantindo governança orçamentária para líderes de engenharia e FinOps.

* **Documentação Pública:** [Métricas de AI Developer Tools](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-metrics)

---

### BigQuery AI: Document Intelligence Nativo em SQL em GA (`AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`)

Disponibilidade Geral (**GA**) das funções nativas de inteligência documental no BigQuery: processamento de layout (`AI.PARSE_DOCUMENT`) e particionamento inteligente de texto (`AI.CHUNK_DOCUMENT`), integradas a chamadas GoogleSQL.

• **Processamento Ciente de Layout:** Utiliza o analisador visual de layout do Document AI para extrair hierarquias, tabelas, formulários e listas com base na estrutura visual real do documento, e não apenas contagem cega de caracteres.
• **Particionamento Semântico:** A função `AI.CHUNK_DOCUMENT` divide parágrafos preservando o contexto dos blocos documentais.
• **Pipeline RAG Nativo em SQL:** Opera de forma combinada com as funções `AI.EMBED` (geração autônoma de embeddings) e `AI.SEARCH` (busca semântica vetorial), permitindo construir fluxos completos de Geração Aumentada por Recuperação (*Retrieval-Augmented Generation — RAG*) diretamente sobre contratos e relatórios no Google Cloud Storage em uma única consulta SQL.

**Por que isso importa:** Transforma petabytes de arquivos não estruturados em dados prontos para consumo por agentes corporativos sem necessidade de orquestração externa de pipelines de dados ou migração para bancos de dados especializados.

* **Documentação Pública:** [Google Cloud Blog: Document Intelligence no BigQuery](https://cloud.google.com/blog/products/data-analytics/document-intelligence-in-bigquery-with-parse-chunk-and-search)

---

### BigQuery AI: Agregação Semântica `AI.AGG()` em GA com Saída Estruturada e Controle Orçamentário

Disponibilidade Geral (**GA**) da função de agregação semântica `AI.AGG()` no BigQuery com recursos corporativos avançados de tipagem e governança.

• **Estruturação de Saída Garantida (`output_schema`):** Permite especificar esquemas estritos (como JSON ou tipos nativos de tabela SQL) para que o modelo resuma e consolide milhares de linhas não estruturadas em registros determinísticos.
• **Controle de Custo e Orçamento de Tokens:** Administradores podem definir parâmetros estritos de limitação de tokens por chamada, garantindo previsibilidade de faturamento.
• **Casos de Uso Corporativos:** Desduplicação automatizada de tickets e incidentes de suporte, sumarização de feedbacks em dashboards e auditoria de qualidade em transcrições de conversas agênticas.

**Por que isso importa:** Viabiliza análises analíticas em grande escala com garantias contratuais de formatação para sistemas a jusante (*downstream*), evitando estouros de orçamento em consultas analíticas massivas.

* **Documentação Pública:** [Google Cloud Blog: Insights Estruturados no BigQuery AI](https://cloud.google.com/blog/products/data-analytics/extract-structured-insights-from-across-entire-tables-of-unstructured-data-with-bigquery-ai)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./finops_gestao_2026_11_30.md)
