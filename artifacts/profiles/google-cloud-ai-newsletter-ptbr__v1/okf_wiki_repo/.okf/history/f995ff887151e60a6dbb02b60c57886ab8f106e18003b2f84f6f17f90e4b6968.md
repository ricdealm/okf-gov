---
type: Diretriz de Segurança e Governança
title: Políticas Semânticas de Governança e Dry Run Individual
description: 'Modo Dry Run individual (dryRun: true) e Data Residency na página de
  Segurança em GA.'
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_16_2026
  title: Boletim Google Cloud AI (2026-12-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-18T10:00:00Z'
tags:
- data-residency
- dry-run
- ga
- semantic-governance
x-newsletter-edition: '2026-12-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 1
---

## Políticas Semânticas de Governança (v2 — Dry Run Individual e Data Residency GA)

### Modo Dry Run Individual para Políticas Semânticas e Data Residency na Página de Segurança (GA)

Duas novas capacidades de governança na Gemini Enterprise Agent Platform: (1) **Dry Run Individual de Política Semântica (`dryRun: true`):** permite colocar uma única regra nova ou editada em modo de simulação no Console ou REST API, avaliando o tráfego real e registrando o veredito simulado (`sgpDryRunPolicyEvaluation: true`) nos logs sem bloquear a ação do agente, enquanto todas as demais políticas seguem ativas; e (2) **Data Residency na Página de Segurança (GA):** suporte geral à página de Segurança no console jurisdicional dos Estados Unidos (US), integrando descobertas do Security Command Center, postura de risco de IA e monitoramento de ameaças de agentes. **Por que isso importa:** Permite calibrar novos *guardrails* semânticos em produção sem risco de falsos positivos interromperem operações críticas, atendendo simultaneamente a requisitos estritos de soberania e residência de dados.

* **Documentação Pública:** [Release Notes: Dry Run Policy (16/12/2026)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_16_2026) • [Release Notes: Security Data Residency (17/12/2026)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_17_2026)

### Referências Relacionadas

* [CodeMender](./codemender.md)
* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
