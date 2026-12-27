---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-12-08
description: 'Edição 2026-12-08 (5 itens) em Modelos de IA: Gemini 4 Carbon e Argon:
  Tabela Padrão Efetiva em 1º de Deze; Processamento Agêntico de Vídeo com Gemini
  (Agentic Video Pr; Instruções de Sistema e Ferramentas Dinâmicas Mid-'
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
  resource: https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing
  title: Boletim Google Cloud AI (2026-12-08)
  author: Google Cloud AI Newsletter
  last_modified: '2026-12-08T10:00:00Z'
tags:
- edicao-2026-12-08
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-12-08'
x-newsletter-language: pt-BR
x-newsletter-item-count: 5
---

## Modelos de IA — Edição 2026-12-08

### Gemini 4 Carbon e Argon: Tabela Padrão Efetiva em 1º de Dezembro e Adequação de Escala

Conclusão do período promocional introdutório de 50% de desconto em 30 de novembro de 2026. A partir de 1º de dezembro de 2026, os modelos **Gemini 4 Carbon** e **Gemini 4 Argon** passam a vigorar com as taxas de lista padrão corporativas em PayGo e Capacidade Provisionada (PT):

• **Nova Tabela de Lista:** **US$ 4,00 por 1M tokens de entrada** e **US$ 20,00 por 1M tokens de saída** (Batch API com 50% de desconto a US$ 2,00 / US$ 10,00).
• **Desconto em Cache:** Suporte a *implicit context caching* durável mantido com **95% de desconto**.
• **Guia de Adequação de Carga (*Right-Sizing*):** Para desenvolvimento interativo e automação contínua de software, recomenda-se adotar o **Gemini 4 Neon** (US$ 3,00 / US$ 15,00 por 1M tokens, TTFT 50% mais veloz e custo 25% menor que o Carbon) e o **Gemini 4 Hydrogen** (US$ 1,50 / US$ 7,50) para tarefas de alto volume. O **Gemini 4 Argon** permanece como a âncora corporativa recomendada para setores regulados que exigem suporte estendido (*12-month Long GA*), Zonas de Residência de Dados (DRZ) e *0-day Offline Zero Data Retention*.

**Por que isso importa:** Fornece clareza orçamentária para planejamento de FinOps no fechamento do ano e orienta a distribuição inteligente de cargas agênticas corporativas para maximizar a relação custo-benefício de inferência.

* **Documentação Pública:** [Tabela Oficial de Preços](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_10_2026)

---

### Processamento Agêntico de Vídeo com Gemini (Agentic Video Processing em GA)

Disponibilidade Geral (**GA**) oficial do processamento agêntico de vídeo para as famílias Gemini 3.5+ e Gemini 4 nos endpoints v1 e v1beta1 (GenerateContent e Interactions API).

• **Eficiência de Tokens até 10x Superior:** Substitui a decodificação uniforme e estática quadro a quadro por varreduras dinâmicas, escuta de áudio e recuperação sob demanda de trechos temporais específicos, reduzindo o consumo de tokens de entrada em **até 90%**.
• **Melhoria Fática em Vídeos Longos:** Eleva em **+10% a acurácia de compreensão** em gravações extensas de treinamentos, reuniões, inspeções visuais e auditorias operacionais.
• **Sem Custos ou SKUs Adicionais:** Faturado diretamente pelas taxas padrão de tokens do modelo base selecionado, operando com arquivos no Cloud Storage (`gs://`), URLs do YouTube ou buffers inline.
• **Sessões Stateful com Agentes:** Preserva o contexto de vídeo e linha do tempo entre múltiplos turnos de conversa na Interactions API (`previous_interaction_id`).

**Por que isso importa:** Viabiliza a análise multimodal contínua de horas de vídeo corporativo a uma fração dos custos convencionais, permitindo que agentes respondam a perguntas temporais e localizem eventos críticos sem estourar cotas de entrada.

* **Documentação Pública:** [Processamento de Vídeo para Agentes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/video-understanding#agentic-video-processing)

---

### Instruções de Sistema e Ferramentas Dinâmicas Mid-Conversation na Interactions API (Preview)

Lançamento em Preview da capacidade de atualizar dinamicamente instruções de sistema e ferramentas de função no meio de uma conversa ativa na **Interactions API** para os modelos da família Gemini 4.

• **Modificação Dinâmica de Ferramentas:** Agentes podem registrar novas ferramentas ou revogar ferramentas existentes (`added_tools` / `removed_tools`) durante a sessão com base no desenrolar da interação.
• **Injeção de Instruções de Sistema (`system_input`):** Permite alterar diretrizes comportamentais e políticas do agente dinamicamente.
• **Preservação de Cache:** As alterações preservam intacto o cache de prefixo de prompt (*prompt prefix caching*), evitando reprocessamento de contexto estático.

**Por que isso importa:** Permite que agentes corporativos descubram e carreguem ferramentas de forma progressiva e adaptativa durante fluxos multi-turnos, otimizando o tamanho do prompt e mantendo a governança granular sobre quais recursos o agente pode acionar em cada estágio.

* **Documentação Pública:** [Capacidades da Interactions API](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/interactions)

---

### Gemini 4 Carbon e Gemini 4 Neon Disponíveis no AlphaEvolve (GA)

Experimentos no ambiente **AlphaEvolve** agora podem gerar programas candidatos utilizando formalmente o **Gemini 4 Carbon** e o **Gemini 4 Neon** nas regiões globais (`global`), Estados Unidos (`us`) e Europa (`eu`).

• Desenvolvedores selecionam os modelos especificando `gemini-4-carbon` ou `gemini-4-neon` nas opções de geração (*Generation settings*).
• Ambos os modelos complementam o modelo padrão Gemini 4 Argon sem substituí-lo.
• A utilização é regida diretamente pelos termos de serviço corporativos aplicáveis a cada modelo na plataforma.

**Por que isso importa:** Amplia o espectro de síntese algorítmica e evolução automatizada de código corporativo. Permite alternar entre raciocínio profundo de longo alcance (Carbon) e otimização veloz de baixo custo (Neon) na exploração algorítmica.

* **Documentação Pública:** [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#December_02_2026) • [Guia de Referência da API do AlphaEvolve](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/reference-guide/api-reference)

---

### Lançamento do Nano Banana 3: Modelo de Imagem com Controle Criativo e Edição Precisa por Camadas

O Google anunciou o **Nano Banana 3**, novo modelo de imagem de ponta da família Gemini projetado para transformar a geração visual em fluxos profissionais de edição precisa e controle criativo.

• **Isolamento de Objetos ao Toque ou Prompt:** Compreensão espacial avançada para identificar e segmentar objetos em nível de pixel por toque, traçado ou comando de texto, permitindo modificar elementos individuais sem alterar o restante da cena.
• **Divisão em Camadas Editáveis (*Layer Splitting*):** Decompõe imagens em camadas separadas (fundo, primeiro plano, objetos e textos), reconstruindo e preenchendo automaticamente áreas ocultas atrás de cada elemento.
• **Fundo Transparente Nativo e Tipografia Exata:** Geração de ícones, logotipos e recortes com transparência real nativa, suporte a códigos hexadecimais (#HEX) precisos de cores corporativas e exportação em SVG com texto vetorial totalmente editável.
• **Consistência em Múltiplos Turnos e Resoluções:** Preserva a identidade de produtos e personagens ao longo de múltiplos prompts e cenas, suportando saídas nativas em 1K e 2K com *upscaling* de alta fidelidade para 4K e 8K.
• **Proveniência e Segurança:** Todas as imagens geradas ou editadas carregam marca d'água imperceptível SynthID e credenciais de conteúdo C2PA.
• **Disponibilidade Corporativa:** Disponível no Gemini Enterprise Agent Platform, Google Antigravity, Gemini API e integrado nativamente ao Google Workspace (Docs, Slides e Drive) para assinaturas corporativas.

**Por que isso importa:** Resolve a principal barreira dos modelos visuais tradicionais para empresas: a impossibilidade de realizar edições pontuais sem regenerar toda a cena do zero. Permite que áreas de marketing, design e desenvolvimento ajustem campanhas, embalagens e assets de marca com fidelidade tipográfica e controle de cores em esteiras de produção corporativa.

* **Documentação Pública:** [Google Blog: Introducing Nano Banana 3](https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_11_30.md)
