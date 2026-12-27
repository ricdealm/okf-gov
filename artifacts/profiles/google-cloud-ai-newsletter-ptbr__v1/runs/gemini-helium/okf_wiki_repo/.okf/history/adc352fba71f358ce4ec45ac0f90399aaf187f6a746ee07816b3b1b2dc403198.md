---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-11-02
description: 'Edição 2026-11-02 (2 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Antigravity Plugin Marketplace (Marketplace Unificado de Ext; Ferramenta de Computer
  Use em Disponibilidade Geral (GA)'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-11-02T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-11-02T10:05:00Z'
sources:
- id: newsletter-2026-11-02
  resource: https://antigravity.google/blog/plugin-marketplace-in-antigravity
  title: Boletim Google Cloud AI (2026-11-02)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-02T10:00:00Z'
tags:
- edicao-2026-11-02
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-11-02'
x-newsletter-language: pt-BR
x-newsletter-item-count: 2
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-11-02

### Antigravity Plugin Marketplace (Marketplace Unificado de Extensões)

Disponibilização do Plugin Marketplace no Google Antigravity App e na Interface de Linha de Comando (CLI). Funciona como diretório corporativo para descoberta, instalação e distribuição de plugins desenvolvidos pelo Google e parceiros. Padroniza pacotes de ferramentas, habilidades (*skills*), subagentes e servidores de Protocolo de Contexto de Modelo (Model Context Protocol — MCP) por meio de manifesto declarativo `plugin.json`.

**Por que isso importa:** Padroniza a governança e o compartilhamento de ferramentas reutilizáveis entre equipes de engenharia. Permite estender as capacidades dos agentes em minutos sem duplicar integrações nem escrever código repetitivo.

* **Documentação Pública:** [Antigravity Blog: Plugin Marketplace](https://antigravity.google/blog/plugin-marketplace-in-antigravity)

---

### Ferramenta de Computer Use em Disponibilidade Geral (GA)

A ferramenta de **Computer Use** do Agent Platform está agora em Disponibilidade Geral (**GA**). Esta versão introduz governança abrangente de segurança com intervenção humana no circuito (*Human-in-the-Loop — HITL*), permitindo que desenvolvedores configurem ou sobrescrevam seletivamente políticas específicas de confirmação (como transações financeiras ou modificação de dados), enquanto administradores estabelecem guardrails organizacionais mandatórios utilizando a restrição `configurableComputerUseToolSafetyPolicies`.

**Por que isso importa:** Garante automação de interfaces web e sistemas corporativos legados sem API de forma segura e em escala, assegurando que ações críticas ou sensíveis passem por validação explícita de colaboradores.

* **Documentação Pública:** [Documentação do Computer Use Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/computer-use) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#October_30_2026)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_10_26.md)
