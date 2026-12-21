---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-09-22
description: 'Edição 2026-09-22 (5 itens) em Modelos de IA: Anthropic Claude Opus
  5.5 (GA); xAI Grok 4.6 (GA); Geração de Vídeo Stateful e Streaming com Gemini Omni
  Flash'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-09-22T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-09-22T10:05:00Z'
sources:
- id: newsletter-2026-09-22
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/claude/opus-5-5
  title: Boletim Google Cloud AI (2026-09-22)
  author: Google Cloud AI Newsletter
  last_modified: '2026-09-22T10:00:00Z'
tags:
- edicao-2026-09-22
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-09-22'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## Modelos de IA — Edição 2026-09-22

### Anthropic Claude Opus 5.5 (GA)

O modelo de altíssima performance **Claude Opus 5.5** da Anthropic está oficialmente disponível de forma nativa no Model Garden do Google Cloud.

**Por que isso importa:** Proporciona aos clientes acesso imediato a recursos avançados de raciocínio de última geração sob a governança e segurança de dados da nossa plataforma.

* **Documentação Pública:** [Claude Opus 5.5](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/claude/opus-5-5)

---

### xAI Grok 4.6 (GA)

O modelo **Grok 4.6** está disponível em GA para implantação em produção nos endpoints globais e multi-regionais dos EUA.

**Por que isso importa:** Garante mais diversidade de arquitetura de IA de alto desempenho para as empresas rodarem seus workloads com baixa latência.

* **Documentação Pública:** [Grok 4.6](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/grok/grok-4-6)

---

### Geração de Vídeo Stateful e Streaming com Gemini Omni Flash (Preview)

Suporte para geração de vídeo com estado persistente (`store: true`) e streaming de dados em tempo real via Server-Sent Events (SSE) (`stream: true`) na Interactions API.

**Por que isso importa:** Clientes podem criar aplicativos que manipulam mídias ricas de forma assíncrona, armazenando temporariamente o progresso e recuperando o produto final sem sobrecarregar seus servidores locais.

* **Documentação Pública:** [Gerar Vídeos a partir de Texto](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/generate-videos-from-text)

---

### Extended Lifecycle Access (ELA) para modelos Gemini 2.5 (GA - Ciclo de Vida Estendido)

Definição da política de ciclo de vida estendido e cronograma de descontinuação dos modelos **Gemini 2.5 (Flash Lite, Flash e Pro)**.

**Principais marcos:**
• **Fase 1 (20 de outubro de 2026):** Início automático do ELA. Projetos ativos mantêm acesso sem alterações em SLAs ou preços. Novos projetos são bloqueados.
• **Fase 2 (Aposentadoria em 2027):** Desativação de endpoints de forma faseada. Gemini 2.5 Flash Lite encerra em 28 de janeiro de 2027. Gemini 2.5 Flash & Pro encerram em 31 de março de 2027 (exceto na Coreia do Sul, França e Brasil, estendido para 6 de agosto de 2027 para conformidade com residência de dados).

**Por que isso importa:** Garante estabilidade operacional e previsibilidade orçamentária para a migração sem fricção de cargas de produção ativas para os novos modelos **Gemini 3.x**.

* **Documentação Pública:** [Guia de Ciclo de Vida e Descontinuação](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/lifecycle)

---

### Ajuste Fino por Aprendizado por Reforço no Console (Preview)

Ferramentas visuais para criação, monitoramento e teste de trabalhos de ajuste fino por aprendizado por reforço (RLHF) de modelos Gemini no Console Cloud.

**Capacidades do console:**
• Permite configurar códigos Python ou funções de recompensa baseadas em modelos de IA.
• Área para testar a lógica de recompensa com prompts de amostra.
• Acompanhamento em tempo real de métricas avançadas de treinamento e validação.
• Teste rápido de checkpoints calibrados diretamente no **Agent Studio**.

**Por que isso importa:** Simplifica o alinhamento de comportamento de modelos de linguagem de forma ágil e segura de acordo com as necessidades específicas do negócio de cada cliente.

* **Documentação Pública:** [Guia de Ajuste Fino](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/reinforcement-tuning/quick-start-console)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_09_13.md)
