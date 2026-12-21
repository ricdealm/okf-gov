---
type: Agente de Segurança de Código
title: CodeMender — Agente Autônomo de Segurança
description: Histórico oficial do CodeMender atualizado para v0.28.0 na edição de
  2026-12-18.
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_14_2026
  title: Boletim Google Cloud AI (2026-12-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-18T10:00:00Z'
tags:
- appsec
- codemender
- seguranca
- v0.28.0
x-newsletter-edition: '2026-12-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 1
---

## CodeMender — Atualização (2026-12-18 | v0.28.0)

### CodeMender v0.28.0 e Atualizações de Segurança no Agent Gateway Cross-Cloud

Lançamento da versão **v0.28.0** do agente autônomo de segurança de código **CodeMender**, introduzindo um novo painel interativo em HTML no comando `cm report` com filtros avançados, agrupamento por execução, atribuição por projeto (`--project`) e corte temporal (`--first-seen-since`), além de flags de exclusão na ingestão (`--exclude`, `--ignore-file`, `--use-cmignore`) e reforço no isolamento de sandboxes. Adicionalmente, o **Agent Gateway for Cross-Cloud (v0.1.3-preview)** recebeu atualizações de segurança corrigindo 14 CVEs em pacotes de sistema (`glibc` e Go `1.27.5`). **Por que isso importa:** Acelera a governança de vulnerabilidades em esteiras corporativas de CI/CD com visibilidade executiva e mantém o perímetro de agentes híbridos/multicloud blindado.

* **Documentação Pública:** [Release Notes: CodeMender v0.28.0 (14/12/2026)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_14_2026) • [Release Notes: Agent Gateway (16/12/2026)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_16_2026)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Políticas Semânticas de Governança](./semantic_governance_policies.md)
