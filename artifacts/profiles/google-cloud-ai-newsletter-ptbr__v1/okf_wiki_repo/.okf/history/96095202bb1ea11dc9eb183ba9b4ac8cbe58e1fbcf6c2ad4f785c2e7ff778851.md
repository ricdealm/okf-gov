---
type: Arquitetura de Plataforma e Dados
title: Plataforma de Agentes, Dados e Infraestrutura — 2026-08-08
description: 'Edição 2026-08-08 (5 itens) em Plataforma de Agentes, Dados e Infraestrutura:
  Limites Rígidos de Gastos (Spend Caps) (Public Preview); Google Distributed Cloud
  (GDC) para Soberania de Dados e IA ; Google Cloud Cortex Fra'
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
  resource: https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps
  title: Boletim Google Cloud AI (2026-08-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-08T10:00:00Z'
tags:
- edicao-2026-08-08
- newsletter
- plataforma_agentes
- pt-br
x-newsletter-edition: '2026-08-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## Plataforma de Agentes, Dados e Infraestrutura — Edição 2026-08-08

### Limites Rígidos de Gastos (Spend Caps) (Public Preview)

Introdução de limites de consumo rígidos (*hard stop*) nos orçamentos do Cloud Billing, aplicando-se de forma direta ao Gemini Enterprise Agent Platform.

**Por que isso importa:** Contorna uma das maiores objeções de FinOps para a adoção de planos baseados em consumo (*Pay-as-you-go*). Diferente dos orçamentos comuns (que apenas enviam avisos a 50% e 80%), o **Spend Cap** congela imediatamente novas requisições ao atingir **100% do orçamento**, protegendo a conta de gastos inflados ou códigos rodando em loop infinito. Nenhuma informação é apagada e requisições em trânsito são concluídas com segurança. Escopo mensal restrito a um serviço em um projeto.

* **Documentação Pública:** [Documentação Técnica de Spend Caps](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)

---

### Google Distributed Cloud (GDC) para Soberania de Dados e IA Híbrida (Anúncio)

Permite que empresas com restrições severas de conformidade implantem modelos de IA conectados ou totalmente isolados (*air-gapped*) locais para rodar IA avançada em ambientes ultra-seguros.

**Por que isso importa:** Soluciona o impasse de organizações altamente reguladas que precisam inovar em IA, mas enfrentavam barreiras regulatórias intransponíveis ou riscos geopolíticos. Pesquisas do relatório *2026 State of AI Infrastructure* mostram que **52% dos líderes de TI** estão adotando estratégias de nuvem híbrida para resolver essa dor.

* **Documentação Pública:** [Relatório State of AI Infrastructure](https://cloud.google.com/blog/topics/hybrid-cloud/state-of-ai-infrastructure-report-on-hybrid-cloud-and-gdc)

---

### Google Cloud Cortex Framework v7 (GA)

Lançamento oficial da versão 7, projetada para preparar e modernizar as arquiteturas de dados de clientes rumo a agentes de IA.

**Por que isso importa:** Permite que empresas criem, estendam e implantem produtos de dados confiáveis com facilidade e baixo custo operacional de infraestrutura. Inclui aceleradores específicos para bases de dados de origem **SAP** para alimentar casos de uso de IA generativa.

**Integração Nativa:** Conecta-se perfeitamente com BigQuery, Dataform, Dataplex Knowledge Catalog e o Gemini Enterprise Agent Platform.

* **Documentação Pública:** [Blog de Anúncio Cortex v7](https://cloud.google.com/blog/products/sap-google-cloud/cortex-framework-v7-power-ai-agents-with-sap-data-faster?e=48754805) • [Documentação Técnica Cortex](https://docs.cloud.google.com/cortex/docs/overview) • [Aceleradores de Produtos de Dados](https://docs.cloud.google.com/cortex/docs/data-product#available_data_products) • [Implantação de Demonstração](https://docs.cloud.google.com/cortex/docs/demo-deployment)

---

### Fundamentação (Grounding) com Google Maps: Rotas (GA)

Conecta os modelos Gemini diretamente às APIs do Google Maps para fornecer contexto e planejamento de rotas geoespaciais avançadas em tempo real.

**Por que isso importa:** Integra a IA com a logística física do mundo real, garantindo planejamento otimizado para qualquer tipo de transporte corporativo.

**Funcionalidades:**
• **Find Directions:** Calcula direções, distâncias e tempos de trânsito reais com suporte a até 13 paradas.
• **Search Along Route:** Permite buscar pontos de interesse do trajeto (ex: carregadores de EV, hotéis ou postos) sem forçar o usuário a desvios que fujam da rota natural.

* **Documentação Pública:** [Documentação do Grounding com Maps](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-google-maps)

---

### SAP BDC Connect para BigQuery (GA)

Conexão de dados bidirecional de "cópia zero" (*zero-copy*) entre o ecossistema SAP e o BigQuery.

**Por que isso importa:** Elimina os custos operacionais massivos e riscos de segurança e conformidade de replicar dados de SAP manualmente para bases analíticas corporativas. Garante que os agentes de IA sejam fundamentados diretamente na realidade e contexto operacional em tempo real do cliente.

* **Documentação Pública:** [Anúncio Oficial do BDC Connect](https://cloud.google.com/blog/products/sap-google-cloud/sap-and-google-cloud-launch-bdc-connect-for-bigquery?e=48754805)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./plataforma_agentes_2026_08_01.md)
