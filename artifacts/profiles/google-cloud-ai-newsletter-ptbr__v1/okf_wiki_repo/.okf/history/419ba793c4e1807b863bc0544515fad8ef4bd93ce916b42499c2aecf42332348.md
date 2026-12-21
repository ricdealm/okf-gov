---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-08-08
description: 'Edição 2026-08-08 (1 itens) em Modelos de IA: Roteamento de Modelos
  no API Gateway (Model Routing) (Public'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-08-08T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-08-08T10:05:00Z'
sources:
- id: newsletter-2026-08-08
  resource: https://developers.googleblog.com/a-unified-api-for-ai-model-routing/
  title: Boletim Google Cloud AI (2026-08-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-08T10:00:00Z'
tags:
- edicao-2026-08-08
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-08-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 1
---

## Modelos de IA — Edição 2026-08-08

### Roteamento de Modelos no API Gateway (Model Routing) (Public Preview)

Permite expor um único endpoint compatível com o padrão OpenAI no API Gateway para **rotear requisições de forma declarativa** para os modelos Gemini, Claude ou GPT-OSS, baseando-se unicamente no campo de modelo enviado no payload JSON.

**Por que isso importa:** Proporciona aos desenvolvedores liberdade arquitetônica absoluta para utilizar o modelo mais adequado para cada tarefa, sem a necessidade de reescrever o código da aplicação ou gerenciar complexos proxies de código aberto. Toda a governança padrão do API Gateway (chaves de API, autenticação e cotas) é aplicada de forma consistente entre os provedores. Pode ser emparelhado com o Gemini Enterprise Agent Platform, roteando a saída do agente pelo Agent Gateway (segurança corporativa) e depois pelo API Gateway (roteamento dinâmico).

* **Documentação Pública:** [Blog de Lançamento de Roteamento](https://developers.googleblog.com/a-unified-api-for-ai-model-routing/) • [Documentação de Roteamento de Modelos](https://docs.cloud.google.com/api-gateway/docs/model-routing-overview)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_08_01.md)
