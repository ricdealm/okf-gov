---
type: Atualização de Produto Corporativo
title: Gemini Enterprise App e Conectores — 2026-09-22
description: 'Edição 2026-09-22 (4 itens) em Gemini Enterprise App e Conectores: Transferência
  de Propriedade de Agentes Compartilhados (GA); Liderança no Quadrante Mágico do
  Gartner para Assistentes de; Entrada de Voz na Caixa de Cha'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-09-22T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-09-22T10:05:00Z'
sources:
- id: newsletter-2026-09-22
  resource: https://docs.cloud.google.com/gemini/enterprise/docs/share-custom-agents#transfer-ownership
  title: Boletim Google Cloud AI (2026-09-22)
  author: Google Cloud AI Newsletter
  last_modified: '2026-09-22T10:00:00Z'
tags:
- edicao-2026-09-22
- enterprise_app
- newsletter
- pt-br
x-newsletter-edition: '2026-09-22'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Gemini Enterprise App e Conectores — Edição 2026-09-22

### Transferência de Propriedade de Agentes Compartilhados (GA)

Administradores podem agora transferir a propriedade de agentes compartilhados criados por colaboradores para si mesmos ou para outros usuários através do console do Google Cloud.

**Regras de governança:**
• **Restrito a Administradores:** Requer a role Gemini Enterprise Admin (`roles/discoveryengine.agentspaceAdmin` ou `roles/discoveryengine.admin`).
• **Apenas Agentes Compartilhados:** A transferência de propriedade não suporta agentes privados.
• **Proprietário Único:** O agente passa a ter um único novo dono. O proprietário anterior é mantido como usuário comum com a role `agentUser`.
• **Gatilhos Desabilitados:** Gatilhos de agendamento ou de eventos são pausados na transferência e devem ser reativados manualmente pelo novo proprietário.
• **Suporte de Identidade:** Aceita contas Google padrão (e-mail) ou identificadores do Workforce Identity Federation (WIF).

**Por que isso importa:** Garante a continuidade operacional das soluções de IA ao evitar agentes "órfãos" quando colaboradores mudam de equipe ou saem da empresa.

* **Documentação Pública:** [Transferir Propriedade do Agente](https://docs.cloud.google.com/gemini/enterprise/docs/share-custom-agents#transfer-ownership)

---

### Liderança no Quadrante Mágico do Gartner para Assistentes de IA Corporativos (Reconhecimento)

O Google foi classificado como forte **Líder no Quadrante Mágico inaugural do Gartner para Assistentes de IA Corporativos**, destacando sua força equilibrada em Integridade de Visão e Capacidade de Execução.

**Destaques do relatório:**
• Destaque para nossa diferenciação de pilha completa (*full-stack*), governança corporativa unificada e abordagem de plataforma integrada.
• O **Gemini Enterprise App foi eleito o nº 1** para o cenário de Trabalho Geral de Conhecimento Pessoal (*General Personal Knowledge Work*) no relatório de Capacidades Críticas.

**Por que isso importa:** Validação analítica de prestígio que serve como poderosa ferramenta comercial para comprovar a maturidade e a liderança absoluta de nossa solução frente aos concorrentes do mercado.

* **Documentação Pública:** [Relatório Oficial do Gartner](https://www.gartner.com/doc/reprints?id=00ThR00000DzCBmUAN&ct=260908&st=sb) • [Blog de Anúncio de Liderança](https://cloud.google.com/blog/products/ai-machine-learning/google-is-a-leader-in-2026-gartner-magic-quadrant-for-enterprise-ai-assistants?e=48754805) • [Página de Captura de Leads (Gated)](https://cloud.google.com/resources/content/2026-gartner-magic-quadrant-enterprise-ai-assistants?e=48754805)

---

### Entrada de Voz na Caixa de Chat (GA - Desativado por Padrão)

Possibilidade de interagir com o Gemini Enterprise utilizando comandos e prompts de voz.

**Como funciona:**
• Botão de microfone dedicado para gravação rápida.
• Permite revisar e editar a transcrição gerada antes do envio oficial do prompt.
• Requer ativação administrativa no console do Google Cloud, marcando a opção **Enable speech-to-text** (desativada por padrão).

**Por que isso importa:** Eleva os padrões de acessibilidade e agilidade de uso no app de bate-papo, poupando tempo na escrita de prompts longos.

* **Documentação Pública:** [Gerenciar Recursos do Web App](https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features) • [Conversar com o Assistente](https://docs.cloud.google.com/gemini/enterprise/docs/assistant-chat) • [Notas de Lançamento (Setembro de 2026)](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#September_17_2026)

---

### Suporte a Novas Ações para Conectores Microsoft (Public Preview)

Lançamento de novas ações em Public Preview para enriquecer a automação de fluxos de trabalho usando conectores de dados Microsoft.

**Ações por serviço:**
• **Microsoft OneDrive:** Copiar pasta, mover arquivo/pasta, renomear arquivo/pasta, compartilhar arquivo/pasta e atualizar propriedades.
• **Microsoft Outlook:** Criar calendário, responder RSVP para eventos e atualizar calendário.
• **Microsoft SharePoint:** Criar item de lista, descartar check-out de documento, ler campos/itens, listar coleções, compartilhar recurso, atualizar propriedades, listas, itens e páginas.
• **Microsoft Teams:** Gerenciar membros em canais, criar canais/chats/agendamentos/folgas e atualizar mensagens, canais, chats ou registros de folga.

**Por que isso importa:** Possibilita que os agentes corporativos realizem ações diretas e automatizadas no ecossistema SaaS da Microsoft, indo muito além da simples leitura de dados para Grounding.

* **Documentação Pública:** [Conectar Fonte de Dados de Terceiros](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-third-party-data-source) • [Conector MS OneDrive](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/ms-onedrive) • [Conector MS Outlook](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/ms-outlook) • [Conector MS SharePoint](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/ms-sharepoint) • [Conector MS Teams](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/ms-teams)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./enterprise_app_2026_09_13.md)
