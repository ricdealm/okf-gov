---
type: Catálogo de Modelos de IA
title: Modelos de IA — 2026-11-21
description: 'Edição 2026-11-21 (8 itens) em Modelos de IA: Gemini 4 Neon e Gemini
  4 Neon for Cyber em Disponibilidade G; Gemini 4 Hydrogen (Lançamento Oficial / GA
  com Flat Pricing ; Gemini 4 Carbon e Gemini 4 Carbon for Cyber em Dis'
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
  resource: https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/
  title: Boletim Google Cloud AI (2026-11-21)
  author: Google Cloud AI Newsletter
  last_modified: '2026-11-21T10:00:00Z'
tags:
- edicao-2026-11-21
- modelos_ia
- newsletter
- pt-br
x-newsletter-edition: '2026-11-21'
x-newsletter-language: pt-BR
x-newsletter-item-count: 8
---

## Modelos de IA — Edição 2026-11-21

### Gemini 4 Neon e Gemini 4 Neon for Cyber em Disponibilidade Geral (GA)

O Google anunciou a Disponibilidade Geral (**GA**) do **Gemini 4 Neon** (`gemini-4-neon`), novo modelo de fronteira de alta velocidade (*high-velocity frontier*) da família Gemini 4 que equilibra profundidade de raciocínio e eficiência de custos entre o **Gemini 4 Hydrogen** (execução diária ultrarrápida) e o **Gemini 4 Carbon** (projetos de longo horizonte). Alcança **60,1 pontos (nível padrão `high`) e 61,0 pontos (`xhigh`, #3 geral)** no *Artificial Analysis Intelligence Index*, entregando *Time-to-First-Token* (TTFT) **50% mais rápido** e **custo por tarefa 32% menor** que o Gemini 4 Carbon (e 50% a 80% menor que modelos concorrentes na fronteira de Pareto). Lidera rankings corporativos e técnicos: **#1 geral no Artificial Analysis Coding Agent Index (58,6)**, **65,2% no Terminal-Bench 4.1**, **#1 no Zapier AutomationBench (56,3%)**, **#1 no Vending-Bench 2 (US$ 16.843)**, **#1 no Vals Tax Agent Bench e Legal Research Bench**, **#2 no Vals Index (70,9%)**, **#2 global no Agent Arena Index (1336)** e liderança em ciência e matemática (**84,0% no RiemannBench**, **71,3% no HLE-Diamond** e **70,5% no Terminal-Bench Science**). Registra a menor taxa de alucinação (*lowest fabrication rate*) nos testes internos do Google Antigravity, menor índice de atalhos em código (2,45%), **99,2% em honestidade agêntica** e **0,0% de vulnerabilidade a injeções indiretas de comando (Gray Swan IPI)**. Conta com janela combinada de **1 milhão de tokens (1M)**, saída padrão de 64K expansível até **1M de tokens via Long Decode** (GenerateContent e Interactions API), 4 níveis de deliberação (`low, medium, high e xhigh`), leitura nativa de arquivos Office/OpenDocument (`DOCX, PPTX, XLSX, ODT, ODP, ODS`), respostas multimodais em funções (`FunctionResponse`), Computer Use e Agentic Video. Apresenta precificação linear (*flat pricing*) de **US$ 3,00 por 1M de tokens de entrada** e **US$ 15,00 por 1M de tokens de saída** (25% abaixo da tabela do Carbon), com **95% de desconto em Implicit Context Caching** (**US$ 0,15 por 1M de tokens** a partir de 4K tokens). A variante especializada **Gemini 4 Neon for Cyber** (em rollout via *Fairwind Program*) supera o Carbon na geração de código seguro desde a origem em todos os níveis do *AutoBaxBench* (**76% SOTA no nível difícil**), atinge **90,5% SOTA no SEC-bench Pro** pela metade do custo por desafio, **51,26% SOTA no WebExploitBench v1.2** e **70,7% no CWE-bench v2** (+3,4% sobre o Carbon).

**Por que isso importa:** Torna-se o modelo de fronteira padrão recomendado para engenharia de software em produção, refatoração multiarquivo, síntese analítica de documentos densos e automação corporativa de alta frequência, entregando inteligência de topo com menor latência e TCO substancialmente reduzido.

* **Documentação Pública:** [Google Blog: Introducing Gemini 4 Neon](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/) • [Documentação Oficial Gemini 4 Neon](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-neon) • [Guia do Desenvolvedor Gemini 4 Neon](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-neon) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_18_2026) • [Tabela Oficial de Preços](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing#gemini-4)

---

### Gemini 4 Hydrogen (Lançamento Oficial / GA com Flat Pricing e Velocidade 2.5x)

O Google anunciou o **Gemini 4 Hydrogen**, novo modelo de alta eficiência da família Gemini 4 projetado para **execução rápida de fluxos agênticos (agentic workflows)** em escala corporativa. Supera o Gemini 4 Argon no índice *Artificial Analysis Intelligence* em nível padrão de raciocínio com velocidade **2,5x superior ao Gemini 3.8 Flash**. Apresenta janela de contexto unificada de **1 milhão de tokens (1M)** tanto para entrada quanto para saída, com precificação linear e previsível (*flat pricing*) de **US$ 1,50 por 1M de tokens de entrada** e **US$ 7,50 por 1M de tokens de saída** em todo o contexto. Triplica a pontuação no benchmark de terminal (*Terminal-Bench 4.1* de 18,2% para 57,0%), reduz alucinações em mais de 5 vezes e lidera testes agênticos empresariais (*#1 no Vals Tax Agent Bench* com 52,3% e *#1 no Vals Legal Research Bench* com 55,8%). Possui 4 níveis ajustáveis de deliberação (*low, medium, high e xhigh*), decodificações longas (*long decodes*) e *implicit context caching* durável por padrão.

**Por que isso importa:** Entrega inteligência de fronteira a custos e latências viáveis para produção contínua, permitindo que agentes autônomos processem tarefas complexas de software, finanças e compliance sem estourar orçamentos de inferência.

* **Documentação Pública:** [Google Blog: Introducing Gemini 4 Hydrogen](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/) • [Documentação Oficial Gemini 4 Hydrogen](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-hydrogen) • [Guia do Desenvolvedor Gemini 4 Hydrogen](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_12_2026)

---

### Gemini 4 Carbon e Gemini 4 Carbon for Cyber em Disponibilidade Geral (GA)

Disponibilidade Geral (**GA**) oficial do **Gemini 4 Carbon** e de sua variante especializada **Gemini 4 Carbon for Cyber** no Gemini Enterprise Agent Platform, aplicativo web/mobile, Workflow Builder e Antigravity. O modelo lidera o ranking *Artificial Analysis Intelligence Index v5.0* com pontuação máxima de 59, combinando raciocínio profundo de longo alcance (*long-horizon reasoning*) com salvaguardas rigorosas contra ameaças cibernéticas. Atinge 88,2% no *SEC-bench Pro*, 54,8% no *ExploitGym* e 71,0% no *CWE-bench* para detecção e remediação autônoma de vulnerabilidades em código. Mantém taxa de 0,0% de vulnerabilidade contra injeções indiretas de comandos (*Gray Swan IPI*). Apresenta contexto de **1 milhão de tokens (1M)** com suporte a *context caching* durável com **95% de desconto** e precificação de **US$ 2,00 por 1M de tokens de entrada** e **US$ 10,00 por 1M de tokens de saída**.

**Por que isso importa:** Consolida o Google Cloud como a plataforma de referência para cargas de trabalho de missão crítica em setores altamente regulados (como bancos e telecomunicações), blindando agentes corporativos contra ataques adversariais e vulnerabilidades em sistemas essenciais.

* **Documentação Pública:** [Google Blog: Introducing Gemini 4 Carbon](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_10_2026)

---

### Claude Fable 5.2 e Claude Mythos 5.2 no Gemini Enterprise Agent Platform

A Anthropic atualizou seus modelos técnicos de fronteira disponíveis no Agent Platform com os lançamentos de **Claude Fable 5.2** e **Claude Mythos 5.2**. O Fable 5.2 incorpora salvaguardas robustas de cibersegurança e biologia em Disponibilidade Geral (GA), enquanto o Mythos 5.2 atende organizações verificadas em programas de risco crítico. Os modelos geram saídas até 30% mais rápidas que a geração 5.1, com modo rápido opcional de 2,5x e precificação reduzida de **US$ 8,00 por 1M de tokens de entrada** e **US$ 40,00 por 1M de tokens de saída**. Superam o Claude Opus 5.5 em benchmarks chave de codificação agêntica e raciocínio multidisciplinar, com defesas antidestilação reforçadas e suporte a ambientes com *Zero Data Retention* (ZDR).

**Por que isso importa:** Oferece às empresas modelos alternativos de altíssima sofisticação para atuar como conselheiros ou orquestradores em fluxos multiagente, sob faturamento e governança unificados no Google Cloud.

* **Documentação Pública:** [Anthropic News: Claude Fable and Mythos 5.2](https://www.anthropic.com/news/claude-fable-and-mythos-5-2)

---

### AlphaGenome Disponível sem Allowlist no Model Garden (GA)

Acesso imediato em GA aos modelos de fronteira **AlphaGenome** (`alphagenome-003` e `alphagenome-004`) no Model Garden para qualquer projeto Google Cloud, dispensando processos burocráticos de solicitação prévia de allowlist.

**Por que isso importa:** Acelera drasticamente os ciclos de pesquisa e descoberta em biotecnologia, farmacêutica e medicina de precisão, viabilizando análises genômicas complexas sob a infraestrutura e governança do Google Cloud.

* **Documentação Pública:** [Documentação AlphaGenome](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/open-models/alphagenome) • [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_17_2026)

---

### AlphaGenome 2 em Private Preview no Google Cloud (Análise de DNA Single-Cell)

O Google DeepMind anunciou o **AlphaGenome 2** em Private Preview no Google Cloud para equipes de biofarmacêutica e genômica. Treinado em mais de **100 milhões de perfis celulares individuais** (*single-cell*) em 68 tecidos humanos, o modelo decodifica variantes de DNA não codificante em resolução *single-cell*, entregando quase **2x mais precisão (*recall*) em variantes causais** em benchmarks imunológicos, adição de predição de metilação de DNA e análise de amostras de biópsia com **zero necessidade de fine-tuning**. Clientes autorizados podem implantar endpoints dedicados no Model Garden dentro de sua própria VPC com *Zero Data Retention* (ZDR) ou avaliar via *Model-as-a-Service* (MaaS).

**Por que isso importa:** Viabiliza análises genômicas de célula única para descoberta de alvos terapêuticos e medicina de precisão sem exigir retreinamento de modelos, mantendo dados genômicos sensíveis isolados na VPC corporativa no Google Cloud.

* **Documentação Pública:** [Google DeepMind Blog: AlphaGenome 2](https://deepmind.google/blog/alphagenome-2-deciphering-how-cells-read-dna-to-better-understand-disease/) • [Documentação AlphaGenome no Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/open-models/alphagenome)

---

### DeepSeek-V4.1-Flash-1017 em Public Preview no Model Garden (MaaS)

Disponibilização do modelo gerenciado (*Model-as-a-Service*) **DeepSeek-V4.1-Flash-1017** com janela de contexto estendida de **1 milhão de tokens (1M)**.

**Por que isso importa:** Combina alta velocidade, custo ultra-competitivo e capacidades refinadas de raciocínio, geração de código e visão computacional com o SLA, segurança de rede e conformidade corporativa do Google Cloud.

* **Documentação Pública:** [Release Notes do Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes#November_16_2026)

---

### Gemini 4 Hydrogen Disponível no AlphaEvolve (GA)

O modelo `gemini-4-hydrogen` agora pode ser selecionado como motor de execução no **AlphaEvolve** nas regiões global, us e eu.

**Por que isso importa:** Permite que empresas executem experimentos de síntese e evolução autônoma de algoritmos complexos combinando alta velocidade e menor custo de tokens.

* **Documentação Pública:** [Release Notes do Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/release-notes#November_16_2026)

### Referências Relacionadas

* [Edição anterior neste domínio](./modelos_ia_2026_11_09.md)
