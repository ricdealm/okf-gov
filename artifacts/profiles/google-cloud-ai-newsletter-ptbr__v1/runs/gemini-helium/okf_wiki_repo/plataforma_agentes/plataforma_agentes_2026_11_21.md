---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-11-21
description: 'Edição 2026-11-21 (9 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Deferred Tier para Autonomous Agent Scheduling em GA; Deferred Tier na Interactions
  API em GA; Agent Gateway for GKE em Preview'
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/efficiency/autonomous-scheduling
  title: Boletim Google Cloud AI (2026-11-21)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-21T10:00:00Z'
tags:
- edicao-2026-11-21
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-11-21'
x-newsletter-language: pt-BR
x-newsletter-item-count: 9
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-11-21

### Deferred Tier para Autonomous Agent Scheduling em GA

Disponibilidade Geral (**GA**) do nível de serviço diferido (*Deferred Tier*) com suporte estendido para agentes criados com o Agent Development Kit (ADK v2.10.0+) e o Gemini Deep Research Agent. Permite enfileirar tarefas agênticas complexas e assíncronas aproveitando capacidade ociosa global em até 24 horas por turno com **50% de desconto sobre a precificação PayGo Standard** em ambientes Agent Runtime, Cloud Run e GKE.

**Por que isso importa:** Reduz pela metade os custos de processamento para auditorias noturnas de código, geração massiva de relatórios de conformidade e pesquisas regulatórias profundas.

* **Documentação Pública:** [Documentação Autonomous Scheduling](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/efficiency/autonomous-scheduling) • [Documentação Deferred Tier](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deferred-tier) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_17_2026)

---

### Deferred Tier na Interactions API em GA

O parâmetro `service_tier="deferred"` está em Disponibilidade Geral (**GA**) no endpoint global da Interactions API. Inclui SLA de processamento em até 24 horas, desconto de 50% no custo de inferência e persistência automática de estado de conversação por até 7 dias via `previous_interaction_id`.

**Por que isso importa:** Permite encadear chamadas de ferramentas e interações complexas de múltiplos turnos com custos de processamento em lote (*batch*), sem quebrar a lógica de estado do agente.

* **Documentação Pública:** [Documentação Deferred Tier](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deferred-tier) • [Documentação Interactions API](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/interactions) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_17_2026)

---

### Agent Gateway for GKE em Preview

Lançamento do **Agent Gateway for GKE** em Preview para clusters no Google Kubernetes Engine (versão 1.37.2-gke.1042000+ nas regiões `us-central1` e `europe-west1`). Atua como plano de controle e proxy de gerenciamento centralizado para inspecionar, policiar e rotear todo o tráfego que entra, sai e trafega entre agentes corporativos implantados em contêineres GKE.

**Por que isso importa:** Resolve o desafio crítico de governança e visibilidade em clusters corporativos de microsserviços agênticos, permitindo aplicar políticas de segurança de rede, logging e controle de tráfego sem reescrever o código dos agentes.

* **Documentação Pública:** [Documentação Agent Gateway for GKE](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/gke-overview) • [Cloud Blog: Expanded Agent Governance](https://cloud.google.com/blog/topics/ai-infrastructure/introducing-agent-compute-engine-and-expanded-agent-governance) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_12_2026)

---

### Agent Gateway for Cloud Run em Preview (Saída Governada Zero-Code)

Lançamento em Preview do suporte ao **Agent Gateway para o Cloud Run**. A instância de *Secure Web Proxy* (SWP) do cliente passa a atuar como um Agent Gateway autogerenciado para agentes hospedados no Cloud Run, inspecionando e governando todo o tráfego de saída (*egress*) para servidores MCP, modelos de IA, APIs externas e outros agentes **sem necessidade de alterar o código do agente**. O *Cloud Run ambient networking* (sidecar Envoy gerenciado por instância) captura o tráfego e aplica políticas de *Identity-Aware Proxy* (IAP) até o nível de ferramenta MCP específica e inspeção do **Model Armor** contra injeção de prompt e exfiltração de dados, com trilha de auditoria completa.

**Por que isso importa:** Permite que equipes de segurança e plataforma apliquem os mesmos controles de identidade, menor privilégio e proteção de conteúdo do GKE aos agentes *serverless* no Cloud Run, preservando a experiência de implantação rápida e *scale-to-zero*.

* **Documentação Pública:** [Documentação Agent Gateway for Cloud Run](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/cloud-run-overview) • [Guia de Segurança no Cloud Run](https://docs.cloud.google.com/run/docs/securing/agent-gateway-cloud-run) • [Cloud Blog: Expanded Agent Governance](https://cloud.google.com/blog/topics/ai-infrastructure/introducing-agent-compute-engine-and-expanded-agent-governance)

---

### Governança Multicloud com Agent Gateway para Cross-Cloud (Public Preview)

O Agent Gateway estende oficialmente a governança do Gemini Enterprise Agent Platform para agentes executados fora do Google Cloud (em AWS EKS, Microsoft Azure AKS, Red Hat OpenShift ou infraestrutura física local). Os agentes remotos são catalogados centralmente no Agent Registry e o tráfego é roteado por instâncias locais do Agent Gateway proxy, que aplicam salvaguardas de Model Armor, Cloud Logging e Cloud Trace unificados.

**Por que isso importa:** Permite que grandes corporações com ambientes de TI híbridos ou multicloud unifiquem a governança e conformidade regulatória de todos os seus agentes sob uma única console corporativa no Google Cloud.

* **Documentação Pública:** [Documentação Agent Gateway Cross-Cloud](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/governance/agent-gateway-cross-cloud/overview) • [Cloud Blog: Expanded Agent Governance](https://cloud.google.com/blog/topics/ai-infrastructure/introducing-agent-compute-engine-and-expanded-agent-governance) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_11_2026)

---

### Memory Bank como Recurso Top-Level de Plataforma em Public Preview

O **Memory Bank** agora é disponibilizado em Public Preview como um recurso autônomo de primeiro nível no Gemini Enterprise Agent Platform (`client.memory_banks`), desacoplado de instâncias específicas do Agent Engine. O recurso conta com ciclo de vida independente, políticas IAM dedicadas (`aiplatform.memoryBanks.*`), suporte a chaves gerenciadas pelo cliente (CMEK) e isolamento por VPC Service Controls.

**Por que isso importa:** Desacopla a memória de longo prazo do agente do seu runtime de execução. Equipes de engenharia podem compartilhar a mesma base de memória governada entre agentes distribuídos no Agent Engine, Cloud Run, GKE ou frameworks open-source (como LangGraph e ADK), sem precisar manter instâncias intermediárias dedicadas.

* **Documentação Pública:** [Documentação Oficial do Memory Bank](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank)

---

### Skills no Agent Registry em Disponibilidade Geral (GA)

O repositório **Skill Registry** atinge GA dentro do Agent Registry como repositório privado, seguro e de baixa latência para publicação, controle e versionamento de habilidades corporativas de agentes (*Skills*). Cada skill agrupa instruções estruturadas, código executável e metadados de execução, sendo gerenciada ao lado de agentes e servidores de protocolo MCP (*Model Context Protocol*).

**Por que isso importa:** Permite que agentes descubram e carreguem ferramentas e procedimentos dinamicamente em tempo de execução com base no objetivo da tarefa, otimizando o tamanho do prompt e aplicando governança granular sobre quais recursos cada agente tem permissão para acionar.

* **Documentação Pública:** Documentação pública não disponível no momento

---

### Protocolo A2UI 1.0 (Agent-to-User Interface) Open-Source Generative UI & SDKs (GA)

Lançamento oficial da versão estável 1.0 do protocolo open-source **A2UI** (*Agent-to-User Interface*) do Google. Em vez de injetar HTML ou JavaScript arbitrário e inseguro, os agentes geram descrições estruturadas que os clientes renderizam nativamente utilizando suas próprias bibliotecas confiáveis de design. A versão 1.0 traz renderizadores estáveis para React, Angular, Lit, Flutter e SwiftUI (iOS), SDKs para Python, TypeScript e Dart (*A2UI Express* e *Macros*), e suporte para registro de agentes A2UI no Gemini Enterprise hospedados no Cloud Run.

**Por que isso importa:** Permite construir experiências ricas e seguras de interface gerada por agentes (como formulários interativos, fluxos de aprovação de crédito e dashboards), eliminando riscos de segurança como injeção de script e reduzindo a latência de geração de UI.

* **Documentação Pública:** [Google Developers Blog: A2UI 1.0 GA](https://developers.googleblog.com/en/a2ui-10-build-delightful-fast-reliable-agentic-experiences/)

---

### Conectores do Data Cloud no Gemini Enterprise (BigQuery e AlloyDB) em Preview

Lançamento em Preview de conectores corporativos integrados para o **BigQuery** e **AlloyDB** no Gemini Enterprise. Permite que colaboradores realizem consultas analíticas avançadas e exploração de dados em linguagem natural diretamente no chat do assistente.

**Por que isso importa:** Elimina barreiras de dados entre áreas de negócio e data warehouses. Permite obter respostas embasadas (*grounded*) em petabytes de dados corporativos preservando as políticas de acesso do IAM e a governança do Dataplex.

* **Documentação Pública:** [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_12_2026)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_11_09.md)
