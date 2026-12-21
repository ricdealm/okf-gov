---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-09-13
description: 'Edição 2026-09-13 (11 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Computer Use Sandbox (GA); Shell Execution Sandbox (GA); Bring Your Own Container
  / BYOC (GA)'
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/computer-use
  title: Boletim Google Cloud AI (2026-09-13)
  author: Google Cloud AI Newsletter
  last_modified: '2026-09-13T10:00:00Z'
tags:
- edicao-2026-09-13
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-09-13'
x-newsletter-language: pt-BR
x-newsletter-item-count: 11
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-09-13

### Computer Use Sandbox (GA)

Automação de navegador web de alta fidelidade via **Playwright** e **Chrome DevTools Protocol (CDP)**, capacitando agentes a navegar por interfaces de usuário (UIs) complexas, preencher formulários e interagir com aplicativos corporativos legados sem API.

• **Por que isso importa**: Permite automatizar de forma segura fluxos em sistemas legados, expandindo as possibilidades de integração do cliente corporativo. Oferece latência de inicialização sub-2s (P50: 1,27s; P90: 1,95s).

* **Documentação Pública:** [Documentação do Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/computer-use) • [Colab do Computer Use](https://colab.sandbox.google.com/drive/1Dxj8rWITsVyHleGhgnczm7XcqlG6MJxQ?resourcekey=0-xPGfzQorvc0w-dRvkxWvTA)

---

### Shell Execution Sandbox (GA)

Execução de terminal com estado (stateful) em ambientes de múltiplas linguagens (**Python, Node.js/JavaScript e bash**) com persistência em nível de sistema de arquivos (filesystem).

• **Por que isso importa**: Essencial para agentes de codificação e DevOps multiturno que exigem persistência local e execução robusta de linha de comando.

* **Documentação Pública:** [Documentação do Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/shell-sandbox-quickstart)

---

### Bring Your Own Container / BYOC (GA)

Implantação de sandboxes customizados a partir de **imagens de contêiner fornecidas pelo cliente**, com binários, bibliotecas e ferramentas específicas de terceiros sob isolamento seguro e gerenciado pelo Google.

• **Por que isso importa**: Oferece flexibilidade máxima para clientes usarem softwares legados ou dependências customizadas em sandboxes corporativos seguros.

* **Documentação Pública:** [Documentação do Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/custom-containers) • [Colab de BYOC/Snapshots](https://colab.sandbox.google.com/drive/1JcxqyQOwkovBQc-XbZDX41XRDIZXClN1?resourcekey=0-dxOjmGUcyy0vF-Xir2rolw)

---

### Snapshot API (GA)

Controle granular do ciclo de vida dos sandboxes para **pausar/retomar estados de execução**, bifurcar trajetórias e reverter estados anteriores sem custos com computação ociosa sempre ativa.

• **Por que isso importa**: Reduz drasticamente os custos ao evitar a manutenção de recursos ociosos caros e permite simular múltiplos caminhos de tomada de decisão de IA de forma barata.

* **Documentação Pública:** [Documentação do Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/manage-snapshots)

---

### Code Execution Sandbox (GA)

Ambiente de execução Python leve e endurecido (hardened) para suporte a loops de raciocínio multiturno e análise dinâmica de dados.

• **Por que isso importa**: Oferece um ambiente seguro e hermético para agentes rodarem scripts e cálculos matemáticos de alta complexidade sem expor a infraestrutura de rede corporativa.

* **Documentação Pública:** [Documentação do Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/code-execution-overview)

---

### Python SDK do Agent Platform v2.1.0 (GA)

Atualização da biblioteca de cliente Python (`google-cloud-agentplatform>=2.1.0`) trazendo suporte nativo para provisionamento e gestão simplificada de todos os sandboxes (**Computer Use, Shell e BYOC**).

• **Por que isso importa**: Fornece um caminho de código direto e integrado com o **Agent Development Kit (ADK)** para desenvolvedores corporativos implementarem os recursos com facilidade.

* **Documentação Pública:** [Lançamento no PyPI](https://pypi.org/project/google-cloud-agentplatform/)

---

### Faturamento Baseado em Requisição (Zero Idle Cost)

Modelo de faturamento sob demanda cobrado estritamente pelo tempo de processamento ativo de execução (**$0,085 por vCPU-hora** e **$0,009 por GiB-hora**).

• **Por que isso importa**: Elimina custos ocultos ou taxas de infraestrutura ociosa (Zero Idle Cost), garantindo que as empresas só paguem quando o agente estiver executando uma tarefa ativamente.

* **Documentação Pública:** [Documentação dos Custos](https://cloud.google.com/products/gemini-enterprise-agent-platform/pricing?e=48754805#agents)

---

### Inferência de IA via Pub/Sub SMTs (GA)

Integração direta do Cloud Pub/Sub com os modelos hospedados na Gemini Enterprise Agent Platform via **Single Message Transforms (SMTs)**. Permite aplicar inferência em tempo real sobre fluxos contínuos de mensagens de eventos e anexar as predições diretamente às mensagens antes do processamento downstream em ferramentas como BigQuery ou Bigtable.

• **Por que isso importa**: Simplifica drasticamente o design de sistemas de streaming de dados em tempo real (como sistemas de detecção de anomalias), removendo a necessidade de manter microsserviços intermediários ou filas personalizadas.

* **Documentação Pública:** [Documentação do Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt)

---

### Acesso Ampliado ao Pay-as-you-go e Ferramentas de IA Dev (Lançamento)

Assinatura da edição Pay-as-you-go do Gemini Enterprise e acesso às ferramentas de desenvolvimento de IA agora liberados para **todos os projetos vinculados a uma conta de faturamento (Invoiced Cloud Billing)**.

• **Por que isso importa**: Remove restrições anteriores que limitavam o acesso apenas a clientes pré-selecionados via e-mail corporativo, permitindo ampla adoção de ferramentas de desenvolvimento baseadas em IA no ecossistema Google Cloud.

* **Documentação Pública:** [Comparar Edições do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/editions) • [Visão Geral de Ferramentas de IA Dev](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-overview)

---

### Busca Semântica no Google Cloud Marketplace (Preview)

A busca por agentes no Google Cloud Marketplace agora suporta **busca semântica**, permitindo encontrar agentes descrevendo apenas sua funcionalidade (ex: "gerar relatórios" ou "traduzir textos") sem necessidade de termos de busca ou palavras-chave exatos.

• **Por que isso importa**: Facilita a descoberta e aquisição de agentes prontos para uso corporativo, simplificando os processos de seleção de soluções para equipes de TI e de negócios.

* **Documentação Pública:** [Registrar e Gerenciar Agentes do Marketplace](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-marketplace-agents)

---

### Múltiplas Instâncias de Agent Registry no Agent Gateway (GA)

O Agent Gateway agora permite associar até duas instâncias do **Agent Registry** (sendo uma delas um registro global e a outra um registro regional ou multi-regional) com uma única instância do Agent Gateway.

• **Por que isso importa**: Oferece flexibilidade incomparável na governança de agentes. A TI corporativa pode estabelecer políticas e segurança globais centralizadas, ao mesmo tempo que permite aos departamentos locais registrar recursos de destino regionais de forma ágil e independente.

* **Documentação Pública:** [Registrar Agentes e Recursos de Destino](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-agent-gateway#agent-registry)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_08_18.md)
