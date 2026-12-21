---
type: Diretriz de Segurança e Governança
title: Segurança e Governança de IA — 2026-09-13
description: 'Edição 2026-09-13 (4 itens) em Segurança e Governança de IA: Segurança
  e Conformidade de Sandboxes (GA); VPC-SC para Agent Gateway (Lançamento / GA com
  Regras Estrit; Auditoria de Sessão de Voz com save_live_blob (Lançam'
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
  resource: https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/configure-cmek
  title: Boletim Google Cloud AI (2026-09-13)
  author: Google Cloud AI Newsletter
  last_modified: '2026-09-13T10:00:00Z'
tags:
- edicao-2026-09-13
- newsletter
- pt-br
- seguranca_governanca
x-newsletter-edition: '2026-09-13'
x-newsletter-language: pt-BR
x-newsletter-item-count: 4
---

## Segurança e Governança de IA — Edição 2026-09-13

### Segurança e Conformidade de Sandboxes (GA)

Camadas de execução seguras baseadas em isolamento por **gVisor**. Oferecem conformidade **SEC4**, suporte a Chaves de Criptografia Gerenciadas pelo Cliente (**CMEK**), controle refinado de rede de entrada/saída (desativada por padrão) e limites de **Zero-Data-Retention (ZDR)**.

• **Por que isso importa**: Garante que o processamento dinâmico de dados confidenciais e comandos de IA de terceiros operem dentro de barreiras rígidas de conformidade corporativa e proteção de dados, mitigando riscos de vazamento.

* **Documentação Pública:** [Documentação do Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/configure-cmek)

---

### VPC-SC para Agent Gateway (Lançamento / GA com Regras Estritas de Rede)

O Agent Gateway agora pode ser criado e operado com segurança total dentro de perímetros do **VPC Service Controls (VPC-SC)**, aplicando automaticamente as regras perimetrais organizacionais a todas as comunicações de agentes.

• **Requisitos Técnicos**: Para que as regras de perímetro sejam aplicadas, é **obrigatório** configurar o Agent Gateway com conectividade VPC nativa, utilizando o modelo de conectividade de agente com modo de saída (egress) configurado em **ALL_TRAFFIC**. Todo o tráfego do agente será então canalizado e filtrado pela rede privada do cliente.
• **Limitação Importante**: O suporte a VPC-SC é exclusivo para implantações de Agent Gateway criadas **após 8 de setembro de 2026** utilizando o novo modelo de conectividade VPC.

* **Documentação Pública:** [Configurar Conectividade VPC](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-vpc-connectivity)

---

### Auditoria de Sessão de Voz com save_live_blob (Lançamento)

Recurso do **Agent Development Kit (ADK)** que ativa a captura automatizada de dados em tempo real através do parâmetro `save_live_blob=True` no `RunConfig`. Intercepta e armazena em buffer de memória os fragmentos de áudio brutos (chunks `.pcm` de 24kHz do modelo e `.l16` de 16kHz do usuário) durante sessões ativas do **Gemini Live API**. Ao fim da sessão, um pipeline realiza a ordenação temporal, downsampling e concatenação em um arquivo único `.wav` armazenado de forma segura no **Google Cloud Storage (GCS)**.

• **Por que isso importa**: Fornece rastreabilidade ponta a ponta e conformidade regulatória para agentes virtuais de voz em produção, eliminando o problema de "caixa-preta". Permite auditoria de tom de voz, ruídos de fundo e confirmações exatas de acordos em disputas comerciais ou falhas de interação.

* **Documentação Pública:** [Documentação pública não disponível no momento](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api)

---

### Bloqueio de Ingestão de URLs da Web por VPC-SC (Aviso de Restrição)

Projetos com VPC Service Controls habilitados agora possuem o bloqueio automático de adição de URLs de sites públicos como fontes no Gemini Notebook Enterprise.

• **Por que isso importa**: Previne falhas de conformidade e vazamentos de dados de rede, visto que a ingestão direta de sites executa um web crawling ativo que gera tráfego de saída fora da rede segura do Google (violando perímetros VPC-SC). Outros conectores de dados locais seguros como Google Docs e URLs do YouTube continuam totalmente suportados mesmo sob perímetros de segurança de VPC-SC ativos.

* **Documentação Pública:** Documentação pública não disponível no momento

### Referências Relacionadas

* [Gemini Decision 2 e Decisions API](../modelos_ia/gemini_decisions_api.md)
* [Edição anterior neste domínio](./seguranca_governanca_2026_08_18.md)
