---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-12-18
description: 'Edição 2026-12-18 (4 itens) em Modelos de IA: Gemini Helium em Disponibilidade
  Geral para Cargas de Alta V; Gemini Titanium e Fairwind Beacon para Defesa Cibernética
  de; Gemini Embedding 2 com Provisioned Throughput (GA)'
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
  resource: https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/
  title: Boletim Google Cloud AI (2026-12-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-18T10:00:00Z'
tags:
- edicao-2026-12-18
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-12-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Modelos de IA — Edição 2026-12-18

### Gemini Helium em Disponibilidade Geral para Cargas de Alta Volumetria e Subagentes (GA)

Lançamento oficial em Disponibilidade Geral (**GA**) do **Gemini Helium** (`gemini-helium`) na Gemini Platform API e no Google Antigravity, projetado para fluxos corporativos de alta frequência, execução paralela de subagentes (*parallel subagents*), automação multietapas e engenharia de software ágil. Na configuração padrão de raciocínio, iguala o patamar de inteligência do Gemini Hydrogen consumindo **mais de 40% menos tokens de saída**, reduz custos estimados de codificação em tempo real em **20% a 30%** (em nível *medium*) e conclui turnos de desenvolvimento até **2x mais rápido** (em nível *xhigh*, com 40% menos reversões ou cancelamentos por desenvolvedores). Alcança pontuação **55 no Artificial Analysis Intelligence Index v5.1** (acima dos 50 do Hydrogen), lidera sua categoria no **Zapier AutomationBench v1.5 (52,0%)**, atinge **74,3% no Agents' Last Exam**, avança quase 30 pontos em precisão de contexto longo no **GraphWalks de 256K–1M tokens (86,8% vs. 58,5%)** e ocupa o **4º lugar geral no AA-Briefcase (1.753 Elo, +190 sobre o Hydrogen)**. Reintroduz o nível de raciocínio `minimal` via API para roteamento sensível à latência, oferece janela de contexto de **1 milhão de tokens (1M)**, lidera sua classe em proteção contra injeção indireta de prompt (**1,3% ASR@15 no Gray Swan IPI v2.0**) e mantém precificação de **US$ 1,50 por 1M tokens de entrada** e **US$ 7,50 por 1M tokens de saída** no endpoint global (+10% em endpoints regionais US). **Por que isso importa:** Entrega inteligência de ponta com custo por tarefa significativamente menor e metade da latência mediana, sendo o modelo ideal para operar enxames de subagentes paralelos em conjunto com modelos de planejamento profundo como o Gemini Neon.

* **Documentação Pública:** [Google Blog: Introducing Gemini Helium](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/) • [Documentação Oficial Gemini Helium](https://docs.cloud.google.com/gemini/platform/models/gemini/helium) • [Release Notes Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_18_2026)

---

### Gemini Titanium e Fairwind Beacon para Defesa Cibernética de Fronteira

Apresentação oficial do **Gemini Titanium**, modelo especializado em cibersegurança defensiva de fronteira, disponibilizado através do nível governado **Fairwind Beacon** (destinado a operadores de infraestrutura crítica, órgãos governamentais e parceiros autorizados de segurança, além de acesso via API no Gemini for Business e integração ao agente **CodeMender**). Projetado para 7 pilares (descoberta de vulnerabilidades, validação via exploração, *pentesting*, geração de patches, engenharia reversa de malware, operações de SOC/SecOps e *AI red teaming*), atinge **92,2% pass@1 no SEC-bench Pro** (encontrando 5x mais vulnerabilidades verificadas que modelos concorrentes na base C++ do Chromium, incluindo 140 falhas inéditas, e gerando patches superiores em mais de 97% dos casos), **99,2% no SRE-Bench** em engenharia reversa (reconstruindo 99,05% de binários byte a byte em avaliações da Mandiant) e lidera o **PostExploitBench** com 40% menos chamadas de ferramentas que o Gemini 4 Neon. Em testes práticos de 48h com pesquisadores externos, identificou mais de **100 vulnerabilidades zero-day** em sistemas críticos; integrado ao *Red Agent* da Wiz, encadeou um bypass completo em 15 minutos onde 370 horas-agente anteriores não haviam encontrado falhas. Apresenta resistência recorde a ataques de injeção indireta (**0,0% no Gray Swan IPI v1.0** e **0,3% ASR@15 no v2.0**), com precificação na API de **US$ 6,00 por 1M tokens de entrada** e **US$ 30,00 por 1M tokens de saída**. **Por que isso importa:** Eleva a capacidade de equipes de AppSec, SOC e instituições financeiras para descobrir, validar e corrigir falhas críticas de software e testar a resiliência de agentes de IA na velocidade de máquina antes que ameaças automatizadas as explorem.

* **Documentação Pública:** [Google Blog: Introducing Gemini Titanium](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-titanium-frontier-cyber-defense/)

---

### Gemini Embedding 2 com Provisioned Throughput (GA), Gemini 4 Live Translate, Gemini Omni 1.2 Flash e Robotics ER 2 Streaming

Expansão do portfólio de modelos especializados na Gemini Platform: (1) **Provisioned Throughput para Gemini Embedding 2 em GA (`gemini-embedding-2`):** capacidade provisionada com SLA oficial agora disponível nas multi-regiões `us` e `eu` para `gemini-embedding-2` (e em 5 regiões para `gemini-embedding-001`) nas APIs `embedContent` e `batchEmbedContents`; (2) **Gemini 4 Live Translate (`gemini-4-live-translate`):** modelo dedicado à tradução bidirecional de fala em tempo real com baixa latência e preservação de contexto na Gemini Live API; (3) **Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`):** nova geração da linha Omni Flash para processamento multimodal unificado; e (4) **Gemini Robotics ER 2 Streaming (`gemini-robotics-er-2-streaming-preview`):** disponível em Preview na Gemini Live API (`global`), permitindo que sistemas robóticos e de automação física transmitam vídeo de câmeras, áudio e texto em sessão contínua para controle e *function calling* espacial em tempo real. **Por que isso importa:** Garante vazão previsível com SLA para indexação vetorial massiva em produção (Embedding 2), habilita tradução simultânea corporativa e estende a inteligência multimodal em tempo real para automação física.

* **Documentação Pública:** [Release Notes: Embedding 2 PT GA (11/12/2026)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_11_2026) • [Documentação Gemini 4 Live Translate](https://docs.cloud.google.com/gemini/platform/models/gemini/4-live-translate) • [Documentação Gemini Omni 1.2 Flash](https://docs.cloud.google.com/gemini/platform/models/gemini/omni-1-2-flash) • [Release Notes: Robotics ER 2 Streaming (08/12/2026)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#December_08_2026)

---

### Novos Modelos de Parceiros no Model Garden (MaaS): Meta Muse Ember 1.1, Anthropic Claude Fable 5.2 e xAI Grok 4.20

Ampliação do catálogo de modelos gerenciados (*Model-as-a-Service — MaaS*) na Gemini Platform sob governança e faturamento unificado do Google Cloud: (1) **Meta Muse Ember 1.1 (`meta/muse-ember-1.1` em Preview):** modelo eficiente de raciocínio multilíngue multimodal (texto e imagem) no endpoint `global` via Responses API compatível com OpenAI, com janela de **1 milhão de tokens (1M)**, até **524.288 tokens de saída**, *function calling*, *structured output* e nível de esforço `max` por padrão; (2) **Anthropic Claude Fable 5.2 (`claude-fable-5-2`):** novo modelo de fronteira da família Claude Fable disponível na plataforma ao lado das linhas Opus 5.5, Sonnet 5.5 e Haiku 5.5; e (3) **xAI Grok 4.20 (`grok-4-20`):** nova versão adicionada à linha Grok na plataforma com suporte a raciocínio, *function calling* e *structured outputs*. **Por que isso importa:** Oferece aos clientes corporativos acesso imediato às últimas gerações da Meta, Anthropic e xAI em uma arquitetura multimodelo unificada, mantendo proteção por VPC Service Controls e faturamento local em BRL sem imposto de importação.

* **Documentação Pública:** [Documentação Meta Muse Ember 1.1](https://docs.cloud.google.com/gemini/platform/models/partner-models/meta/muse-ember-1-1) • [Documentação Claude Fable 5.2](https://docs.cloud.google.com/gemini/platform/models/partner-models/claude/fable-5-2) • [Documentação xAI Grok 4.20](https://docs.cloud.google.com/gemini/platform/models/partner-models/grok/grok-4-20)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_12_14.md)
