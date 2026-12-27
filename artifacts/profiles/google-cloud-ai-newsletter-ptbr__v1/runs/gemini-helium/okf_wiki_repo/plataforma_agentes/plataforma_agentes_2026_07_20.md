---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-07-20
description: 'Edição 2026-07-20 (3 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Memory Profiles no Memory Bank (GA); Arquitetura Prompts-as-Code (Informativo);
  Recap da Agent Factory: Engenharia 100X com Agentes de IA (I'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-07-20T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-07-20T10:05:00Z'
sources:
- id: newsletter-2026-07-20
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/profiles
  title: Boletim Google Cloud AI (2026-07-20)
  author: Google Cloud AI Newsletter
  last_modified: '2026-07-20T10:00:00Z'
tags:
- edicao-2026-07-20
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-07-20'
x-newsletter-language: pt-BR
x-newsletter-item-count: 3
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-07-20

### Memory Profiles no Memory Bank (GA)

Lançamento em **General Availability (GA)** dos perfis de memória. Permite a geração de perfis estruturados com esquemas estáticos populados e atualizados por LLMs.

**Por que isso importa:** Garante que os agentes tenham acesso imediato e de **baixa latência** a informações corporativas dinâmicas.

**Impacto:** Elimina a necessidade de operações de busca (search) caras e lentas durante as sessões de conversação.

* **Documentação Pública:** [Memory profiles](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/profiles)

---

### Arquitetura Prompts-as-Code (Informativo)

Transição de prompts de sistema monolíticos para uma arquitetura modular de **Prompts-as-Code**.

**Por que isso importa:** À medida que agentes de IA avançam para produção, prompts monolíticos geram conflitos e falhas silenciosas de runtime.

**Solução:** Dividir prompts em arquivos de habilidades (*skills*) modulares usando um transpiler no build introduz resolução de dependências, validação estática e governança de **CI/CD** ao desenvolvimento de agentes.

* **Documentação Pública:** [Building Scalable AI Agents](https://developers.googleblog.com/building-scalable-ai-agents-with-modular-prompt-transpilation/)

---

### Recap da Agent Factory: Engenharia 100X com Agentes de IA (Informativo)

Insights sobre a transição massiva de IDEs tradicionais para **plataformas focadas primeiro em agentes** com o Google Antigravity 2.0.

**Por que isso importa:** Explora a nova realidade das revisões de código lideradas por IA e o uso de competências modulares (*skills*) para atingir produtividade de **100X** na engenharia.

* **Documentação Pública:** [Agent Factory Recap](https://cloud.google.com/blog/topics/developers-practitioners/agent-factory-recap-100x-engineering-with-ai-agents-in-google-antigravity-20?e=48754805)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_07_01.md)
