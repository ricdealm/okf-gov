---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-10-04
description: 'Edição 2026-10-04 (5 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Interactions API para Modelos Gemini + Server-Side Tool Retr; Agent Platform Studio
  – Atualizações de Setembro (GA e Previ; Google Cloud Devel'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-10-04T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-10-04T10:05:00Z'
sources:
- id: newsletter-2026-10-04
  resource: https://ai.google.dev/gemini-api/docs/interactions-overview
  title: Boletim Google Cloud AI (2026-10-04)
  author: Google Cloud AI Newsletter
  last_modified: '2026-10-04T10:00:00Z'
tags:
- edicao-2026-10-04
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-10-04'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-10-04

### Interactions API para Modelos Gemini + Server-Side Tool Retrieval (Public Preview)

Nova superfície unificada de APIs no Agent Platform alinhada à especificação da Responses API e com paridade completa à GenerateContent API.

**Por que isso importa:** Permite que clientes migrem aplicações desenvolvidas na Developer API ou no ecossistema OpenAI sem reescrita de código ou middleware. Introduz o recurso de **Tool Retrieval** (`defer_loading=true`), permitindo que o modelo busque dinamicamente apenas os esquemas de ferramentas e servidores MCP necessários em tempo de execução no servidor, economizando contexto, custos e latência em agentes complexos.

* **Documentação Pública:** [Visão Geral da Interactions API](https://ai.google.dev/gemini-api/docs/interactions-overview)

---

### Agent Platform Studio – Atualizações de Setembro (GA e Preview)

Pacote de melhorias lançado no console com foco em estabilidade, desenvolvimento e governança:
• **Deploy as A2A:** Publicação direta de agentes como endpoints *Agent-to-Agent* seguros.
• **Integração com Agent Registry:** Adição de sub-agentes A2A e ferramentas baseadas em servidores MCP a partir do registro unificado.
• **Editor em Linguagem Natural & Debug Panel:** Criação assistida e painel para rastreamento visual e testes de execução da lógica agêntica.
• **Per-Agent Identity:** Atribuição de identidade e papéis IAM específicos para cada agente publicado.
• **Knowledge Upload:** Upload direto de arquivos para grounding ágil de agentes.

**Por que isso importa:** Acelera o desenvolvimento e viabiliza arquiteturas seguras de colaboração entre múltiplos agentes no ambiente de nuvem.

* **Documentação Pública:** [Agent Platform Studio](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-studio)

---

### Google Cloud Developer Plugin (Skills) para Agentes de Código (GA)

Plugin padronizado de habilidades corporativas de nuvem para assistentes de programação (JetSki, Cursor, Claude Desktop e Antigravity).

**Por que isso importa:** Transforma os agentes de desenvolvimento em especialistas no Google Cloud, capacitando-os a executar comandos autenticados (`gcloud`), consultar documentação atualizada em tempo real e desenhar arquiteturas de nuvem diretamente da IDE.

* **Documentação Pública:** [Blog do Plugin de Desenvolvedor](https://cloud.google.com/blog/topics/developers-practitioners/introducing-the-google-cloud-developer-plugin-for-ai-coding-agents?e=48754805)

---

### Provisioned Throughput: Restruturação de Pedidos no Console (GA)

Funcionalidade self-service no console Cloud para ajuste dinâmico de compras de Provisioned Throughput (PT).

**Por que isso importa:** Elimina atritos contratuais permitindo aos clientes realizar diretamente pelo console: **Split Order** (dividir um pedido em dois), **Change Scope** (reassociar o pedido a outro projeto) e **Increase Term** (estender o período de vigência), otimizando a distribuição de cotas entre áreas de negócio.

* **Documentação Pública:** [Guia de Provisioned Throughput](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/purchase-provisioned-throughput#restructure-order)

---

### Gemini API PayGo: Tier 4 e Remoção de Ramp Limits (GA)

Aprimoramento da estrutura de cobrança Pay-as-you-go:
• **Standard PayGo Tier 4:** Liberação de até 5x mais throughput para contas com gastos acima de $50k em 30 dias (50M TPM em Flash e 10M TPM em Pro).
• **Priority PayGo sem Ramp Limits:** Eliminação de limites graduais de aquecimento nos endpoints multi-regionais dos EUA e Europa.

**Por que isso importa:** Assegura escalabilidade imediata para grandes volumes sem exigir histórico prévio de tráfego nem investimentos adiantados, oferecendo capacidade no nível ou acima dos principais concorrentes de nuvem.

* **Documentação Pública:** [Documentação Standard PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/standard-paygo#usage-tiers-and-throughput) • [Documentação Priority PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/priority-paygo#throughput-limits)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_09_13.md)
