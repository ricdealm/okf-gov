---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-10-19
description: 'Edição 2026-10-19 (2 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  TimesFM 3.0: Previsão Multivariada no BigQuery via AI.FORECA; K8s Bridge para GKE:
  Cross-Orquestração de Workloads AI/HPC'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-10-19T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-10-19T10:05:00Z'
sources:
- id: newsletter-2026-10-19
  resource: https://docs.cloud.google.com/bigquery/docs/timesfm-model
  title: Boletim Google Cloud AI (2026-10-19)
  author: Google Cloud AI Newsletter
  last_modified: '2026-10-19T10:00:00Z'
tags:
- edicao-2026-10-19
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-10-19'
x-newsletter-language: pt-BR
x-newsletter-item-count: 2
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-10-19

### TimesFM 3.0: Previsão Multivariada no BigQuery via AI.FORECAST (Public Preview)

Lançamento em Public Preview do modelo fundacional de séries temporais de 330M parâmetros do Google Research nativamente no BigQuery através da sintaxe `AI.FORECAST`. Evolui de previsões univariadas para multivariadas (`target_cols`), suportando a inclusão de covariáveis passadas e futuras (`past_covariate_cols` e `future_covariate_cols`, como calendários promocionais, feriados, variações climáticas e tráfego). Execução *zero-shot* em larga escala diretamente via comando SQL em milhões de séries temporais sem necessidade de treinamento individual ou infraestrutura dedicada. Líder em acurácia nos benchmarks GIFT-Eval, FEV-Bench e TIME.

**Por que isso importa:** Transforma o BigQuery em uma plataforma analítica preditiva de ponta para varejo, supply chain e setor financeiro, reduzindo semanas de engenharia de *Machine Learning* a uma única consulta SQL integrada aos dados corporativos.

* **Documentação Pública:** [Documentação do Modelo TimesFM no BigQuery](https://docs.cloud.google.com/bigquery/docs/timesfm-model)

---

### K8s Bridge para GKE: Cross-Orquestração de Workloads AI/HPC (Open Source)

Lançamento em código aberto do **K8s Bridge** para Google Kubernetes Engine (GKE), integrando o Slurm Operator ao Kueue (com o Kueue como orquestrador mestre). Permite o compartilhamento dinâmico de clusters de GPU e TPU entre jobs de treinamento/pesquisa científica em lote (Slurm) e cargas nativas de inferência e microsserviços em Kubernetes. Conta com preempção bidirecional com reenfileiramento automático, autoscaling atômico via GKE Cluster Autoscaler com DWS Flex-Start e governança unificada de cotas multi-tenant.

**Por que isso importa:** Elimina silos de infraestrutura e reduz custos de hardware ao maximizar a taxa de ocupação de GPUs e TPUs de alto custo, permitindo que pools ociosos de treinamento sejam instantaneamente reaproveitados para atendimento a picos de inferência de IA.

* **Documentação Pública:** [Repositório Oficial do K8s Bridge no GitHub](https://github.com/GoogleCloudPlatform/k8s-bridge)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_10_12.md)
