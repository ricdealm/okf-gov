---
type: Diretriz de Segurança e Governança
title: Segurança e Governança de IA — 2026-11-21
description: 'Edição 2026-11-21 (3 itens) em Segurança e Governança de IA: Rótulos
  de Identificador de Segurança do Usuário Final (End-; Governança Semântica Cross-Project
  (Arquitetura Hub-and-Spok; Gemini 4 Hydrogen no CodeMender (Pr'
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_11_2026
  title: Boletim Google Cloud AI (2026-11-21)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-21T10:00:00Z'
tags:
- edicao-2026-11-21
- newsletter
- pt-br
- seguranca_governanca
x-newsletter-edition: '2026-11-21'
x-newsletter-language: pt-BR
x-newsletter-item-count: 3
---

## Segurança e Governança de IA — Edição 2026-11-21

### Rótulos de Identificador de Segurança do Usuário Final (End-User Safety Identifier Labels) em GA

O Gemini Enterprise Agent Platform agora suporta parâmetros de cabeçalho `safety_identifier` em requisições de API para Gemini e Veo. O rótulo identifica de forma desidentificada o usuário final que originou a requisição no aplicativo cliente.

**Por que isso importa:** Essencial para aplicações multiusuário (*multi-tenant*), portais de clientes e serviços bancários, permitindo que os sistemas de monitoramento de abuso identifiquem e restrinjam apenas usuários ofensores pontuais sem bloquear o tráfego ou suspender o projeto corporativo como um todo.

* **Documentação Pública:** [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_11_2026)

---

### Governança Semântica Cross-Project (Arquitetura Hub-and-Spoke com `AGENT_MANAGEMENT`)

Implementação de suporte para aplicação de políticas de governança semântica entre múltiplos projetos do Google Cloud através da capacidade `AGENT_MANAGEMENT` no Resource Manager. Uma equipe central de segurança pode configurar políticas e restrições de agentes em um projeto central (*hub*) e propagá-las compulsoriamente sobre múltiplos projetos de unidades de negócio (*spokes*).

**Por que isso importa:** Simplifica a administração de governança e segurança de IA em grandes organizações financeiras e corporações descentralizadas, eliminando a necessidade de replicar manualmente regras de segurança projeto por projeto.

* **Documentação Pública:** Documentação pública não disponível no momento

---

### Gemini 4 Hydrogen no CodeMender (Preview) e CodeMender v0.23.0 / v0.22.0 (GA)

O agente de segurança e reparo autônomo de código **CodeMender** agora suporta o modelo **Gemini 4 Hydrogen** em Preview via flag `--model gemini-4-hydrogen` nos comandos `cm find`, `cm verify` e `cm fix` (além do `Gemini 3.8 Flash` padrão). Adicionalmente, a versão **v0.23.0** (19/11) corrige o retorno de códigos de saída diferentes de zero (*non-zero exit codes*) no comando `cm find --diff` quando jobs de varredura falham em pipelines de CI/CD, somando-se aos limites operacionais (`--duration`/`--timeout`), exportação CSV e proteção contra injeção de prompt por caracteres invisíveis introduzidos na **v0.22.0** (16/11).

**Por que isso importa:** Combina a velocidade 2,5x superior e o raciocínio agêntico de fronteira do Gemini 4 Hydrogen com execução determinística e confiável em esteiras corporativas de Integração Contínua (CI/CD), acelerando a detecção e correção autônoma de vulnerabilidades em código.

* **Documentação Pública:** [Documentação CodeMender](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/codemender#specifying-the-model) • [Release Notes do Agent Platform (19/11)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_19_2026) • [Release Notes do Agent Platform (16/11)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_16_2026)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./seguranca_governanca_2026_11_09.md)
