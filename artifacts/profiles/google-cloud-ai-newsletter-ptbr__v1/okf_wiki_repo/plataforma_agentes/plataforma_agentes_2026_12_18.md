---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-12-18
description: 'Edição 2026-12-18 (3 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  GKE Agent Substrate e Pilha Open-Source `env-rl`: 1 Milhão d; Modelo Semântico Unificado
  (BigQuery + Looker) para Insights; Agentes Geoespacia'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-12-18T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-12-18T10:05:00Z'
sources:
- id: newsletter-2026-12-18
  resource: https://cloud.google.com/blog/topics/ai-infrastructure/scaling-agent-substrate-on-gke-1m-rl-sandboxes-in-28s
  title: Boletim Google Cloud AI (2026-12-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-18T10:00:00Z'
tags:
- edicao-2026-12-18
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-12-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 3
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-12-18

### GKE Agent Substrate e Pilha Open-Source `env-rl`: 1 Milhão de Sandboxes de RL em 28 Segundos

Expansão da arquitetura **Agent Substrate no Google Kubernetes Engine (GKE)** combinada à pilha open-source `env-rl` para treinamento e pós-treinamento de agentes autônomos via Aprendizado por Reforço (*Reinforcement Learning — RL*). A solução atingiu a marca de **1 milhão de sandboxes isoladas concorrentes iniciadas em menos de 28 segundos** com zero falhas em um único cluster GKE (1,9x mais rápido que benchmarks equivalentes do mercado). Suporta streaming de até 55 TB em imagens de contêineres multitarefa, ramificação de trajetórias (*trajectory branching*) e isolamento durável com replay determinístico de etapas. **Por que isso importa:** Resolve o gargalo de provisionamento de ambientes isolados em pós-treinamento de modelos e avaliação massiva de agentes, mantendo frotas de GPUs e TPUs constantemente ocupadas dentro da própria VPC do cliente.

* **Documentação Pública:** [Google Cloud Blog: 1M RL Sandboxes on GKE](https://cloud.google.com/blog/topics/ai-infrastructure/scaling-agent-substrate-on-gke-1m-rl-sandboxes-in-28s)

---

### Modelo Semântico Unificado (BigQuery + Looker) para Insights e Ações Transacionais de Agentes

Nova arquitetura corporativa que unifica o **BigQuery** e a camada semântica governada do **Looker** para conectar insights analíticos à execução segura de ações por agentes de IA. Além de fornecer definições únicas de métricas de negócio e controle de acesso granular, a camada semântica permite simular e validar o impacto financeiro e operacional de uma ação antes de sua confirmação (*pre-execution impact check*) — evitando que chamadas de API aparentemente válidas (como alterações de preços, rebalanceamento de estoques ou estornos em lote) violem margens, orçamentos ou cláusulas contratuais. **Por que isso importa:** Supera o principal obstáculo para agentes autônomos em operações críticas: a transição segura de respostas analíticas para ações transacionais auditáveis e reversíveis em ERPs e CRMs.

* **Documentação Pública:** [Google Cloud Blog: One Semantic Model](https://cloud.google.com/blog/products/data-analytics/one-semantic-model-for-insights-and-actions)

---

### Agentes Geoespaciais no BigQuery com ADK Skills e Google Maps Platform

Publicação de arquitetura e conjunto de **Skills para o Agent Development Kit (ADK)** voltados à construção de agentes geoespaciais corporativos no Google Cloud. A solução conecta agentes Gemini diretamente aos datasets analíticos do **Google Maps Platform no BigQuery** (*Places Insights*, *Roads Management Insights* e *Street View Insights*) utilizando funções espaciais nativas em GoogleSQL e indexação hierárquica H3, eliminando erros de geração de consultas espaciais complexas. **Por que isso importa:** Permite que empresas de varejo, logística, telecomunicações e setor financeiro automatizem análises de expansão de rede, avaliação de risco imobiliário e roteirização diretamente sobre dados geográficos governados no BigQuery.

* **Documentação Pública:** [Google Cloud Blog: Geospatial AI Agents with ADK](https://cloud.google.com/blog/products/data-analytics/build-geospatial-ai-agents-with-adk-skills-on-google-cloud)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_12_14.md)
