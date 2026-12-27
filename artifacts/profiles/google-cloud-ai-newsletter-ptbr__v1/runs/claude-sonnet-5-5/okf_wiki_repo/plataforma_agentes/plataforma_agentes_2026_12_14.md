---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-12-14
description: 'Edição 2026-12-14 (3 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Avaliação de Agentes em Sandboxes Harbor (Public Preview); Google Cloud Managed
  Lustre no GKE para Treinamento de IA e ; BigQuery AI: Semantic'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-12-14T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-12-14T10:05:00Z'
sources:
- id: newsletter-2026-12-14
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview
  title: Boletim Google Cloud AI (2026-12-14)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-14T10:00:00Z'
tags:
- edicao-2026-12-14
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-12-14'
x-newsletter-language: pt-BR
x-newsletter-item-count: 3
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-12-14

### Avaliação de Agentes em Sandboxes Harbor (Public Preview)

O serviço de avaliação de agentes da Gemini Enterprise Agent Platform agora executa tarefas multietapas em **ambientes isolados de contêineres temporários (Sandboxes Harbor)**, gerenciados diretamente no projeto Google Cloud do cliente. Suporta execução de comandos em terminal shell, manipulação de arquivos, navegação web e chamada a ferramentas corporativas. Avalia trajetórias completas com métricas automatizadas de qualidade (`coding_quality_v1`) e conformidade. **Por que isso importa:** Permite que equipes de engenharia testem e certifiquem agentes autônomos em esteiras de homologação antes do deploy em produção, prevenindo comportamentos destrutivos ou vazamento de contexto.

* **Documentação Pública:** [Visão Geral de Avaliação de Agentes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview)

---

### Google Cloud Managed Lustre no GKE para Treinamento de IA e Cache KV Distribuído (GA)

Disponibilidade Geral do driver CSI de **Managed Lustre no Google Kubernetes Engine (GKE)** para cargas de trabalho de IA generativa em larga escala. Entrega até **10 TB/s de taxa de transferência linear**, viabilizando escrita e restauração de checkpoints de modelos com múltiplos terabytes em segundos através do paralelismo do sistema de arquivos POSIX. Elimina o tempo de ociosidade de aceleradores em nós preemptíveis (*Spot GPUs* e Cloud TPUs) reduzindo janelas de recuperação para menos de 5 minutos, além de operar como camada compartilhada de baixa latência para descarregamento de cache KV (*KV Cache offloading*) em inferências de contexto ultra-longo. **Por que isso importa:** Maximiza o aproveitamento de instâncias Spot de GPU com economia de até 70% a 80%, evitando travamentos por gargalos de I/O em pipelines distribuídos de treinamento e inferência.

* **Documentação Pública:** [Blog Oficial Managed Lustre no GKE](https://cloud.google.com/blog/products/containers-kubernetes/ai-training-and-kv-cache-inference-on-gke-with-managed-lustre)

---

### BigQuery AI: Semantic Reranking Nativo em SQL (GA)

Disponibilidade Geral (**GA**) do reordenador semântico integrado ao BigQuery em chamadas nativas GoogleSQL. Permite executar arquiteturas de busca em dois estágios diretamente em SQL ativando o parâmetro `rerank => TRUE` na função `AI.SEARCH` ou utilizando a função de tabela `AI.RANK`. Utiliza o modelo gerenciado `semantic-ranker-default-005` para avaliar a relevância profunda do par consulta-documento, capturando intenções contextuais que busca vetorial pura ignora. Suporta particionamento por entidades corporativas e controle estrito de cotas. **Por que isso importa:** Elimina a necessidade de manter microsserviços externos de reordenação em Python ou bancos vetoriais dedicados, simplificando a arquitetura de RAG com a governança e a segurança nativas do BigQuery.

* **Documentação Pública:** [Documentação Oficial BigQuery AI Search](https://docs.cloud.google.com/bigquery/docs/vector-search-intro#semantic-rerank)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_12_08.md)
