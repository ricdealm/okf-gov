---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-10-26
description: 'Edição 2026-10-26 (2 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Virtualização Aninhada no GKE Autopilot e Custom Compute Cla; BigQuery Conversational
  Analytics no Gemini Enterprise (GA)'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-10-26T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-10-26T10:05:00Z'
sources:
- id: newsletter-2026-10-26
  resource: https://docs.cloud.google.com/kubernetes-engine/docs/concepts/about-custom-compute-classes
  title: Boletim Google Cloud AI (2026-10-26)
  author: Google Cloud AI Newsletter
  last_modified: '2026-10-26T10:00:00Z'
tags:
- edicao-2026-10-26
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-10-26'
x-newsletter-language: pt-BR
x-newsletter-item-count: 2
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-10-26

### Virtualização Aninhada no GKE Autopilot e Custom Compute Classes (GA)

Disponibilidade no GKE 1.37.1+ de suporte declarativo a virtualização assistida por hardware (`/dev/kvm`) configurada via Custom Compute Classes (CCC) em clusters GKE Autopilot e Standard. A funcionalidade viabiliza o provisionamento e o escalonamento automático de nós sem gerenciamento manual de node pools.

**Por que isso importa:** Requisito essencial para a execução de ambientes seguros de agentes autônomos com execução de código em MicroVMs isoladas (Agent Substrate e GKE MicroVM Runtime), assegurando isolamento multi-inquilino de alta performance.

* **Documentação Pública:** [Documentação do GKE - Custom Compute Classes](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/about-custom-compute-classes)

---

### BigQuery Conversational Analytics no Gemini Enterprise (GA)

Disponibilidade Geral (**GA**) da interface analítica conversacional do Gemini integrada ao BigQuery. Permite que equipes de negócio e analistas formulem perguntas complexas em linguagem natural e recebam automaticamente consultas SQL validadas, resumos interpretativos e gráficos visuais sob as políticas de governança do Dataplex.

**Por que isso importa:** Democratiza a análise de dados estratégicos para áreas de negócio sem sobrecarregar times técnicos de engenharia de dados, garantindo privacidade corporativa e conformidade auditável.

* **Documentação Pública:** [Documentação do BigQuery - Conversational Analytics](https://cloud.google.com/bigquery/docs/conversational-analytics)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_10_19.md)
