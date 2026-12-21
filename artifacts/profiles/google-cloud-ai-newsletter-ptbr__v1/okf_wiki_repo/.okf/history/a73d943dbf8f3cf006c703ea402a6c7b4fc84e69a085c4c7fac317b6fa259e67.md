---
type: Atualização de Produto Corporativo
title: Gemini Enterprise App e Conectores — 2026-11-21
description: 'Edição 2026-11-21 (6 itens) em Gemini Enterprise App e Conectores: Gemini
  4 Neon e Gemini 4 Hydrogen no Gemini Enterprise App, ; Criação de Aplicações Web
  Interativas no Canvas do Gemini En; Google Labs Stitch: Prototipa'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-11-21T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-11-21T10:05:00Z'
sources:
- id: newsletter-2026-11-21
  resource: https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/
  title: Boletim Google Cloud AI (2026-11-21)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-21T10:00:00Z'
tags:
- edicao-2026-11-21
- enterprise_app
- newsletter
- pt-br
x-newsletter-edition: '2026-11-21'
x-newsletter-language: pt-BR
x-newsletter-item-count: 6
---

## Gemini Enterprise App e Conectores — Edição 2026-11-21

### Gemini 4 Neon e Gemini 4 Hydrogen no Gemini Enterprise App, Workflow Builder e AI Developer Tools (GA)

Os modelos **Gemini 4 Neon** e **Gemini 4 Hydrogen** estão em Disponibilidade Geral (**GA**) no aplicativo web e móvel do **Gemini Enterprise**, no **Workflow Builder** (para nós de fluxo e agentes no-code) e nas ferramentas de desenvolvedor (**AI developer tools / Google Antigravity**), com suporte nas multirregiões `global`, `us` e `eu` (incluindo residência de dados e processamento de ML em `us` e `eu`). No aplicativo web/mobile, o Gemini 4 Neon vem desativado por padrão e pode ser habilitado pelo administrador em *Manage features*; nas ferramentas de desenvolvimento (Antigravity), já vem habilitado por padrão na seleção padrão de modelos autorizados.

**Por que isso importa:** Democratiza o acesso imediato tanto ao modelo de fronteira de alta velocidade (Neon) quanto ao modelo de execução ultrarrápida (Hydrogen) para usuários de negócio e desenvolvedores sob as mesmas políticas de governança, residência de dados e controle administrativo.

* **Documentação Pública:** [Google Blog: Introducing Gemini 4 Neon](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/) • [Release Notes do Gemini Enterprise (18/11)](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_18_2026) • [Release Notes do Gemini Enterprise (12/11)](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_12_2026)

---

### Criação de Aplicações Web Interativas no Canvas do Gemini Enterprise (GA)

Usuários do Gemini Enterprise agora podem solicitar diretamente no chat a criação de aplicações web interativas de página única (*single-page HTML web apps*), dashboards operacionais e protótipos navegáveis utilizando o **Canvas**. O assistente gera uma aplicação funcional completa em um único arquivo HTML autocontido, sem necessidade de codificação manual, permitindo visualizar, testar, editar, exportar e compartilhar o artefato gerado.

**Por que isso importa:** Acelera a construção de ferramentas internas, simuladores comerciais e painéis executivos por analistas de negócio e equipes técnicas dentro do ambiente governado do Gemini Enterprise.

* **Documentação Pública:** [Documentação do Canvas no Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/assistant-canvas) • [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_18_2026)

---

### Google Labs Stitch: Prototipação de Interfaces com Agentes e Modo Live

Apresentação pública do **Google Labs Stitch**, ferramenta experimental de prototipação acelerada de interfaces de usuário com IA. Permite transformar comandos em linguagem natural, conversas de voz bidirecionais (Modo Live) ou esboços em wireframes e interfaces web funcionais em minutos, com exportação direta para código React e componentes compatíveis com MCP.

**Por que isso importa:** Acelera exponencialmente a etapa de discovery e prototipação de produtos digitais para equipes de engenharia e produto, reduzindo semanas de especificação visual para poucos minutos de ideação guiada por IA.

* **Documentação Pública:** [Google Labs: Stitch](https://labs.google/stitch)

---

### Conector Unificado Microsoft 365 (USF) em Disponibilidade Geral (GA)

Disponibilidade Geral (**GA**) oficial do novo conector unificado do **Microsoft 365** sob a arquitetura *Unified Systems Foundation* (USF) via Microsoft Graph. Consolida o acesso ao SharePoint, OneDrive, Excel, Outlook (e-mails, calendários, contatos e tarefas), Microsoft Teams e usuários/grupos do Microsoft Entra em um único *data store*, substituindo conectores fragmentados. Suporta mais de 100 ferramentas de ação agêntica em linguagem natural (leitura, criação e atualização respeitando permissões granulares do Microsoft Graph), autenticação via OAuth gerenciado pelo Google ou aplicativo próprio no Microsoft Entra (*BYO Entra App*) e suporte a nuvens governamentais.

**Por que isso importa:** Reduz drasticamente o tempo de implementação e o atrito de governança de TI em clientes corporativos integrados ao ecossistema Microsoft, permitindo que agentes pesquisem e atuem em e-mails, arquivos, planilhas, mensagens e calendários de forma centralizada.

* **Documentação Pública:** [Documentação Conector Microsoft 365](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/ms-365) • [Release Notes do Gemini Enterprise (19/11)](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_19_2026) • [Release Notes do Gemini Enterprise (16/11)](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_16_2026)

---

### 82 Novos Conectores Corporativos de Terceiros em Disponibilidade Geral (GA)

O Gemini Enterprise promoveu para Disponibilidade Geral (**GA**) um pacote massivo de **82 conectores nativos de *data stores* de terceiros**. O lançamento abrange provedores críticos de dados financeiros e de mercado (**FactSet AI-Ready Data, Moody's, MSCI, S&P Global, D&B Commercial Graph, D&B Finance Analytics, Daloopa, Finnhub, Stripe, Ramp, Mercury**), engenharia e DevOps (**GitLab, Sourcegraph, PagerDuty, Grafana, Linear, Hugging Face, Atlan, Starburst**) e produtividade, jurídico e segurança (**Asana, Airtable, Cohesity, Egnyte, Freshservice, iManage, Intercom, NetDocuments, Relativity, Vanta, Webex Meetings, Zapier, Zoho Desk/Projects**, entre outros).

**Por que isso importa:** Expande drasticamente o ecossistema de *grounding* e busca federada pronta para produção em instituições financeiras, escritórios jurídicos e equipes de tecnologia, conectando agentes corporativos diretamente a fontes externas confiáveis sem desenvolvimento de integrações customizadas.

* **Documentação Pública:** [Documentação de Conectores de Terceiros](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-third-party-data-source) • [Release Notes do Gemini Enterprise (20/11)](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_20_2026)

---

### Autenticação 3-Legged OAuth (3LO) com Agent Identity Auth Manager (GA)

O Gemini Enterprise agora suporta oficialmente autenticação **OAuth de 3 pontas (3-legged OAuth — 3LO)** para agentes criados com o Agent Development Kit (ADK) e conectados via protocolo Agent-to-Agent (A2A). A solução utiliza o **Agent Identity Auth Manager** para permitir que agentes executem ferramentas e acessem APIs de terceiros e serviços em nuvem atuando diretamente em nome do usuário final corporativo conectado.

**Por que isso importa:** Garante governança corporativa e segurança ponta a ponta em fluxos de multiagentes. O agente herda exclusivamente os privilégios reais do colaborador, exigindo consentimento explícito e gerando logs de auditoria imutáveis, essencial para setores regulados.

* **Documentação Pública:** [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_13_2026)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./enterprise_app_2026_11_09.md)
