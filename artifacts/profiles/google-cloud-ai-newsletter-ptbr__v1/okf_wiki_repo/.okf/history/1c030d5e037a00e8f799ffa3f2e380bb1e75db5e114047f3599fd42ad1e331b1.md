---
type: Referência de FinOps e Licenciamento
title: FinOps e Gestão de Modelos — 2026-08-08
description: 'Edição 2026-08-08 (3 itens) em FinOps e Gestão de Modelos: Cobrança
  por Uso Excedente (Overages) no Gemini Enterprise; Edição Pay-as-you-go do Gemini
  Enterprise (GA); Rastreamento de Ponta a Ponta (Tracing) para Conector'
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
  resource: https://docs.cloud.google.com/gemini/enterprise/docs/quotas-and-overages#overages
  title: Boletim Google Cloud AI (2026-08-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-08-08T10:00:00Z'
tags:
- edicao-2026-08-08
- finops_gestao
- newsletter
- pt-br
x-newsletter-edition: '2026-08-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 3
---

## FinOps e Gestão de Modelos — Edição 2026-08-08

### Cobrança por Uso Excedente (Overages) no Gemini Enterprise

Permite habilitar o faturamento flexível para pagamentos sobre o uso excedente acima das cotas contratuais contratadas de licenças por usuário/mês (PUPM).

**Por que isso importa:** Oferece às empresas escalabilidade ilimitada sem medo de sofrer interrupções operacionais pós-cota, facilitando uma transição controlada e flexível para automações com despesas previsíveis.

**Etapas de Lançamento:**
• **Fase 1 (03/08/2026):** Clientes com contrato ativo (Term) para GE Standard, Plus e Emerging Market.
• **Fase 2 (Q3 2026):** Estendido para todas as ofertas de assinatura (incluindo Business).

*Nota comercial:* Vem configurado como "OFF" (desligado) por padrão no painel do administrador, exigindo ativação manual ("ON").

* **Documentação Pública:** [GE Overages](https://docs.cloud.google.com/gemini/enterprise/docs/quotas-and-overages#overages)

---

### Edição Pay-as-you-go do Gemini Enterprise (GA)

Permite pagar estritamente pelo uso do projeto, sem depender do modelo tradicional de assentos e licenças de quotas por usuário.

**Por que isso importa:** Excelente ponto de entrada para desenvolvimento rápido, pilotos de inovação e equipes com demandas sazonais oscilantes que não querem assumir contratos de assentos de longo prazo (PUPM). Requer uma conta de faturamento faturada com mínimo de 1 licença ativa. Permite monitorar o consumo e impor travas mensais no console.

*Nota de contratação:* Disponível diretamente no console Google Cloud.

* **Documentação Pública:** [Comparar Edições do Gemini](https://docs.cloud.google.com/gemini/enterprise/docs/editions) • [Assinar Edição Pay-as-you-go](https://docs.cloud.google.com/gemini/enterprise/docs/licenses#get-subscription) • [Visualizar Consumo de Recursos](https://docs.cloud.google.com/gemini/enterprise/docs/feature-usage) • [Definir Limite de Gastos](https://docs.cloud.google.com/gemini/enterprise/docs/configure-overages#set-spend-limit)

---

### Rastreamento de Ponta a Ponta (Tracing) para Conectores de Dados

Introduz capacidades avançadas de observabilidade de dados por meio de dois novos trace spans estruturados:
• `execute_tool`: Monitora chamadas na camada de orquestração do agente.
• `invoke_connector`: Mede tempos de resposta e execuções na camada de conexão corporativa.

**Por que isso importa:** Facilita diagnósticos rápidos para que as equipes de TI visualizem relações parent-child desde o prompt inserido no chat até a chamada de APIs de terceiros. Suporta filtros por ID W3C, serviços ou pelo atributo `gemini_enterprise.assist_token`.

* **Documentação Pública:** [Access traces and spans](https://docs.cloud.google.com/gemini/enterprise/docs/access-traces-and-spans)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./finops_gestao_2026_07_20.md)
