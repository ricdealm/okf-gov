---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-08-01
description: 'Edição 2026-08-01 (7 itens) em Modelos de IA: Claude Opus 5 (Disponível);
  Gemini 3.5 Flash-Lite Live & Gemini 3.5 Flash Live com Live ; Gemini Robotics ER
  2 (Private Preview)'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-08-01T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-08-01T10:05:00Z'
sources:
- id: newsletter-2026-08-01
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/claude/opus-5
  title: Boletim Google Cloud AI (2026-08-01)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-01T10:00:00Z'
tags:
- edicao-2026-08-01
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-08-01'
x-newsletter-language: pt-BR
x-newsletter-item-count: 7
---

## Modelos de IA — Edição 2026-08-01

### Claude Opus 5 (Disponível)

O modelo de fronteira mais recente da Anthropic está agora disponível no Model Garden e na Agent Platform.

• **O que é**: Traz melhorias significativas de desempenho em comparação com o Opus 4.8 em tarefas complexas de codificação, agentes autônomos de longa duração e atividades de alta carga cognitiva.
• **Por que isso importa**: Oferece maior flexibilidade na construção de soluções corporativas de IA robustas. É totalmente compatível com **Zero Data Retention (ZDR)**, garantindo que nenhum dado corporativo sensível seja armazenado de forma permanente. Para segurança em fluxos de trabalho de alto risco (como testes de intrusão ou geração de exploits), o sistema notifica o usuário e faz automaticamente o **fallback para o Opus 4.8**.

* **Documentação Pública:** [Claude Opus 5 no Model Garden](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/partner-models/claude/opus-5) • [Console Cloud do Agent Platform](https://console.cloud.google.com/agent-platform/publishers/anthropic/model-garden/claude-opus-5)

---

### Gemini 3.5 Flash-Lite Live & Gemini 3.5 Flash Live com Live Avatar v2 (Private Preview)

Lançamento em Private Preview das APIs em tempo real (Live) da classe 3.5, trazendo um salto significativo em qualidade de voz, fidelidade de transcrição, confiabilidade em chamadas de ferramentas (*tool calling*) e orquestração de agentes multiturno em tempo real.

• **Gemini 3.5 Flash-Lite Live API**: Upgrade direto para o Gemini 2.5 Flash Live API. Oferece melhoria na precisão de Function Calling, áudio de saída muito mais claro e natural, e maior acurácia de fala para texto (transcrição).
• **Gemini 3.5 Flash Live API**: Linha de base de inteligência superior para casos complexos. Traz excelente precisão para disparar ferramentas e simplifica a arquitetura técnica para navegar por fluxos de trabalho avançados.
• **Live Avatar v2**: Ambos os modelos suportam nativamente a geração de vídeo responsivo ao vivo, permitindo que suas aplicações em tempo real ganhem uma presença visual interativa e ultra-engajadora.
• **Por que isso importa**: Permite criar assistentes virtuais por voz e vídeo de altíssima fidelidade e baixíssima latência para atendimento ao cliente e suporte imersivo, eliminando os atrasos de processamento comuns em pipelines de voz tradicionais.

* **Documentação Pública:** [Guia de Início da Gemini API](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/start)

---

### Gemini Robotics ER 2 (Private Preview)

O mais avançado modelo de raciocínio incorporado (*embodied reasoning*) projetado como um cérebro de alto nível para robôs.

• **O que é**: Ele habilita o raciocínio espacial em tempo real, o planejamento de tarefas complexas de múltiplas etapas e a colaboração multirrobótica nativa em espaços de trabalho compartilhados. Ao processar feeds de vídeo contínuos, ele rastreia o progresso do trabalho e se autocorrige de forma dinâmica. Além disso, traz recursos líderes em segurança física, interrompendo e retomando o funcionamento de robôs conforme a proximidade de humanos.
• **Por que isso importa**: Fornece respostas lógicas e tomadas de decisão físicas com latência inferior a um segundo (0,96s de média absoluta), viabilizando operações seguras e automações físicas flexíveis integradas diretamente ao Gemini Enterprise Agent Platform.

* **Documentação Pública:** [Blog do Google: Lançamento do Gemini Robotics ER-2](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/gemini-robotics-er-2/)

---

### Lyria 3.5 (GA - Google Flow Music)

O novíssimo modelo de geração de música por IA desenvolvido pela Google Labs.

• **O que é**: Entrega saltos gigantescos em musicalidade, vocais altamente expressivos com pronúncia natural, compreensão estrutural e controle de letras. O modelo também confere maior precisão e controle sobre o andamento (*tempo*) e a duração total das trilhas geradas.
• **Por que isso importa**: Permite que empresas de criação, mídia e publicidade criem trilhas sonoras autorais refinadas com controle criativo profundo e agilidade sem precedentes.

* **Documentação Pública:** [Blog do Google: Introdução ao Lyria 3.5](https://blog.google/innovation-and-ai/models-and-research/google-labs/lyria-3-5/)

---

### Depreciação de Endpoints de Modelos Abertos (Anúncio)

Desativação programada de diversos endpoints de modelos abertos oferecidos no modelo Model-as-a-Service (MaaS).

• **O que é**: Os endpoints de modelos abertos listados (incluindo variantes de **DeepSeek** OCR/R1/V3, **GLM**, **Llama 3.3**, **Qwen 3**, **Kimi** e **MiniMax**) serão descontinuados definitivamente em **21 de outubro de 2026**.
• **Por que isso importa**: Clientes corporativos e desenvolvedores devem planejar imediatamente a **migração de suas cargas de trabalho** de produção para endpoints suportados para evitar interrupções severas em seus sistemas integrados.

* **Documentação Pública:** [Open Model Deprecations](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deprecations/open-models)

---

### Gemini 3.6 Flash na Região Global (Disponível)

O modelo rápido e eficiente Gemini 3.6 Flash está totalmente disponível globalmente dentro do app do Gemini Enterprise.

• **O que é**: O modelo pode ser disponibilizado para os usuários finais no app web e já se encontra nativamente disponível nos agentes de fluxo de trabalho do **Agent Designer** (as atualizações podem levar até 24 horas para se propagarem nos agentes).
• **Por que isso importa**: Permite que os administradores forneçam aos usuários finais e criadores de fluxos de trabalho internos as ferramentas de conversação e agentes mais velozes e modernas do mercado. Requer que o **administrador do web app ative o seletor (toggle)** correspondente nas configurações.

* **Documentação Pública:** [Gerenciamento de Recursos no Web App](https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features) • [Residência de Dados para Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/locations)

---

### Gemini 3.6 Flash em Região Multi-regional dos EUA (Acesso via Allowlist)

Disponibilização do Gemini 3.6 Flash com restrições e conformidade geográficas na região multi-regional dos EUA (`us`).

• **O que é**: Acesso restrito ao modelo que atende a critérios rigorosos de conformidade, incluindo **Residência de Dados em Repouso (DRZ)** e **Processamento de Aprendizado de Máquina (MLP)**.
• **Por que isso importa**: Crucial para clientes LATAM com subsidiárias americanas ou que operam sob diretrizes contratuais que exigem armazenamento geolocalizado de dados nos EUA. Para solicitar acesso à allowlist deste recurso, o cliente deve entrar em contato com o time de conta Google.

* **Documentação Pública:** [Residência de Dados para Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/locations)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_07_20.md)
