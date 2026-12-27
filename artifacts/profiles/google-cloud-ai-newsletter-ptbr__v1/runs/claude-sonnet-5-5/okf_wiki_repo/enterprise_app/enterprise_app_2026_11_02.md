---
type: Atualização de Produto Corporativo
title: Gemini Enterprise App e Conectores — 2026-11-02
description: 'Edição 2026-11-02 (4 itens) em Gemini Enterprise App e Conectores: Gemini
  Notebook Enterprise: Visual Refresh e Recursos Aprimo; Parceria Estratégica ServiceNow
  e Google Cloud para IA Agênt; Workspace Connectors v2 com S'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-11-02T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-11-02T10:05:00Z'
sources:
- id: newsletter-2026-11-02
  resource: https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#October_29_2026
  title: Boletim Google Cloud AI (2026-11-02)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-02T10:00:00Z'
tags:
- edicao-2026-11-02
- enterprise_app
- newsletter
- pt-br
x-newsletter-edition: '2026-11-02'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Gemini Enterprise App e Conectores — Edição 2026-11-02

### Gemini Notebook Enterprise: Visual Refresh e Recursos Aprimorados (GA)

Atualização visual e de funcionalidades em Disponibilidade Geral (**GA**) no Gemini Notebook Enterprise:
• **Interface redesenhada:** Novo esquema de cores e estilo visual alinhados às versões do Google Workspace e de consumo.
• **Seleção de idioma no Audio Overview:** Capacidade de escolher o idioma de saída do resumo em áudio independentemente do idioma das fontes (`Settings > Output language`).
• **Visualização de Infográficos:** Demonstração prévia dos estilos visuais antes de gerar o infográfico.
• **Sumário personalizado:** Possibilidade de substituir o resumo gerado automaticamente por um resumo customizado via menu `Customize notebook`.
• **Fast Research na Web:** Integração de Web e Fast Research substituindo o antigo 'Discover sources'.

**Por que isso importa:** Eleva a produtividade e a colaboração corporativa com síntese multimídia e visualização flexível, alinhando a experiência corporativa ao padrão do Workspace.

* **Documentação Pública:** [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#October_29_2026)

---

### Parceria Estratégica ServiceNow e Google Cloud para IA Agêntica Corporativa

Expansão da parceria tecnológica unindo o Gemini Enterprise ao ServiceNow Action Fabric. A solução conecta agentes de inteligência artificial diretamente aos fluxos de negócios corporativos, incluindo Operações de Lojas de Varejo (Retail Store Operations e Field Service Management) e Gestão de Serviços de Tecnologia da Informação (IT Service Management — ITSM). Habilita abertura, triagem, despacho de equipes de campo e resolução automatizada de incidentes em tempo real.

**Por que isso importa:** Conecta o Gemini Enterprise aos processos operacionais já adotados pela empresa. Reduz custos operacionais de suporte e viabiliza fluxos autônomos de ponta a ponta sem criar silos de informação.

* **Documentação Pública:** [ServiceNow & Google Cloud](https://newsroom.servicenow.com/press-releases/details/2026/ServiceNow-and-Google-Cloud-advance-agentic-AI-for-industry-workflows/default.aspx)

---

### Workspace Connectors v2 com Suporte a Ações no Docs, Sheets e Slides

Lançamento dos novos conectores de segunda geração (v2) para Google Drive, Gmail, Google Calendar e Google Chat dentro do Gemini Enterprise App (Gemini for business). Desenvolvidos com base na arquitetura de servidores remotos de MCP (Remote Model Context Protocol — rMCP), os conectores oferecem autenticação gerenciada via OAuth pelo Google Cloud e novas ações de edição e leitura nativas para documentos do Google Docs, planilhas do Google Sheets e apresentações do Google Slides.

**Por que isso importa:** Permite que colaboradores executem tarefas complexas de escritório e análise documental em linguagem natural com segurança de dados corporativa e respeitando os privilégios nativos de acesso do Google Workspace.

* **Documentação Pública:** [Supported actions overview](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/create-data-store#supported_actions) • [Google Drive connector documentation](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/gdrive) • [Gmail connector documentation](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/gmail) • [Google Calendar connector documentation](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/gcal) • [Google Chat connector documentation](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/gchat)

---

### Gemini Enterprise: Conectividade VPC e Egress com IP Estático para Servidores MCP Customizados (GA)

Disponibilidade Geral (**GA**) para configuração de conectividade com **Virtual Private Cloud (VPC)** em conectores de dados baseados em servidores MCP personalizados, roteando o tráfego de saída de ferramentas pelo Agent Gateway (suportado em `us-central1` e `europe-west1`). Permite hospedar servidores MCP privados dentro da rede VPC corporativa através de anexos de rede do Private Service Connect (PSC) e templates de conectividade, bem como rotear tráfego para servidores MCP públicos via Cloud NAT com endereços IP externos estáticos para atender a allowlists rígidas de firewall corporativo.

**Por que isso importa:** Elimina os gargalos de segurança de rede para adoção de agentes corporativos, viabilizando que o Gemini Enterprise acesse bases de dados locais e microsserviços privados sob total isolamento de perímetro de rede.

* **Documentação Pública:** [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#October_27_2026) • [Configurar Servidor MCP Customizado](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/set-up-custom-mcp-server)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./enterprise_app_2026_10_26.md)
