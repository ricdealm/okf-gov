---
type: Referência de FinOps e Licenciamento
title: FinOps e Gestão de Modelos — 2026-11-09
description: 'Edição 2026-11-09 (5 itens) em FinOps e Gestão de Modelos: Controle
  de Disponibilidade de Modelos por Política de Local; Créditos Pré-Pagos para Assinaturas
  Pay-as-you-go e Excedent; Comutação de Equipes no Aplicativo Mó'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-11-09T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-11-09T10:05:00Z'
sources:
- id: newsletter-2026-11-09
  resource: https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features#turn-on-gemini-model
  title: Boletim Google Cloud AI (2026-11-09)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-09T10:00:00Z'
tags:
- edicao-2026-11-09
- finops_gestao
- newsletter
- pt-br
x-newsletter-edition: '2026-11-09'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## FinOps e Gestão de Modelos — Edição 2026-11-09

### Controle de Disponibilidade de Modelos por Política de Localização de Recursos

O Gemini Enterprise passou a respeitar rigorosamente as políticas organizacionais de localização de recursos (Resource Location Policies). Se a política corporativa não permitir a localização global (`global`), os administradores ficam impedidos de ativar modelos que não possuam suporte específico na localidade contratada da aplicação, prevenindo saídas acidentais de dados.

**Por que isso importa:** Garante conformidade estrita com normas corporativas e exigências regulatórias de soberania e residência de dados (Data Residency), eliminando riscos de envio inadvertido de dados corporativos para regiões não autorizadas.

* **Documentação Pública:** [Gerenciamento de Modelos no Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/manage-web-app-features#turn-on-gemini-model) • [Políticas de Residência de Dados](https://docs.cloud.google.com/gemini/enterprise/docs/locations) • [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_06_2026)

---

### Créditos Pré-Pagos para Assinaturas Pay-as-you-go e Excedentes (GA)

Lançamento em Disponibilidade Geral (GA) do recurso de créditos pré-pagos para contas de faturamento online (self-serve). Organizações que utilizam a edição Pay-as-you-go ou que necessitam de consumo acima da cota contratada podem adquirir créditos previamente para cobrir o uso do serviço sem necessidade de contrato faturado mensal.

**Por que isso importa:** Flexibiliza a gestão financeira (FinOps) de times e projetos que buscam iniciar a experimentação de agentes sem overhead administrativo ou burocracia de faturamento corporativo complexo.

* **Documentação Pública:** [Gerenciamento de Créditos Pré-Pagos](https://docs.cloud.google.com/gemini/enterprise/docs/manage-prepaid-credits) • [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_05_2026)

---

### Comutação de Equipes no Aplicativo Móvel do Gemini Enterprise

O aplicativo móvel do Gemini Enterprise agora permite alternar diretamente entre diferentes equipes (teams) corporativas. O usuário pode mudar de espaço de trabalho sem precisar realizar logout da sessão ou escanear novamente o código QR de ativação da empresa.

**Por que isso importa:** Aumenta a agilidade de colaboradores que participam de múltiplos projetos ou unidades de negócio, preservando o fluxo de trabalho móvel com autenticação segura.

* **Documentação Pública:** [Guia do Aplicativo Móvel: Teams](https://docs.cloud.google.com/gemini/enterprise/docs/use-the-mobile-app#teams) • [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_04_2026)

---

### Atualização do Modelo de Geração de Vídeo para Gemini Omni 1.2 Flash (GA)

O Gemini Enterprise App atualizou o mecanismo padrão de geração de vídeo na localização global, substituindo o Veo 3.1 pelo novo modelo Gemini Omni 1.2 Flash. A atualização aprimora a fidelidade visual, a aderência a instruções textuais e a velocidade de resposta na criação de vídeos a partir do chat corporativo.

**Por que isso importa:** Eleva a qualidade dos ativos audiovisuais gerados internamente por colaboradores corporativos, reduzindo o tempo de renderização e aumentando a relevância dos conteúdos criados.

* **Documentação Pública:** [Geração de Vídeo no Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/assistant-analyze#generate_a_video) • [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_06_2026)

---

### Cronograma de Transição de Licenças do Gemini Code Assist Integrado

Comunicação oficial sobre o cronograma de encerramento das licenças integradas (bundled) do Gemini Code Assist para contratos existentes do Gemini Enterprise Standard e Plus. O suporte integrado às licenças de desenvolvimento terá vigência garantida até 31 de março de 2027.

**Por que isso importa:** Fornece previsibilidade contratual de longo prazo para lideranças de tecnologia planejarem orçamentos e transições de ferramentas de desenvolvimento assistido por IA sem impacto operacional imprevisto.

* **Documentação Pública:** [Página de Transição do Gemini Code Assist](https://docs.cloud.google.com/gemini/docs/codeassist/sunset) • [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_06_2026)

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./finops_gestao_2026_11_02.md)
