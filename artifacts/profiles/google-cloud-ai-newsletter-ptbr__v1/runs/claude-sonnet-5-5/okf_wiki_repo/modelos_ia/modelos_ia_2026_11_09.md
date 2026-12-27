---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-11-09
description: 'Edição 2026-11-09 (4 itens) em Modelos de IA: Gemini Omni 1.2 Flash
  em Disponibilidade Geral (GA); Interactions API com Decodificação Estendida (Long
  Decodes) ; AlphaGenome com Streaming Unificado gRPC e HTTP/2 (GA)'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-11-09T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-11-09T10:05:00Z'
sources:
- id: newsletter-2026-11-09
  resource: https://cloud.google.com/blog/products/ai-machine-learning/gemini-omni-1-2-flash-generally-available
  title: Boletim Google Cloud AI (2026-11-09)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-09T10:00:00Z'
tags:
- edicao-2026-11-09
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-11-09'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Modelos de IA — Edição 2026-11-09

### Gemini Omni 1.2 Flash em Disponibilidade Geral (GA)

O Google Cloud anunciou a Disponibilidade Geral (General Availability — GA) do modelo Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`). Trata-se do primeiro modelo da família Omni a atingir GA na plataforma corporativa. O modelo processa texto, imagem e áudio para gerar texto e vídeo em alta definição com áudio sincronizado. Permite gerar clipes de até 15 segundos e suporta edição conversacional multiturno via API de Interações (Interactions API). Apresenta fixação aprimorada de personagens e produtos com base em referências visuais e ferramenta dedicada de ampliação de resolução (upscaler) para 1080p e 4K.

**Por que isso importa:** Reduz drasticamente os custos e o tempo de produção de vídeo em escala para marketing, comércio eletrônico e atendimento visual corporativo. Garante consistência de marca através da preservação fiel de ativos e produtos da empresa.

* **Documentação Pública:** [Blog Oficial: Gemini Omni 1.2 Flash GA](https://cloud.google.com/blog/products/ai-machine-learning/gemini-omni-1-2-flash-generally-available) • [Documentação Gemini Omni 1.2 Flash](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-2-flash) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_05_2026)

---

### Interactions API com Decodificação Estendida (Long Decodes) para Gemini 4 Argon (GA)

A API de Interações (Interactions API na versão `v1beta1`) atingiu Disponibilidade Geral (GA) com suporte a decodificações estendidas (long decodes) de até 1.048.576 tokens para o modelo Gemini 4 Argon (`gemini-4-argon` e `gemini-4-argon-cyber-permissive`). O recurso permite que agentes executem raciocínio complexo contínuo e tarefas em segundo plano sem expiração de tempo de requisição síncrona. Além disso, o recurso de Recuperação de Ferramentas (Tool Retrieval) foi introduzido em Programa de Acesso Antecipado (Early Access Program — EAP), otimizando a eficiência de tokens para grandes catálogos de ferramentas corporativas.

**Por que isso importa:** Permite que agentes corporativos executem fluxos autônomos massivos de engenharia e análise profunda com persistência total de estado. Elimina limitações de tempo de execução síncrona e reduz custos computacionais na seleção dinâmica de ferramentas.

* **Documentação Pública:** [Documentação da Interactions API](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/interactions) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_05_2026)

---

### AlphaGenome com Streaming Unificado gRPC e HTTP/2 (GA)

O modelo bioinformático AlphaGenome (`alphagenome-004`) agora suporta streaming binário unificado via gRPC HTTP/2 e streaming de buffers de protocolo (Protobuf) particionados no Gemini Enterprise Agent Platform. A inferência transmite blocos de tensores binários comprimidos diretamente através do serviço de previsão compartilhado (`PredictionService`).

**Por que isso importa:** Acelera pipelines analíticos de biologia computacional e genômica corporativa. Reduz o tempo de transmissão de dados e viabiliza a integração direta com fluxos de medicina de precisão de alta escala.

* **Documentação Pública:** [Documentação do AlphaGenome](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/open-models/alphagenome) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_04_2026)

---

### Implantação de Modelos Ajustados Gemini 3.x em Endpoints Globais (GA)

O serviço de modelos customizados agora suporta a cópia de modelos ajustados (fine-tuned) da família Gemini 3.x para a região global por meio da API de cópia do Registro de Modelos (`Model Registry models:copy`). A funcionalidade permite disponibilizar endpoints globais para modelos corporativos especializados.

**Por que isso importa:** Garante alta disponibilidade geográfica e roteamento de tráfego com menor latência para aplicações críticas de atendimento que utilizam modelos customizados proprietários.

* **Documentação Pública:** [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_02_2026)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_11_02.md)
