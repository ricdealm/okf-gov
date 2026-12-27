---
type: Atualização de Produto Corporativo
title: Gemini Enterprise App e Conectores — 2026-08-08
description: 'Edição 2026-08-08 (5 itens) em Gemini Enterprise App e Conectores: Google
  Antigravity no Gemini Enterprise; Extensões de IDE do Google Antigravity (Rollout
  Gradual); Recurso de Habilidades (Skills Feature) (GA)'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-08-08T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-08-08T10:05:00Z'
sources:
- id: newsletter-2026-08-08
  resource: https://antigravity.google/docs/enterprise
  title: Boletim Google Cloud AI (2026-08-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-08T10:00:00Z'
tags:
- edicao-2026-08-08
- enterprise_app
- newsletter
- pt-br
x-newsletter-edition: '2026-08-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## Gemini Enterprise App e Conectores — Edição 2026-08-08

### Google Antigravity no Gemini Enterprise

O **Antigravity (AGY)** agora faz parte das assinaturas do Gemini Enterprise, unificando uma plataforma de desenvolvimento focada em agentes e governança corporativa sob o mesmo contrato.

**Por que isso importa:** Simplifica a contratação de ferramentas de IA para desenvolvimento de software corporativo. Inclui uma cota básica de desenvolvedor por licença (**$10** na Standard e **$15** na Plus) combinada (*pooled*) por usuário por edição dentro de um mesmo projeto.

* **Documentação Pública:** [AGY Enterprise](https://antigravity.google/docs/enterprise)

---

### Extensões de IDE do Google Antigravity (Rollout Gradual)

Integra o suporte à escrita de código inteligente do Antigravity às principais ferramentas de desenvolvimento do mercado corporativo.

**Por que isso importa:** Traz assistência de IA em nível de agentes nativamente para a ferramenta que o desenvolvedor já utiliza, economizando tempo e evitando a troca constante de contextos e janelas.

**Cronograma:**
• **VS Code:** A partir de **12 de Agosto de 2026**.
• **Visual Studio:** Planejado para **~12 de Agosto de 2026**.
• **IntelliJ / Outras IDEs (via ACP):** A partir de **14 de Agosto de 2026** (versão 1.54.1 ativa).
• **Android Studio:** Preview do MVP em **Agosto de 2026**.

* **Documentação Pública:** [Documentação Oficial Antigravity](https://antigravity.google/docs)

---

### Recurso de Habilidades (Skills Feature) (GA)

Funcionalidade que permite criar pastas contendo instruções personalizadas, regras e scripts para "ensinar" ao Gemini como a sua organização trabalha.

**Por que isso importa:** Introduz alta **componibilidade** (aplicação de múltiplas habilidades em uma mesma sessão), **portabilidade** (formato aberto e reutilizável em múltiplos agentes) e execução **sob demanda** (o Gemini lê os arquivos apenas se necessário).

*Nota de administração:* O recurso vem desligado ("OFF") por padrão, exigindo ativação manual de um administrador no painel. Projetos ativos durante o programa de acesso antecipado (EAP) permanecerão ligados.

* **Documentação Pública:** [Documentação de Habilidades](https://docs.cloud.google.com/gemini/enterprise/docs/skills)

---

### Conexão de Servidores MCP Personalizados (GA)

Capacidade de conectar servidores privados baseados no padrão **Model Context Protocol (MCP)** diretamente ao Gemini Enterprise.

**Por que isso importa:** Garante acesso seguro e centralizado do Gemini a repositórios de dados internos, bases de conhecimento locais e ferramentas terceiras compatíveis com MCP.

*Nota de administração:* O recurso vem desativado ("OFF") por padrão no console. Administradores de Políticas Organizacionais devem remover explicitamente a restrição no painel organizacional para habilitá-lo.

* **Documentação Pública:** [Configurar Servidor MCP Customizado](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/set-up-custom-mcp-server) • [Substituir Restrição Organizacional](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/override-constraint-for-custom-mcp-data-stores)

---

### Novos Conectores de Dados e Suporte a Novas Ações (Public Preview)

Massiva ampliação de canais corporativos e bases de dados para fundamentação (*grounding*).

**Fontes Integradas:** Attio, Cohesity, Descript, Fiscal.ai, Gamma, iManage, Moody's, NetDocuments, Nexla, Oracle NetSuite, Pylon, S&P Global (Deterministic Retrieval), Sanity, Supabase, Supermetrics, SurveyMonkey e Wix.

**Nova Ação Integrada (Freshservice):** Agora é possível solicitar que os agentes realizem de forma nativa e automatizada a criação de notas de tickets (*Create ticket notes*).

* **Documentação Pública:** [Conectar Fontes de Terceiros](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-third-party-data-source) • [Documentação Oracle NetSuite](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/oracle_netsuite) • [Documentação Supabase](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/supabase) • [Documentação Freshservice](https://docs.cloud.google.com/gemini/enterprise/docs/freshservice)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./enterprise_app_2026_08_01.md)
