---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-12-08
description: 'Edição 2026-12-08 (4 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Application Load Balancer (ALB) como Agent Gateway (Preview); Agent Learning Platform:
  Aprendizado Contínuo para Agentes C; Neo4j Agent no Gem'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-12-08T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-12-08T10:05:00Z'
sources:
- id: newsletter-2026-12-08
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview
  title: Boletim Google Cloud AI (2026-12-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-08T10:00:00Z'
tags:
- edicao-2026-12-08
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-12-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-12-08

### Application Load Balancer (ALB) como Agent Gateway (Preview)

O **Application Load Balancer (ALB)** regional (externo e interno) do Google Cloud agora pode atuar oficialmente como **Agent Gateway** nas regiões `us-central1` e `europe-west1`.

• **Plano de Controle Centralizado:** Atua como proxy corporativo de terminação e roteamento para todo o tráfego que entra, sai e trafega entre agentes corporativos e servidores de protocolo MCP (*Model Context Protocol*).
• **Segurança e Governança:** Aplica políticas unificadas de autenticação IAM, isolamento de rede via VPC Service Controls e guardrails de IA diretamente na camada de borda de rede.

**Por que isso importa:** Resolve o desafio de governança de rede para grandes corporações, permitindo padronizar o acesso, roteamento e inspeção de agentes sem exigir alterações no código das aplicações.

* **Documentação Pública:** [Visão Geral do Agent Gateway](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview)

---

### Agent Learning Platform: Aprendizado Contínuo para Agentes Corporativos (Private Preview)

Lançamento em Private Preview da **Agent Learning Platform**, solução gerenciada do Google Cloud para aprendizado contínuo (*continual learning*) de agentes autônomos em produção (atendimento a clientes, operações internas e agentes de engenharia de software).

• **Agnóstica a Frameworks e Runtimes:** Conecta agentes executados no Cloud Run, Google Kubernetes Engine (GKE), Agent Engine, Google ADK, LangGraph e os principais agentes de codificação do mercado.
• **Fronteira Estrita de Isolamento de Dados:** Trajetórias de execução, logs de raciocínio e dados brutos permanecem 100% armazenados dentro do BigQuery e Cloud Storage do próprio cliente (regiões US ou EU). Não há retenção externa nem uso de dados corporativos para treinamento de modelos de fundação.
• **Otimização Contínua de Frota (*Fleet-Wide*):** Converte as execuções reais do dia a dia em loops de aprimoramento contínuo, detectando proativamente falhas sistêmicas, ferramentas quebradas, loops repetitivos e gerando versões aprimoradas de prompts e skills.
• **Acesso no Private Preview:** Sem custos de plataforma ou cobrança de tokens de modelos durante o programa de adoção antecipada.

**Caso queira participar do Private Preview, por favor, me deixe saber.**

**Por que isso importa:** Resolve o maior desafio operacional de agentes em escala: a estagnação do desempenho pós-lançamento. Garante que os agentes corporativos evoluam de forma autônoma e segura sem colocar em risco a privacidade de dados.

---

### Neo4j Agent no Gemini Enterprise: Grafos de Conhecimento e Camada de Contexto Cross-System

Disponibilização do **Neo4j Agent** no Google Cloud Marketplace para integração nativa como camada de contexto e conhecimento estruturado (*Knowledge Graphs — KG*) no Gemini Enterprise.

• **Contexto Relacional entre Aplicações:** Conecta sistemas corporativos distintos (Salesforce, SAP, Workday, ServiceNow) mapeando entidades, dependências e relacionamentos em formato de grafo.
• **Orquestração Multiagente sem Alucinações:** Fornece aos fluxos de trabalho multiagente do Gemini Enterprise a topologia completa de contas, pessoas e processos de negócios.
• **Raciocínio Baseado em Grafo:** Transforma linguagem natural em consultas agênticas que navegam conexões complexas entre sistemas sem exigir pipelines frágeis de vetorização isolada.

**Por que isso importa:** Elimina os silos de contexto entre departamentos e sistemas legados. Permite que agentes corporativos executem decisões operacionais de ponta a ponta com rigor fático, eliminando alucinações em tarefas cross-system.

* **Documentação Pública:** [Google Cloud Blog: Neo4j Agent no Gemini](https://cloud.google.com/blog/products/ai-machine-learning/add-knowledge-graphs-to-your-context-layer-in-gemini-with-the-neo4j-agent)

---

### Managed Lustre no GKE: Aceleração de Treinamento e Inferência com KV Cache Distribuído (GA)

Lançamento da integração nativa do **Google Cloud Managed Lustre** no Google Kubernetes Engine (GKE) via driver de interface de armazenamento em contêiner (*Container Storage Interface — CSI*).

• **Eliminação de Gargalos de I/O:** Desenvolvido em parceria com a DDN, entrega até **10 TB/s de throughput linear** e espaço de nomes compatível com POSIX de até 80,1 PiB.
• **KV Cache Distribuído em Inferência:** Permite que clusters de Unidades de Processamento Tensorial (*Tensor Processing Units — TPUs*) e GPUs compartilhem o cache chave-valor (*Key-Value — KV*) de modelos long-context entre nós, evitando recomputação cara de milhões de tokens de contexto.
• **Restauração Instantânea de Checkpoints:** Reduz o tempo de restauração de checkpoints de modelos terabyte de minutos para segundos, viabilizando uso resiliente de instâncias preemptíveis (*Spot VMs*).
• **Ganhos de Desempenho:** Aumenta o throughput efetivo de dados em até 5x e eleva a utilização útil de aceleradores em até 70%.

**Por que isso importa:** Remove o gargalo de movimentação de dados em clusters de inteligência artificial de alta densidade. Viabiliza treinamento distribuído em larga escala e reduz drasticamente os custos operacionais de inferência em modelos de contexto longo.

* **Documentação Pública:** [Google Cloud Blog: Managed Lustre no GKE](https://cloud.google.com/blog/products/containers-kubernetes/ai-training-and-kv-cache-inference-on-gke-with-managed-lustre)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_11_30.md)
