---
type: Especificação de Modelo de IA
title: Gemini Decision 2 e Decisions API
description: Preview da Decisions API com gemini-decision-2 (score 79, 120 a 170 ms,
  0 output tokens, US$ 0,10/1M entrada).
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
  resource: https://docs.cloud.google.com/gemini/platform/models/capabilities/decisions
  title: Boletim Google Cloud AI (2026-12-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-18T10:00:00Z'
attester:
  runtime: cel
  expression: policy.decision_index_score >= 50 && policy.decision_index_score <=
    100
  parameters:
    decision_index_score: 79
  attester: k2026-newsletter-steward
tags:
- classificacao
- decisions-api
- gemini-decision-2
- preview
x-newsletter-edition: '2026-12-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 1
---

## Gemini Decision 2 e Decisions API (v2 — Preview)

### Gemini Decision 2 e Decisions API para Decisões Multimodais com Zero Tokens de Saída (Preview)

Lançamento em Preview na Gemini Enterprise Agent Platform (`global`, `us` e `eu`) da **Decisions API** e do modelo **Gemini Decision 2** (`gemini-decision-2`). Diferente de modelos generativos que produzem texto token a token, a interface avalia em passagem única (*single-pass prefill*) de **1 a 1.000 perguntas estruturadas** — do tipo sim/não (`noul`), múltipla escolha (`choice` com até 255 opções) e pontuação por rubrica (`score`) — contra uma entrada multimodal compartilhada (texto, imagem, áudio, vídeo e PDFs de até 256K tokens), retornando probabilidades calibradas e níveis de confiança em **120 a 170 ms** com **zero tokens de saída gerados (`0 output tokens`)**. Lidera o *Artificial Analysis Decision Index* com pontuação de **79** (+13 pontos sobre a geração anterior), mantendo preço fixo de **US$ 0,10 por 1M tokens de entrada** (a entrada é cobrada uma única vez por requisição, independentemente da quantidade de perguntas avaliadas) e **US$ 0,00 para saída**. Conta com suporte a VPC Service Controls, Cloud Audit Logs e Google Gen AI SDK (`v3.2.0+`). **Por que isso importa:** Elimina custos variáveis de tokens de saída e raciocínio e reduz a latência ao mínimo em triagem documental massiva (ex.: auditoria de 100 contratos PDF em menos de 1 segundo), roteamento de chamadas de áudio direto sem etapa prévia de transcrição (*Speech-to-Text*), moderação e *guardrails* de agentes em larga escala.

* **Documentação Pública:** [Documentação Oficial Decisions API](https://docs.cloud.google.com/gemini/platform/models/capabilities/decisions) • [Google Blog: Gemini Decision 2](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/) • [Release Notes Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_15_2026)

### Parâmetros Canônicos (Edição 18/12/2026)

* **Modelo:** `gemini-decision-2`
* **Artificial Analysis Decision Index:** 79 (+13 pontos sobre a geração anterior)
* **Latência:** 120 a 170 ms
* **Tokens de Saída:** `0 output tokens`
* **Preço de Entrada:** US$ 0,10 por 1M de tokens de entrada (US$ 0,00 para saída)
* **Modalidades:** texto, imagem, áudio, vídeo e PDF até 256K tokens

### Referências Relacionadas

* [Modelos de IA — 18/12/2026](./modelos_ia_2026_12_18.md)
* [Políticas Semânticas de Governança](../seguranca_governanca/semantic_governance_policies.md)
