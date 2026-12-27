---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-08-01
description: 'Edição 2026-08-01 (6 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Agentic Data Cloud (Visão Geral / Relatório); Avaliação de Agentes e Modelos (GA);
  Grounding com Busca Web Paralela (GA)'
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
  resource: https://cloud.google.com/blog/topics/ai-infrastructure/state-of-ai-infrastructure-report-and-the-agentic-data-cloud
  title: Boletim Google Cloud AI (2026-08-01)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-01T10:00:00Z'
tags:
- edicao-2026-08-01
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-08-01'
x-newsletter-language: pt-BR
x-newsletter-item-count: 6
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-08-01

### Agentic Data Cloud (Visão Geral / Relatório)

Nova arquitetura e infraestrutura de nuvem de dados nativa de IA do Google Cloud projetada especificamente para agentes autônomos.

• **O que é**: Uma infraestrutura que unifica dados, modelos de IA e bancos de dados operacionais utilizando recursos como **Lakehouse sem fronteiras (borderless Lakehouse)** e um **Catálogo de Conhecimento ativo (active Knowledge Catalog)**.
• **Por que isso importa**: Resolve o gargalo crítico de fornecer contexto corporativo confiável e em tempo real para os agentes de IA, evitando que os sistemas entrem em colapso devido à velocidade de processamento não linear de IA e reduzindo radicalmente o overhead de engenharia de dados.

* **Documentação Pública:** [Relatório de Infraestrutura de IA e Agentic Data Cloud](https://cloud.google.com/blog/topics/ai-infrastructure/state-of-ai-infrastructure-report-and-the-agentic-data-cloud)

---

### Avaliação de Agentes e Modelos (GA)

Uma solução de nível corporativo projetada para avaliar agentes de IA de ponta a ponta (qualidade da resposta final, uso de ferramentas, trajetórias multiturnos e sucesso operacional geral), calibrada com o Google DeepMind contra centenas de julgamentos humanos.

• **Rubricas autoavaliativas adaptáveis**: O gerador de rubricas analisa o contexto e a entrada, infere o objetivo do usuário e define critérios de sucesso/falha customizados por caso.
• **Simulador de usuários e environments**: Emula usuários finais conversacionais e ambientes de produção sem poluir bases de dados reais ou gerar faturamentos adicionais de testes.
• **Geração fácil de conjuntos de dados**: Permite construir datasets com base nos seus traces de produção ou via geração sintética desenhada em suas personas de usuários.
• **Monitores em tempo real na produção**: Monitora fluxos de produção de forma ativa, reportando desvios e enviando alertas diretamente via e-mail, Slack ou Pub/Sub.
• **SDK unificado**: Acesse o mesmo motor de avaliação via Python SDK, comandos do Agents CLI (eval) ou UI Web.
• **Segurança e Conformidade de Dados**: Todo o conteúdo confidencial (traces, prompts, rubricas) permanece em um bucket exclusivo do Google Cloud Storage (GCS) dentro do próprio projeto do cliente, mantendo total privacidade.
• **Por que isso importa**: Elimina os processos lentos e manuais de revisão de transcrições de chat para monitorar e validar agentes complexos. Proporciona às organizações segurança, governança e velocidade para corrigir e melhorar continuamente os assistentes que estão em produção.

* **Documentação Pública:** [Visão Geral da Avaliação de Agentes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview) • [Guia do SDK de Avaliação GenAI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-genai-sdk)

---

### Grounding com Busca Web Paralela (GA)

Lançamento em Disponibilidade Geral da ancoragem de dados (Grounding) utilizando provedores terceiros de pesquisa (*Parallel Web Search*), integrado nativamente ao ecossistema do Google Cloud Marketplace.

• **Termos de serviço flexíveis**: Execute chamadas programáticas massivas em escala, extraia e armazene dados de busca em cache para atualizar sistemas internos de inventário e execute pós-processamento usando outros LLMs.
• **Casos de uso críticos**: Perfeito para enriquecimento contínuo de catálogos e bancos de dados, criação de agentes autônomos de conformidade técnica e arquiteturas de orquestração multiagentes.
• **Retenção Zero de Dados**: Modalidade disponível para operações e indústrias altamente reguladas.
• **Por que isso importa**: Remove as barreiras legais e as limitações estruturais de buscas tradicionais em tempo real para fins de pipeline de Big Data. Oferece flexibilidade máxima de arquitetura para corporações enriquecerem de forma autônoma suas informações de mercado integradas às suas APIs ou modelos preferidos.

* **Documentação Pública:** [Artigo no Blog Google for Developers](https://developers.googleblog.com/expanding-choice-in-gemini-enterprise-agent-platform-introducing-grounding-with-parallel-web-search/) • [Documentação Técnica de Grounding](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-parallel) • [Assinar via Google Cloud Marketplace](https://console.cloud.google.com/marketplace/product/parallel-web-systems-public/parallel-web-systems)

---

### API Hub como Servidor MCP (GA)

O servidor MCP do API Hub agora está em Disponibilidade Geral (GA). Ele permite que seus agentes de IA descubram, consultem e gerenciem todo o ecossistema de APIs corporativas usando linguagem natural.

• **Recursos de escrita expandidos**: Agentes autônomos podem criar, atualizar e excluir APIs, especificações, versões e deployments, bem como configurar e implantar proxies MCP na Apigee.
• **Roteamento de Endpoint Global**: Suporte ao endpoint unificado (`apihub.googleapis.com/mcp`) além dos endpoints regionais padrão.
• **Escopos OAuth Granulares**: Uso de escopos específicos de segurança (`apihub.readonly` e `apihub.readwrite`) para controle rígido de acesso.
• **Integração com Model Armor**: Protege as chamadas de ferramentas MCP contra injeções de prompt (*prompt injection*) e exploração de segurança.
• **Integração com Antigravity**: Os desenvolvedores podem instalar o conector diretamente no marketplace de MCP da interface do Antigravity.
• **Por que isso importa**: Resolve o principal gargalo de integrações agênticas. Os desenvolvedores não precisam mais codificar e atualizar manualmente centenas de conexões; os próprios agentes de IA conseguem localizar e gerenciar a malha de APIs de forma dinâmica e totalmente segura.

* **Documentação Pública:** [Referência do API Hub MCP](https://docs.cloud.google.com/apigee/docs/reference/apis/apihub/mcp)

---

### Relatório Global de ROI de IA (Google Cloud / NRG)

Um estudo aprofundado com 2.400 executivos globais (CXOs, VPs e Heads de negócios) revelando os impactos financeiros tangíveis que líderes de tecnologia estão colhendo com a adoção de IA Generativa corporativa.

• **Finanças de IA Aceleradas**: 84% dos executivos afirmam já ver retornos financeiros crescentes de suas estratégias de IA, com 26% classificados como "AI ROI Leaders" (com retornos acelerando de ano a ano).
• **Agentes são o motor do ROI**: 94% dos líderes apontam que agentes de IA autônomos estão impactando diretamente economias substanciais de custos corporativos e aceleração de novas receitas.
• **As 3 práticas dos líderes de ROI**: 48% possuem estruturas de controle extremamente claras e autoridade de tomada de decisão em IA; os líderes embutem IA diretamente em fluxos de receita essenciais; e 38% possuem planos corporativos estruturados de Capacitação em IA (*AI Fluency*) exigidos em cada função de equipe.
• **Exemplos reais**: Casos líderes de impacto como a Tata Steel (que em apenas nove meses realizou o deploy em produção de mais de 300 agentes baseados em Gemini) e a Highmark Health (geração de US$ 27,9 milhões em valor comercial ao automatizar protocolos de pesquisa em 2025 com o agente Sidekick).
• **Por que isso importa**: É a ferramenta teórica e mercadológica perfeita para fundamentar negociações comerciais na LATAM. Mostra a tomadores de decisão financeira o valor provado, o impacto de escala na produtividade e o caminho estruturado em governança necessário para impulsionar a IA de projetos experimentais para a produção de larga escala.

* **Documentação Pública:** [Relatório Completo de ROI da Google Cloud](https://cloud.google.com/transform/ai-roi-report-token-efficiency-agentic-ai-ownership-workflows-fluency?e=48754805)

---

### Serviço de Feedback / Feedback Service (Preview)

Ferramenta administrativa que permite coletar, monitorar e analisar o feedback qualitativo dos usuários finais (como sentimentos de positivo/negativo e etiquetas de observabilidade) em suas interações em produção com os agentes desenvolvidos.

• **O que é**: Os registros podem ser inspecionados diretamente na console ao lado dos traces de fluxo de trabalho ou exportados para o Cloud Trace.
• **Por que isso importa**: Crucial para que administradores de sistemas corporativos e engenheiros de prompt identifiquem cenários problemáticos rapidamente, depurem comportamentos erráticos dos agentes e refinem continuamente os assistentes.

* **Documentação Pública:** [Visão Geral do Serviço de Feedback](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/feedback-service)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_07_20.md)
