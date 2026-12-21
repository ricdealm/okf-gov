---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-12-14
description: 'Edição 2026-12-14 (4 itens) em Modelos de IA: Gemini Transcribe 1 e
  Gemini Transcribe Live 1 em Disponibil; Modelos OpenAI no Gemini Platform e GPT-6.3
  Astra (Limited G; Provisioned Throughput com Suporte a Context Cachi'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-12-14T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-12-14T10:05:00Z'
sources:
- id: newsletter-2026-12-14
  resource: https://docs.cloud.google.com/gemini/platform/models/gemini/transcribe-1
  title: Boletim Google Cloud AI (2026-12-14)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-14T10:00:00Z'
tags:
- edicao-2026-12-14
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-12-14'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Modelos de IA — Edição 2026-12-14

### Gemini Transcribe 1 e Gemini Transcribe Live 1 em Disponibilidade Geral (GA)

Lançamento oficial em Disponibilidade Geral (**GA**) da nova família de modelos de voz corporativa **Gemini Transcribe 1** e **Gemini Transcribe Live 1** com suporte nativo a **Português do Brasil (pt-BR)** nos endpoints multi-regionais (`us` e `eu`). O **Gemini Transcribe 1** (modo *batch*) processa gravações contínuas de até **8 horas** por chamada, com taxa de erro de palavras (*Word Error Rate — WER*) de apenas 2,2%, marcas temporais por palavra, diarização de até 8 falantes e vocabulário customizado de até 1.000 termos corporativos, com custos de **US$ 1,25 por 1M tokens de áudio de entrada** e **US$ 7,50 por 1M tokens de saída**. O **Gemini Transcribe Live 1** (modo *streaming*) opera na Gemini Live API com suporte a recuperação de sessão (*session resumption*), taxa de amostragem de 8 kHz otimizada para telefonia ruidosa e alta acurácia na captura de dados alfanuméricos como CPFs e apólices. **Por que isso importa:** Reduz custos operacionais e latência em centrais de atendimento e mesas de operações bancárias, substituindo soluções legadas por transcrição multimodal nativa de alta precisão em português.

* **Documentação Pública:** [Documentação Oficial Gemini Transcribe 1](https://docs.cloud.google.com/gemini/platform/models/gemini/transcribe-1)

---

### Modelos OpenAI no Gemini Platform e GPT-6.3 Astra (Limited GA)

Disponibilização de modelos da OpenAI como serviços gerenciados (*Model-as-a-Service*) na Gemini Platform API e no Model Garden, incluindo o **GPT-6.3 Astra** para clientes corporativos aprovados. Oferece faturamento unificado na fatura Google Cloud em Reais (BRL), sob regra de PTAX fixo e sem imposto de importação. Conta com proteção nativa de rede por VPC Service Controls e chaves gerenciadas pelo cliente (CMEK), sem compartilhamento de dados com terceiros para treinamento. **Por que isso importa:** Permite que clientes corporativos consolidem governança de dados, conformidade e contratação de múltiplos modelos de fronteira sob um único contrato e console de nuvem.

* **Documentação Pública:** [Modelos de Parceiros no Gemini Platform](https://docs.cloud.google.com/gemini/platform/models/partner-models/use-partner-models)

---

### Provisioned Throughput com Suporte a Context Caching Durável (GA)

A capacidade provisionada (*Provisioned Throughput — PT*) agora suporta oficialmente **armazenamento durável em cache de contexto (*Context Caching*)** sem cobrança de taxas adicionais de servidor. Permite pré-carregar manuais corporativos densos, repositórios de código e históricos de interações diretamente na quota provisionada garantida. Reduz o tempo até o primeiro token (*Time-to-First-Token — TTFT*) em até 70% e otimiza a ocupação de Unidades Globais de Serviço (*Global Serving Units — GSUs*). **Por que isso importa:** Essencial para aplicações corporativas com níveis de serviço rígidos de atendimento e agentes de alta frequência, reduzindo custos de inferência dedicada e mantendo respostas instantâneas.

* **Documentação Pública:** [Context Caching em Provisioned Throughput](https://docs.cloud.google.com/gemini/platform/models/consumption-options/provisioned-throughput/supported-models#context-caching)

---

### Verify AI API para Detecção de Conteúdo Sintético (Allowlisted GA)

Disponibilização Geral sob lista de permissão (**Allowlisted GA**) da API **Verify AI** no endpoint global da Gemini Enterprise Agent Platform (`:detectContent`). Analisa imagens digitais nos formatos JPEG, PNG e WebP de até 20 MB geradas por inteligência artificial. Retorna pontuação de probabilidade estruturada em 5 níveis de confiança e valida credenciais de proveniência da *Coalition for Content Provenance and Authenticity* (C2PA). **Por que isso importa:** Mitiga riscos de fraude documental, biometria e onboarding cadastral em instituições financeiras e seguradoras, auditando a autenticidade de mídias digitais.

* **Documentação Pública:** [Guia da API Verify AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/abuse-monitoring)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_12_08.md)
