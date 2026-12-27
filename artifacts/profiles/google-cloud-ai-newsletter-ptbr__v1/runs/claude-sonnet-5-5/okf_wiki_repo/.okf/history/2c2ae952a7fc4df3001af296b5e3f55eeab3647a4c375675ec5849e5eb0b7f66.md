---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-07-01
description: 'Edição 2026-07-01 (5 itens) em Modelos de IA: TabFM (Lançamento); Public
  Preview - Gemini Distillation Service; Public Preview - Reinforcement Learning Fine-tuning
  on Gemin'
status: stable
stale_after: '2027-06-30T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-07-01T10:00:00Z'
verified:
- by: human:ai-newsletter-steward
  at: '2026-07-01T10:05:00Z'
sources:
- id: newsletter-2026-07-01
  resource: https://research.google/blog/introducing-tabfm-a-zero-shot-foundation-model-for-tabular-data/
  title: Boletim Google Cloud AI (2026-07-01)
  author: Google Cloud AI Newsletter
  last_modified: '2026-07-01T10:00:00Z'
tags:
- edicao-2026-07-01
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-07-01'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## Modelos de IA — Edição 2026-07-01

### TabFM (Lançamento)

Modelo fundacional zero-shot focado especificamente na classificação e regressão de dados tabulares (tabelas). Ao tratar predições estruturadas como aprendizado em contexto (ICL), ele elimina a necessidade de treinar modelos do zero (como XGBoost), otimizar hiperparâmetros ou fazer engenharia de atributos manual. Será integrado ao BigQuery em breve via comando SQL AI.PREDICT.

* **Documentação Pública:** [Blog do Google Research – TabFM](https://research.google/blog/introducing-tabfm-a-zero-shot-foundation-model-for-tabular-data/)

---

### Public Preview - Gemini Distillation Service

O Gemini Distillation Service (Destilação) permite que os usuários treinem um modelo "aluno" menor e mais eficiente, utilizando as saídas e os padrões de raciocínio de um modelo "professor" maior e mais capaz. Embora os modelos de fronteira representem o estado da arte em IA, eles podem ser superdimensionados para casos de uso corporativos específicos. A destilação preenche essa lacuna, possibilitando eficiência de nível de produção (menor latência e custo) e permitindo, ao mesmo tempo, que modelos menores alcancem um nível de raciocínio mais profundo.

Ao contrário do ajuste fino supervisionado (SFT) padrão, que utiliza apenas a saída de texto final, a destilação aproveita:
- Respostas do professor: A saída textual final.
- Pensamentos brutos: Os caminhos de raciocínio internos gerados pelo modelo professor.
Modelos suportados: Modelo professor: `gemini-3.1-pro` / Modelo aluno: `gemini-2.5-flash`.

* **Documentação Pública:** [Gemini Distillation Service](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/distillation)

---

### Public Preview - Reinforcement Learning Fine-tuning on Gemini

Lançamento da prévia pública do ajuste fino via Aprendizado por Reforço (Reinforcement Learning) para o Gemini. O Aprendizado por Reforço (RL) é uma técnica poderosa para adaptar LLMs de modo a maximizar a recompensa de feedback fornecida por uma função de recompensa definida pelo usuário. O modelo explora diversas respostas possíveis, observa uma recompensa numérica para cada uma e ajusta gradualmente seu comportamento para que as respostas de alta recompensa se tornem mais prováveis.

Essa técnica é excelente em cenários que exigem raciocínio em múltiplas etapas, tomada de decisão complexa ou a compreensão de nuances sutis nos prompts. Permite aos usuários aprimorar a capacidade de raciocínio e a qualidade das respostas dos modelos Gemini para fluxos agênticos específicos.

* **Documentação Pública:** [Reinforcement Learning Fine-tuning on Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/reinforcement-tuning)

---

### GA - Multimodal Supervised Fine-tuning for Gemini models

Novidades:
- **Part-Level Media File Resolution:** Controle da resolução com granularidade individual por parte, permitindo resoluções mistas para a modalidade de imagem.
- **Default Function Call Tuning:** Ajuste de chamadas de função suportado nativamente, permitindo que os modelos aprendam interações de API estruturadas.
- **Multimodal Inputs & Text-Only Outputs:** Suporte a texto, imagem, PDF, vídeo, áudio e function calling.
- **Multi-Region Serving:** Modelos ajustados (Tuned) e endpoints disponíveis em múltiplas regiões dos EUA e UE.

* **Documentação Pública:** [Multimodal Supervised Fine-tuning](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/supervised-tuning)

---

### Open Knowledge Format (Artigo Técnico)

Apresentação do Open Knowledge Format (OKF), uma especificação aberta que formaliza o padrão LLM-wiki em um formato portátil e interoperável. Trata-se de um padrão neutro em relação a fornecedores, adequado tanto para agentes quanto para humanos, para representar metadados, contexto e o conhecimento curado corporativo.

* **Documentação Pública:** [Open Knowledge Format](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing?e=48754805)

### Referências Relacionadas

* [Edição anterior neste domínio](./gemini_decisions_api.md)
