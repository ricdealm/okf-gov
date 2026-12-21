---
type: Diretriz de Segurança e Governança
title: Segurança e Governança de IA — 2026-12-18
description: 'Edição 2026-12-18 (1 itens) em Segurança e Governança de IA: Otimização
  de Aprendizado por Reforço (RL) no GKE: Aceleraçã'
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
  resource: https://cloud.google.com/blog/products/media-entertainment/same-gpus-27x-faster-how-snap-accelerated-recommendation-rl-with-gke
  title: Boletim Google Cloud AI (2026-12-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-18T10:00:00Z'
tags:
- edicao-2026-12-18
- newsletter
- pt-br
- seguranca_governanca
x-newsletter-edition: '2026-12-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 1
---

## Segurança e Governança de IA — Edição 2026-12-18

### Otimização de Aprendizado por Reforço (RL) no GKE: Aceleração de 2,7x nas Mesmas GPUs H100

Engenharia conjunta entre Google Cloud e Snap demonstrou uma aceleração de **2,68x no tempo por etapa de treinamento de Aprendizado por Reforço (RL)** (reduzindo o ciclo de 500 etapas de 7,4 horas para 2,8 horas, com **63% menos GPU-horas**) utilizando exatamente os mesmos nós de 8 GPUs NVIDIA H100 (`a3-megagpu-8g`) no **Google Kubernetes Engine (GKE)**. O ganho foi obtido combinando compartilhamento de computação de prefixo de entrada (*PrefixGrouper* no framework open-source `veRL` com GRPO, acelerando a fase de treino em 5,1x) e isolamento de agendamento de CPUs no pod coordenador do Ray (`num-cpus: 0`, cortando o tempo de geração pela metade). **Por que isso importa:** Comprova como otimizações de orquestração no GKE destravam eficiência financeira imediata em cargas de treinamento e ajuste fino de modelos (RL/GRPO) sem necessidade de provisionar GPUs adicionais.

* **Documentação Pública:** [Google Cloud Blog: 2.7x Faster RL on GKE](https://cloud.google.com/blog/products/media-entertainment/same-gpus-27x-faster-how-snap-accelerated-recommendation-rl-with-gke)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./seguranca_governanca_2026_12_08.md)
