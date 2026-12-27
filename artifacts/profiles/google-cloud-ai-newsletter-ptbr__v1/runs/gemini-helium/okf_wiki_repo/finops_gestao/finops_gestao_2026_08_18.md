---
type: Referência de FinOps e Licenciamento
title: FinOps e Gestão de Modelos — 2026-08-18
description: 'Edição 2026-08-18 (5 itens) em FinOps e Gestão de Modelos: Acesso e
  Configuração de Ferramentas de Desenvolvedor de IA ; Gemini 3.6 Flash em Multi-regiões
  US e EU (General Availabil; Controle de Disponibilidade do Gemini'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-08-18T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-08-18T10:05:00Z'
sources:
- id: newsletter-2026-08-18
  resource: https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-overview
  title: Boletim Google Cloud AI (2026-08-18)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-18T10:00:00Z'
tags:
- edicao-2026-08-18
- finops_gestao
- newsletter
- pt-br
x-newsletter-edition: '2026-08-18'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## FinOps e Gestão de Modelos — Edição 2026-08-18

### Acesso e Configuração de Ferramentas de Desenvolvedor de IA (General Availability - GA)

As **ferramentas de desenvolvedor de IA (AI developer tools)** estão agora em GA para as edições Standard, Plus e Pay-as-you-go associadas a uma conta faturada. Este lançamento unifica o acesso ao **Antigravity 2.0**, **Antigravity CLI** e ao **Android Studio**.

**Recursos-chave:**
• **Controles Administrativos:** Ativação/desativação de ferramentas, políticas de segurança de arquivos/comandos de terminal e gestão de modelos no console Google Cloud.
• **Painel de Métricas de Uso:** Monitoramento de adoção, usuários ativos, consumo de tokens e volumes de chamadas de API com integração ao Cloud Monitoring e Cloud Logging.
• O controle de acessos pode ser realizado de forma granular por meio de papéis personalizados do IAM (Custom IAM roles).

* **Documentação Pública:** [Visão Geral das Ferramentas](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-overview) • [Configurar Definições](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-settings) • [Criar Papéis Customizados IAM](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-creating-custom-roles) • [Visualizar Métricas](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-metrics)

---

### Gemini 3.6 Flash em Multi-regiões US e EU (General Availability - GA)

O **Gemini 3.6 Flash** está agora em **Disponibilidade Geral (GA)** nas multi-regiões **us** e **eu**, dispensando lista de permissões para uso na multi-região **us**.

**Por que isso importa:** Se um administrador já havia ativado o modelo anteriormente aceitando o aviso de roteamento fora da região, o tráfego agora será automaticamente direcionado para a localização física correta (**us** ou **eu**) sem necessidade de qualquer ação. Em regiões não suportadas, a ativação ainda é possível através do roteamento para o endpoint **global** (com aviso de perda de residência de dados locais).

* **Documentação Pública:** [Gerenciamento de Recursos Web App](https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features) • [Residência de Dados para Standard e Plus](https://docs.cloud.google.com/gemini/enterprise/docs/locations)

---

### Controle de Disponibilidade do Gemini 3.7 Flash (General Availability - GA)

Administradores do Gemini Enterprise no console do Google Cloud agora possuem controle de alternância para disponibilizar o **Gemini 3.7 Flash** aos usuários no aplicativo web.

**Por que isso importa:** Oferece suporte nativo às regiões global, us e eu. Em regiões geográficas que ainda não suportam nativamente o modelo, é possível habilitá-lo ao aceitar um aviso técnico indicando o redirecionamento do tráfego para a região **global** (o que suspende os termos de residência de dados locais para a requisição correspondente).

* **Documentação Pública:** [Gerenciamento de Recursos Web App](https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features) • [Residência de Dados Standard e Plus](https://docs.cloud.google.com/gemini/enterprise/docs/locations)

---

### Registro de Agentes A2UI e A2A com Suporte a A2UI v0.9 (General Availability - GA)

Administradores agora podem registrar e gerenciar de forma integrada agentes que utilizam o protocolo **Agent to UI (A2UI)**, para a criação de interfaces ricas, e o protocolo **Agent2Agent (A2A)**, para a comunicação orquestrada entre os agentes do ecossistema.

**Por que isso importa:** Além da GA, o recurso traz suporte nativo para a versão **A2UI v0.9** (que apresenta componentes modernos baseados no **Material Design**), mantendo a compatibilidade ativa com a versão v0.8.

* **Documentação Pública:** [O que é A2UI](https://a2ui.org/introduction/what-is-a2ui/) • [Protocolo A2A](https://a2a-protocol.org/) • [Registro de Agentes A2UI e A2A](https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/register-and-manage-an-a2ui-agent) • [Galeria de Componentes A2UI](https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/a2ui-component-gallery-reference) • [Tutorial: Agente no Cloud Run](https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/tutorial-host-agent-cloud-run)

---

### Solução AlphaEvolve HPC para Otimização de Código (Lançamento)

O **AlphaEvolve HPC** fornece uma infraestrutura distribuída e conteinerizada altamente robusta no Google Cloud, especificamente construída para a execução de experimentos massivos de otimização evolutiva de código.

**Por que isso importa:** É a solução perfeita quando as avaliações de engenharia exigem hardware especializado de computação de alta performance (HPC) que excede os limites de recursos de uma máquina física isolada.

* **Documentação Pública:** [Uso do AlphaEvolve HPC](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/developer-guide/use-alphaevolve-hpc)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./finops_gestao_2026_08_08.md)
