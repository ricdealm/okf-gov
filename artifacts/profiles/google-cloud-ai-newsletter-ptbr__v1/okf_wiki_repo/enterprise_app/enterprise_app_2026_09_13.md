---
type: Atualização de Produto Corporativo
title: Gemini Enterprise App e Conectores — 2026-09-13
description: 'Edição 2026-09-13 (4 itens) em Gemini Enterprise App e Conectores: Workflow
  Builder (GA); Criação e Gestão de Projetos (GA); Suporte a Menções de Canais e Conversas
  Multiturno no Slack'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-09-13T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-09-13T10:05:00Z'
sources:
- id: newsletter-2026-09-13
  resource: https://docs.cloud.google.com/gemini/enterprise/docs/workflow-builder
  title: Boletim Google Cloud AI (2026-09-13)
  author: Google Cloud AI Newsletter
  last_modified: '2026-09-13T10:00:00Z'
tags:
- edicao-2026-09-13
- enterprise_app
- newsletter
- pt-br
x-newsletter-edition: '2026-09-13'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Gemini Enterprise App e Conectores — Edição 2026-09-13

### Workflow Builder (GA)

Antigo *Agent Designer*, o Workflow Builder permite que usuários de negócios e TI criem automações de várias etapas diretamente no Gemini Enterprise para simplificar processos e conectar dados corporativos.

Recursos incluídos nesta liberação:
• **Workflows e execução sob demanda/agendada**: Crie fluxos automatizados multiturnos disparados via agendamento, manualmente ou por comandos `@mention` no chat.
• **Agentes de Chat**: Invoque agentes de conversação usando `@mention`.
• **Importação de Agentes**: Importe agentes criados via A2A e ADK para governança corporativa e gerenciamento centralizados.
• **Conectores corporativos**: Conexão nativa com ferramentas como Google Workspace (Gmail, Calendar, Chat, Drive) e 3P (Slack, Jira, ServiceNow, Confluence, Microsoft OneDrive, SharePoint, Outlook).
• **Galeria de Agentes aprimorada**: Facilidade na descoberta de agentes por filtros e palavras-chave.
• **Controles administrativos**: Administradores podem gerenciar centralizadamente recursos, agentes e fluxos no console Cloud.

• **Por que isso importa**: Democratiza a criação de automações avançadas em escala corporativa sem exigir códigos complexos de integração, conectando fluxos aos principais canais de trabalho e bases documentais do cliente.

* **Documentação Pública:** [Workflow Builder](https://docs.cloud.google.com/gemini/enterprise/docs/workflow-builder)

---

### Criação e Gestão de Projetos (GA)

Usuários agora podem criar e gerenciar projetos dedicados no aplicativo web do Gemini Enterprise, estabelecendo bases de conhecimento privadas para fins pessoais ou para colaboração em equipe.

• **Por que isso importa**: Permite fazer o upload de arquivos e interagir de forma totalmente privada e segura com o assistente, gerando respostas estritamente embasadas (*grounded*) nos arquivos locais do projeto ou em pesquisas web focadas. Os administradores do Gemini Enterprise devem ativar essa funcionalidade por meio da chave **Enable projects** no console do Google Cloud.

* **Documentação Pública:** [Criar e Gerenciar Projetos](https://docs.cloud.google.com/gemini/enterprise/docs/projects) • [Gerenciar Recursos do Web App](https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features)

---

### Suporte a Menções de Canais e Conversas Multiturno no Slack (GA)

O aplicativo oficial do Gemini Enterprise para Slack foi atualizado com melhorias de usabilidade essenciais:
• **Menções de canais (`@mention`)**: Interaja diretamente com o bot em canais ou threads de discussão. O app responde de modo privado para que você revise a resposta antes de compartilhá-la no canal.
• **Conversas Multiturno**: O bot lembra o contexto de sessões passadas em mensagens diretas (DMs), permitindo perguntas de acompanhamento ou refinamentos de respostas anteriores (com a opção de iniciar uma nova conversa clicando em **New chat**).

• **Por que isso importa**: Simplifica a colaboração em equipe diretamente no ambiente do Slack, garantindo maior controle de exibição com respostas privadas iniciais e mantendo um contexto contínuo em DMs.
• **Requisito**: Exige que o administrador do Slack reinstale o aplicativo e os usuários reautentiquem o conector.

* **Documentação Pública:** [Configurar Gemini Enterprise para Slack](https://docs.cloud.google.com/gemini/enterprise/docs/configure-slack-app#use-app) • [Instalar app do Gemini Enterprise no Slack](https://docs.cloud.google.com/gemini/enterprise/docs/configure-slack-app#install-app) • [Autorização de Usuário](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-existing-data-store#user_authorization)

---

### Conector Federado do Monday.com (GA)

Disponibilidade geral (GA) do conector de dados federados para o **Monday.com** no Gemini Enterprise.

• **Por que isso importa**: Permite que as equipes de negócios pesquisem diretamente nos quadros (*boards*), itens, atualizações e documentos do Monday.com a partir do assistente Gemini Enterprise App. O conteúdo serve como base de respostas (*grounding*) em tempo real de forma federada, eliminando custos e infraestruturas complexas de ingestão e replicação de dados em massa.

* **Documentação Pública:** [Configurar Monday Data Store](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/monday/set-up-data-store)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./enterprise_app_2026_08_18.md)
