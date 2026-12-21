---
type: Diretriz de Segurança e Governança
title: Segurança e Governança de IA — 2026-12-08
description: 'Edição 2026-12-08 (2 itens) em Segurança e Governança de IA: Enterprise
  Frontier Safeguards (EFS) para Modelos Claude na ; CodeMender v0.26.0 e v0.25.0:
  Rastreamento em Tempo Real e I'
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/claude/enterprise-frontier-safeguards
  title: Boletim Google Cloud AI (2026-12-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-08T10:00:00Z'
tags:
- edicao-2026-12-08
- newsletter
- pt-br
- seguranca_governanca
x-newsletter-edition: '2026-12-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 2
---

## Segurança e Governança de IA — Edição 2026-12-08

### Enterprise Frontier Safeguards (EFS) para Modelos Claude na Agent Platform (Private Preview)

Nova arquitetura de governança e segurança corporativa desenvolvida em colaboração entre Anthropic e Google Cloud para os modelos gerenciados Claude Fable e Claude Mythos no Gemini Enterprise Agent Platform e Model Garden.

• **Zero Data Retention (ZDR) Gerenciado pelo Cliente:** Garante retenção zero de dados com armazenamento exclusivo em bucket do Google Cloud Storage pertencente à empresa, criptografado com chaves de posse do cliente (CMEK).
• **Auditoria Direta no SIEM sem Vazamento de Dados:** O sistema de monitoramento de abusos gera relatórios de segurança (*Safety Cases*) estruturados gravados diretamente no bucket corporativo para inspeção em ferramentas de segurança (SIEM), sem incluir prompts ou saídas textuais geradas e sem qualquer revisão humana externa.
• **Transição Regulatória:** Assegura continuidade de conformidade regulatória para clientes antes da desativação do ZDR Legado prevista para 31 de dezembro de 2026.

**Por que isso importa:** Permite que organizações altamente reguladas utilizem modelos de fronteira avançados de parceiros com as mesmas garantias soberanas de isolamento, auditoria e não retenção de dados da infraestrutura nativa do Google Cloud.

* **Documentação Pública:** [Claude Enterprise Frontier Safeguards](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/claude/enterprise-frontier-safeguards)

---

### CodeMender v0.26.0 e v0.25.0: Rastreamento em Tempo Real e Isolamento de Sandbox

Atualizações consecutivas do **CodeMender** (`cm`), agente autônomo do Google para análise e remediação em bases de código legadas.

• **Rastreamento de Varredura Profunda (`cm find --deep`):** Exibe indicadores de progresso em tempo real com contagem de lotes em execução e concluídos, tempo total decorrido e métricas de paralelismo no resumo final.
• **Guardrails Rigorosos de Sandbox:** Reforça o isolamento de execução montando metadados de controle de versão (VCS), ambientes de dependências de tempo de execução e configurações de build automático estritamente como somente leitura (*read-only*).
• **Higienização de Delimitadores:** Blinda a execução contra saídas de ferramentas não confiáveis através de sanitização endurecida de delimitadores.
• **Resiliência de Backend:** Correção no seletor de backend para prevenir falhas de ativação quando a configuração do servidor estiver indisponível.

**Por que isso importa:** Garante transparência operacional para desenvolvedores durante auditorias profundas de segurança e blinda os pipelines corporativos contra execuções arbitrárias de código.

* **Documentação Pública:** [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_03_2026) • [Documentação Oficial do CodeMender](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/codemender)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./seguranca_governanca_2026_11_21.md)
