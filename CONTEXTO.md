# Contexto do projeto HashPUC (desafio Hashdex)

Arquivo de passagem de bastão para pessoas e agentes de IA que continuarem o trabalho.
Leia tudo antes de mexer no projeto. Atualize a seção "Histórico" ao terminar uma etapa.

## O desafio

Grupo da PUC no desafio da Hashdex (gestora de cripto: ETFs HASH11, BITH11 etc.).
Nosso "cliente" é um gestor fictício, o **Majuba Family Office**, e a tese é avaliar
a inclusão de cripto, via **NCI (Nasdaq CME Crypto Index, base do HASH11)**, na carteira dele.

**Data de corte: no case 2 simulamos estar em 31/07/2025.** Não use nenhum dado posterior a essa data
(nem nos slides, nem nas análises). O material da fase 1 (`referencias/`) tem dados até nov/2026: só reaproveite a ideia.

## Cliente: Majuba Family Office (fonte: `majuba-family-office.html`)

- **Gestor:** Majuba Family Office. Há mais de 25 anos cuida do patrimônio de famílias empresárias.
  Lema: "O patrimônio de uma família é uma conversa entre gerações."
  Sócio-fundador: Jeremie Corcos ("Patrimônio se constrói devagar e se perde rápido; por isso decidimos com calma.").
- **Fundo:** Majuba Patrimônio Multimercado, **R$ 2.000 mi (R$ 2,0 bi)**, posição em **31/07/2025**.
  Objetivo: preservar e fazer crescer o patrimônio com disciplina, equilibrando proteção contra
  inflação, geração de renda e exposição controlada a ativos de risco.
- **Cliente final (fictício):** Marcelo Sampaio, 45 anos, empreendedor do mercado financeiro, Rio de Janeiro.
  Fez carreira no mercado e fundou uma gestora com dois sócios; curioso por tecnologia, quer entender
  o que há por trás de cada investimento; pensa o patrimônio em décadas.
  Frase: "Toda grande mudança parece arriscada até virar óbvia."

### Alocação atual (soma 100%) e índice usado como proxy

| Classe | Grupo | Peso | Coluna em `precos.csv` |
|---|---|---|---|
| Renda Fixa (Pós-fixada) | Renda fixa e proteção | 26% | `cdi` |
| Inflação | Renda fixa e proteção | 25% | `ima_b` |
| Ibovespa | Renda variável | 18% | `ibovespa` |
| Multimercado (IHFA) | Alternativos | 10% | `ihfa` |
| Fundo Imobiliário | Alternativos | 4% | `ifix` |
| Commodities | Alternativos | 4% | `commodities` |
| Renda Variável Global | Renda variável | 13% | `msci_world` |
| (proposta) Cripto | — | X% | `nci` |

## Dados (`precos.csv`, fornecido pelo desafio)

- Diário, de 06/01/2020 a 31/07/2025, níveis de índice (não retornos). Colunas:
  `date,cdi,ima_b,ibovespa,ihfa,ifix,commodities,msci_world,nci`.
- Inclui fins de semana: nessas linhas só o `nci` vem preenchido (cripto negocia 24/7).
  **Tratamento adotado:** usar só linhas com CDI preenchido (dias úteis BR, 1.398 dias) e repetir
  o último valor das demais séries quando faltar.
- **Atenção à moeda:** `nci` e `msci_world` estão **em dólar** (o NCI sobe 15,7× no período, como o BTC
  em USD; o MSCI World tem correlação −0,25 com o USD/BRL, típico de série em USD). O CSV não tem câmbio.
  Por isso baixamos a PTAX do Banco Central (SGS série 1) para `dados/ptax_usdbrl.csv`.
  O simulador usa o CSV como veio por padrão e tem a opção "Convertidos para R$ (PTAX)".
  Para um investidor brasileiro via HASH11, a visão em R$ é a economicamente correta; decidir com o grupo
  qual usar na apresentação final.

## Simulador da Hashdex (referência, https://www.hashdex.com/pt-BR/simulator)

Como funciona (visto em 05/12/2026):
- Escolhe-se uma carteira padrão (ex.: "Agressiva") com 11 classes: CDI, IDA-IPCA, IHFA, Ibovespa,
  S&P em R$ (SPXI), renda fixa global, IFIX, IDkA Pré 5a, IMA-B, PTAX, ouro. Pesos ajustáveis, somando 100%.
- Resultado: gráfico de evolução de R$ 10.000 "Sem cripto" × "Personalizado", com período ajustável,
  e régua para escolher o % de cripto (NCI).
- Métricas: **Sharpe** (retorno anualizado − CDI anualizado, dividido pela volatilidade), **retorno anualizado**,
  **volatilidade anualizada**, **máx. drawdown**; tabela de retornos (mês, ano, 3/6/12 meses, desde o início).
- Premissas: **rebalanceamento mensal**, sem taxas nem impostos.
- Cita os fundos Hashdex NCI 20/40/100 (até 20/40/100% de exposição ao NCI, mínimo R$ 500).

## Nosso simulador (`simulador/`)

- Abrir: `simulador/index.html` direto no navegador (precisa de internet só para o Chart.js via CDN),
  ou servir com `python3 -m http.server 8765 --directory simulador` e abrir http://localhost:8765.
- Arquivos:
  - `simulador/index.html`: layout e estilos (tema escuro verde/dourado do Majuba).
  - `simulador/app.js`: lógica toda (pesos, simulação com rebalanceamento, métricas, gráficos).
  - `simulador/dados.js`: dados gerados. **Não edite à mão**; rode `python3 scripts/gerar_dados.py`.
- Entradas: pesos da **carteira simulada**, com as 7 classes do Majuba + **Cripto (NCI), que começa em 0%**.
  O usuário define o % de NCI e escolhe manualmente de quais classes tirar (o total deve somar 100%;
  se não somar, o total fica vermelho e os pesos são normalizados no cálculo). A comparação é sempre
  contra a carteira atual do Majuba (pesos fixos). Também: período, rebalanceamento (mensal/trimestral/anual/nenhum),
  moeda de NCI/MSCI World, benchmarks (CDI, Ibovespa, IMA-B, IHFA, MSCI World, NCI 100%).
- Saídas: KPIs, tabela comparativa (retorno acumulado e anualizado, volatilidade, Sharpe, Sortino, máx. drawdown,
  data do fundo, dias para recuperar, Calmar, melhor e pior mês) contra a carteira atual e benchmarks;
  gráficos de evolução de R$ 10 mil, **retorno acima da carteira atual ou de um benchmark** (p.p.), drawdown;
  tabela e gráfico de sensibilidade de 0 a 30% de NCI tirado proporcionalmente da carteira atual
  (★ = maior Sharpe; clicar numa linha copia aqueles pesos para a carteira simulada); retornos por ano e 12/24/36 meses.
- Fórmulas: retornos diários; anualização com 252 dias úteis; Sharpe e Sortino usam o CDI do mesmo período
  como taxa livre de risco (igual à Hashdex); Sortino usa o desvio só dos dias abaixo do CDI.
- Validação: o motor em JS bate com um cálculo independente em Python (mesmas premissas).

### Números de referência (período inteiro, rebalanceamento mensal, NCI tirado proporcionalmente)

| Cenário | Retorno a.a. | Volatilidade | Sharpe | Máx. drawdown |
|---|---|---|---|---|
| Carteira atual | 7,20% | 7,90% | −0,25 | −19,18% |
| Com 5% NCI (CSV em USD) | 10,67% | 9,03% | 0,16 | −20,46% |
| Com 5% NCI (convertido p/ R$) | 11,89% | 8,42% | 0,32 | −18,55% |

CDI no período: 9,19% a.a. Observação: no período 2020–2025 o Sharpe cresce até o limite de 30%,
porque o período pegou a grande alta de cripto. Não use "maior Sharpe" como recomendação sem discutir
o viés do período (teste também janelas como 2022–2025, que pegam o inverno cripto).

## Análise de cenários com até 5% de NCI (`analise/`)

- **Pergunta:** qual a alocação mais equilibrada entre risco e retorno colocando até 5% de NCI, tirando só
  de ativos de risco (Ibovespa, IHFA, IFIX, Commodities, MSCI World)? CDI e IMA-B nunca são reduzidos.
- **Cenários:** NCI de 0,25% a 5% em passos de 0,25 p.p., saindo de qualquer combinação das 5 classes de risco
  (também em passos de 0,25 p.p.): **53.017 combinações + a carteira original**. Mesmas premissas do simulador
  (dias úteis, rebalanceamento mensal, 252 dias, Sharpe vs CDI).
- **Arquivos:**
  - `analise/motor.py`: motor vetorizado (numpy) da simulação e das métricas.
  - `analise/cenarios_nci.py`: gera `analise/resultados_cenarios.csv` (todas as métricas; ~4 s; fora do git, é reproduzível).
  - `analise/gerar_planilha.py`: gera `analise/simulacao_cenarios_nci.xlsx` (abas Resumo, Por nível de NCI,
    Efeito por ativo, Todos os cenários, Metodologia). Os Δ vs original são fórmulas; depois de gerar, abra no
    Excel e salve (ou recalcule) para gravar os valores.
  - `analise/contribuicao_risco.py`: imprime a matriz de covariância das classes (%² ao ano) e, para a carteira de hoje e
    a com 5% de NCI do Ibovespa, a covariância de cada classe com a carteira, a variância e a contribuição de risco.
  - `analise/filtrar_cenarios.py`: gera `analise/filtros_cenarios_nci.xlsx`, com os 25 melhores por aumento de Sharpe,
    aumento de retorno, queda de volatilidade e melhora do drawdown, a fronteira eficiente (retorno × volatilidade ×
    drawdown, 40 cenários) ordenada por um índice que inclui correlação, e as matrizes de correlação das classes (~1 min).
- **Índice de equilíbrio (0 a 1):** média de 10 critérios normalizados entre o pior e o melhor cenário: Sharpe,
  Sortino, Calmar, Sharpe 2022–2025, Sharpe em R$ (retorno ajustado ao risco) e volatilidade, máx. drawdown,
  pior janela de 12 meses, drawdown de 2022, drawdown em R$ (risco puro).
- **Resultado principal (dados do CSV, período inteiro):**

| Cenário | Retorno a.a. | Vol. | Sharpe | Máx. DD | 2022 | Posição |
|---|---|---|---|---|---|---|
| Carteira original | 7,20% | 7,90% | −0,25 | −19,18% | 5,37% | 53.018ª (última) |
| **5% NCI tirado do Ibovespa (recomendada)** | 10,84% | 8,38% | 0,20 | −19,09% | 0,66% | 1ª |
| 4,5 Ibov + 0,5 MSCI World | 10,81% | 8,41% | 0,19 | −19,15% | 0,79% | 6ª |
| 2,5 Ibov + 2,5 MSCI World | 10,66% | 8,53% | 0,17 | −19,38% | 1,33% | 514ª |
| 1% NCI do Ibovespa (vol. igual à original) | 7,93% | 7,90% | −0,16 | −19,16% | 4,42% | 46.248ª |

- **Leitura:** o Sharpe sobe a cada degrau de NCI até 5%. O Ibovespa é a melhor fonte porque foi o ativo de risco
  mais caro do período (vol. ~25% a.a. para ~2,4% a.a. de retorno): trocar Ibovespa por NCI sobe o retorno sem
  quase mudar a volatilidade nem o drawdown. A recomendada ganha da original em 5 de 6 anos; perde em 2022
  (inverno cripto). Na janela 2022–2025, o melhor Sharpe vem de tirar de Commodities e IFIX.
- **Janelas de 3 anos** (642, uma começando em cada dia útil): a recomendada rendeu mais que a original em **todas**
  (média +2,1 p.p. a.a.; pior caso +0,1 p.p.). Mesmo teste do Market Pulse da Hashdex (p. 33), que achou +3,7 p.p. com outra carteira.
- **Filtros e correlação** (`filtros_cenarios_nci.xlsx`): 5% do Ibovespa lidera Sharpe, drawdown e equilíbrio. Maior retorno
  vem de 1 Ibov + 4 IFIX (10,95% a.a.), mas com volatilidade de 9,00% e drawdown de −19,84%. Só 4 cenários baixam a volatilidade
  (até 1% de NCI do Ibovespa) e só 64 melhoram o drawdown. O NCI tem correlação diária de 0,25 com o Ibovespa: na recomendada,
  a correlação da carteira com o Ibovespa cai de 0,95 para 0,85 e a razão de diversificação sobe de 1,29 para 1,45; em
  compensação, os 5% de NCI respondem por 24% da variância da carteira.
  **Viés do período:** 2020–2025 teve forte alta de cripto e Ibovespa fraco; discutir isso na apresentação.

## Apresentação do case 2 (`apresentacao/`)

- Vai ser apresentada ao vivo: pouco texto por slide, números grandes, mensagem no título. Use o `Hashdex_Template.pptx`
  (layout "Hashdex - Conteúdo" para slides de conteúdo); nada do template da fase 1.
- Estrutura combinada: 1) capa; 2) o que é o Bitcoin; 3) panorama do resto do setor; (próximos a definir).
- `slide03_panorama_setor.pptx` (pronto, com notas do apresentador): "Além do Bitcoin: contratos inteligentes e dólar digital".
  Rosca do mercado em 31/07/2025 (US$ 3,78 tri: BTC 60,9%, ETH 11,8%, stablecoins 6,9%, outras 20,4%) e quatro números:
  Ethereum US$ 446 bi (valor de mercado), stablecoins US$ 260 bi (+59% em 12 meses; GENIUS Act sancionado em 18/07/2025),
  DeFi US$ 136 bi travados (60% no Ethereum) e RWAs ~US$ 25 bi (rwa.xyz, jul/2025). Fontes: CoinMarketCap, Yahoo Finance,
  DefiLlama, rwa.xyz. Para juntar no deck final: copiar o slide no PowerPoint mantendo a formatação de origem.
  Cada tópico tem uma linha "Retorno" (como gera valor para o investidor): ETH com staking de ~3% a.a. e queima de taxas;
  stablecoins não rendem ao detentor (o valor fica com emissoras e redes); DeFi paga juros a quem empresta e alguns
  protocolos recompram o token; RWAs pagam o juro do ativo (T-bill ~4% a.a. em jul/2025). GENIUS Act e "60% do DeFi no
  Ethereum" ficaram nas notas do apresentador.
- `slide_simulacao_sharpe_drawdown.pptx` (posição no deck a definir): "Com 5% de NCI, a carteira rende mais sem cair mais".
  Os dois gráficos de dispersão dos 53 mil cenários feitos pelo grupo (ganho de Sharpe sobre a original × volatilidade e
  retorno × máximo drawdown, originais em `apresentacao/graficos/`) e, embaixo, original (laranja) → recomendada (azul):
  Sharpe −0,25 → 0,20 (ganho de +0,45),
  volatilidade 7,9% → 8,4%, retorno 7,2% → 10,8% a.a., máx. drawdown −19,2% → −19,1%. Os gráficos entram como imagem
  (53 mil pontos pesariam demais como gráfico nativo); para mudar, refaça o PNG a partir de `analise/resultados_cenarios.csv`.
- `slide_por_que_tirar_do_ibov.pptx` (posição no deck a definir; é onde a covariância entra): "O Ibovespa é 18% da carteira,
  mas responde por 52% do risco". Barras 100% empilhadas (gráfico nativo) com peso na carteira, contribuição de risco hoje e
  com 5% de NCI tirado do Ibovespa: Ibovespa 18% do peso → 52% do risco → 32% com NCI; NCI entra com 23%; MSCI World 23%/22%;
  IMA-B 15%/13%; CDI ~0. Números do Ibovespa: 2,4% a.a. no período (CDI 9,2%), vol. 24,8%. Custo de tirar de outra classe em
  vez do Ibovespa, em Sharpe por p.p.: IFIX ≈ 0 (mas só tem 4%), Commodities −0,004, IHFA −0,009, MSCI World −0,010
  (base: 5% só do Ibovespa, Sharpe 0,20). Contribuição de risco = peso × covariância com a carteira ÷ variância da carteira,
  com a covariância dos retornos diários e pesos fixos (vol. 8,2% hoje e 8,6% com NCI; na simulação com rebalanceamento
  mensal, 7,9% e 8,4%). Correlações do Ibovespa nas notas: 0,77 com IHFA, 0,63 com MSCI World, 0,61 com IMA-B, 0,25 com NCI.
  Embaixo do gráfico, tabela com a covariância de cada classe com a carteira (%² ao ano, de `analise/contribuicao_risco.py`),
  hoje → com 5% de NCI: Ibovespa 194,2 → 182,9; NCI 160,9 → 340,5; MSCI World 117,6 → 126,0; IMA-B 41,4 → 38,3;
  variância da carteira 67,7 → 74,0. Ponto principal: mesmo fora da carteira, a covariância do NCI com ela (160,9) é menor
  que a do Ibovespa (194,2); por isso o primeiro p.p. trocado não aumenta o risco (vol. 8,23% → 8,21% com pesos fixos).

- `slide_transicao_alocacao.pptx`: capa de transição da introdução para a alocação (layout "Divisor de Seção", fundo azul),
  "Como alocar na carteira", com um treemap da carteira proposta no estilo da página do Majuba: Renda Fixa 26% (R$ 520 mi),
  Inflação 25% (R$ 500 mi), Ibovespa 13% (R$ 260 mi, −5 p.p.), Cripto (NCI) 5% (R$ 100 mi, +5 p.p., na coluna do Ibovespa,
  de onde sai), Renda Variável Global 13%, IHFA 10%, FII 4%, Commodities 4%. Áreas proporcionais aos pesos.
- **Deck montado pelo grupo:** `HashPUC_Template.pptx` no OneDrive (fora do repositório), editado ao vivo pelo grupo. Em 05/12/2026:
  1 capa, 2 O que é o NCI, 3 O que é o Bitcoin, 4 Adoção do Bitcoin, 5 Além do Bitcoin, 6 Como alocar na carteira (nosso treemap),
  7 outra versão do mesmo slide (feita por outra pessoa, tema verde e dourado), 8 Com 5% de NCI, 9 Ibovespa, 10 Ganha em 5 de 6 anos,
  11 Recomendação para o comitê. O slide de Contato saiu do deck. Ao mexer no deck, confira a lista de slides antes (há edição simultânea).

## Material de referência (`referencias/`, vindo da fase anterior do desafio)

- `Market-Pulse-Q326-BR.pdf` (Hashdex, 43 p., dados até 30/09/2026) e `notas-market-pulse-q326.md` (pontos com página).
  Os mais úteis para nós: **p. 33** (5% em NCI elevou o retorno em todas as janelas de 3 anos, +3,7 p.p. a.a. em média),
  **p. 34** (esperar o "momento certo" valeu a pena em só 52%, 40% e 12% dos casos para 1 mês, 6 meses e 2 anos),
  **p. 31** (NCI: 9 ativos, 87% do mercado investível, BTC 66%), p. 23 (duração das fases de baixa) e p. 25–28 (riscos).
- `case-fase1-hashathon.pdf`: o deck que o grupo entregou na fase 1 (indústria cripto, tese BTC como reserva de valor
  de consenso, stablecoins e RWAs). Bom para ideias e estrutura; os números vão até nov/2026 e precisam ser refeitos até 31/07/2025.
- `estudo-btc-reserva/`: estudo de 20/11/2026 sobre o BTC como reserva de valor (argumentos a favor e contra checados,
  autores, transcrições de 4 vídeos). Conclusão: "ativo de reserva em formação", ainda não reserva estabelecida (caiu junto
  com a bolsa em 2022–2026). Serve para o slide de riscos e para a conversa com o Marcelo: oferta fixa, adoção institucional
  e volatilidade em queda a favor; orçamento de segurança pós-2028, risco quântico e concentração contra. Lembra também o
  **conflito de interesse** (a Hashdex patrocina o desafio) e o **viés do ponto de partida** nos retornos.
- Esses arquivos citam `deck/`, `slides/` e `fontes.yaml` da fase anterior, que não estão neste repositório. A pasta `tools/`
  (pipeline de slides da fase anterior, para PowerPoint no Windows) foi removida em 05/12/2026; se precisar, ela está no
  histórico do git (commit `f772dfb`).

## Outros entregáveis

- `Hashdex_Template.pptx`: template de PowerPoint no padrão visual dos "Materiais de Divulgação"
  da Hashdex (nov/2026): títulos em Cambria, texto em Roboto, fundo azul-marinho com hexágonos,
  painéis `#F7F5F4`, destaque azul `#4D98F1`. 5 layouts (Capa, Divisor de Seção, Visão Geral, Conteúdo,
  Encerramento) e 12 slides de exemplo com dados do HASH11. Roboto precisa estar instalada para ficar idêntico.
- `majuba-family-office.html`: página do cliente (fornecida); o bloco `<script>` tem `CFG`, `FUND`, `DATA`, `CLIENT`.

## Convenções

- Tudo em português do Brasil; números no formato brasileiro (vírgula decimal).
- Mantenha o simulador sem build e sem dependências além do Chart.js por CDN (versão fixa 4.4.1).
- Se mudar dados ou fórmulas, atualize a tabela de números de referência acima.

## Histórico

- 05/12/2026: template .pptx no padrão Hashdex criado a partir dos materiais de divulgação de nov/2026.
- 05/12/2026: simulador próprio (carteira Majuba + NCI), arquivo de contexto e repositório no GitHub (privado).
- 05/12/2026: NCI virou uma classe editável da carteira simulada (padrão 0%); o grupo escolhe de onde tirar.
- 05/12/2026: simulação completa de 53.018 cenários com até 5% de NCI tirado dos ativos de risco; planilha em `analise/`.
- 05/12/2026: material da fase anterior revisado: `referencias/` mantida, `tools/` removida; teste de janelas de 3 anos
  (como no Market Pulse da Hashdex) adicionado à planilha.
- 05/12/2026: planilha de filtros (Sharpe, retorno, volatilidade, drawdown, fronteira eficiente) com correlação.
- 05/12/2026: slide 3 da apresentação (panorama do setor além do Bitcoin), com dados até 31/07/2025.
- 05/12/2026: slide com os gráficos de Sharpe e drawdown dos 53 mil cenários.
- 05/12/2026: gráfico da esquerda trocado pelo de ganho de Sharpe sobre a carteira original (novo zip do grupo).
- 05/12/2026: slide "por que tirar do Ibovespa" (contribuição de risco antes e depois e custo de tirar de outra classe).
- 05/12/2026: tabela de covariância com a carteira (antes e depois) no slide do Ibovespa; script `analise/contribuicao_risco.py`.
- 05/12/2026: capa de transição "Como alocar na carteira" (treemap com 5 p.p. do Ibovespa no NCI), inserida como slide 6 do deck.

## Próximos passos possíveis

- Decidir com o grupo entre dados em USD (CSV) ou R$ (PTAX) para a apresentação.
- Escolher entre as duas versões do slide "Como alocar" (6 e 7 do deck) e apagar a outra.
- Fazer os slides 1 (capa) e 2 (Bitcoin) e os seguintes no mesmo padrão, com dados até 31/07/2025.
- Levar os gráficos do simulador e da análise de cenários para os slides.
- Testar a sensibilidade a rebalanceamento trimestral nos cenários da `analise/`.
- Decidir com o grupo entre a recomendada (5% do Ibovespa) e uma versão de fonte dividida (Ibovespa + MSCI World),
  e levar a comparação com a carteira original para os slides.
- Usar o Market Pulse (p. 33 e 34) e o estudo de reserva de valor nos slides de tese e de riscos.
