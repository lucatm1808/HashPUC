# Contexto do projeto HashPUC (desafio Hashdex)

Arquivo de passagem de bastão para pessoas e agentes de IA que continuarem o trabalho.
Leia tudo antes de mexer no projeto. Atualize a seção "Histórico" ao terminar uma etapa.

## O desafio

Grupo da PUC no desafio da Hashdex (gestora de cripto: ETFs HASH11, BITH11 etc.).
Nosso "cliente" é um gestor fictício, o **Majuba Family Office**, e a tese é avaliar
a inclusão de cripto, via **NCI (Nasdaq CME Crypto Index, base do HASH11)**, na carteira dele.

**Datas de corte por etapa.** No case 2 simulamos estar em 31/07/2025 (dados até essa data). **Na etapa atual
(etapa 3) estamos em 10/10/2026**, 14 meses depois da alocação: use dados até 10/10/2026 e nada posterior.
O material da fase 1 (`referencias/`, Hashathon) tem dados até nov/2026: na etapa 3 dá para usar o que for até 10/10/2026.
Veja a seção "Etapa 3" abaixo.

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
  1 capa ("Cripto na carteira do Majuba Family Office", julho de 2025), 2 O que é o NCI, 3 O que é o Bitcoin, 4 Adoção do Bitcoin, 5 Além do Bitcoin,
  6 Como alocar na carteira (treemap azul; o grupo escolheu esta versão em vez de uma verde e dourada), 7 Com 5% de NCI,
  8 Ibovespa, 9 Ganha em 5 de 6 anos, 10 Recomendação para o comitê. O slide de Contato saiu do deck.
  Ao mexer no deck, confira a lista de slides antes (há edição simultânea).

## Etapa 3: HASH11 na carteira 14 meses depois (data de corte 10/10/2026)

- **Situação:** a alocação de 31/07/2025 (5 p.p. do Ibovespa para o HASH11, R$ 100 mi de R$ 2,0 bi) foi feita. Até 10/10/2026
  o NCI caiu −29,8% (drawdown máximo de −57,1% entre o pico de 06/10/2025 e o fundo de 30/06/2026; +43% desde o fundo) e o
  Ibovespa subiu +57,9%. A posição vale ~R$ 70 mi, 2,8% do fundo. A apresentação é para o **conselho do Majuba** em 10/10/2026:
  explicar a queda e mostrar por que manter o HASH11. Desta vez o grupo **vai apresentar**.
- **Dados novos (na raiz do repositório):** `precos (1).csv` (01/08/2025 a 10/10/2026, mesmas colunas do `precos.csv`) e
  `majuba-family-office (1).html` (posição em 10/10/2026: patrimônio R$ 2.456 mi; Renda Fixa 24,9%, Inflação 24,7%,
  Ibovespa 16,6%, IHFA 9,7%, FII 3,8%, Commodities 4,6%, RV Global 12,9%, Cripto 2,8%).
- **Material da Hashdex desta etapa:** infográfico "Do Topo à Volatilidade: 14 Meses de Cripto em 23 Eventos" (foto enviada pelo
  grupo; eventos de 22/08/2025 a 16/09/2026, NCI −32,37% de 30/07/2025 a 10/10/2026), bom para o slide 3; e o Market Pulse T3'26
  (`referencias/`, dados até 30/09/2026), que agora pode ser usado inteiro.
- **Plano do deck (feito pelo Rodrigo), 9 slides:** 1 Resumo (o fundo rendeu +22,8% contra +17,6% do CDI); 2 O que aconteceu
  (com e sem a alocação: retorno +27,3% sem cripto e +22,8% com, volatilidade 5,85% e 5,80%, drawdown −3,44% e −3,23%,
  custo de oportunidade de R$ 89 mi, sem rebalanceamento); 3 Por que caiu (eventos de curto prazo); 4 Fundamentos intactos;
  5 Instituições não saíram (o grupo decidiu: ETFs e governos, sem a Strategy); 6 Long term holders; 7 Ciclos e volatilidade (dizer "historicamente
  se recuperou", nunca "sempre volta"); 8 Risco sob controle (estresse: NCI −50% custa ~−1,4% do fundo; regra de rebalanceamento);
  9 Recomendação (manter o HASH11, prazo e gatilhos para reavaliar).
- **Deck:** `HASHPUC_APP_FINAL.pptx` no OneDrive (fora do repositório), template novo nas cores do Majuba (verde-escuro `#183D2E`,
  dourado `#C9A45C`, creme `#F6F2EA`, texto secundário `#5E6B62`), Calibri em tudo. Layouts de conteúdo "Conteúdo – estilo DI1"
  (título, subtítulo, navegação de seções, fontes) e "(2 gráficos)"; o slide "Elementos do template" tem as peças para copiar
  (numeração de painel, cartão de KPI, chips, citação, cores; o grupo apagou esse slide do deck). Ordem no fim de 05/12/2026, 13 slides:
  1 capa, 2 Sumário, 3 **Impacto na carteira** (Rodrigo), 4 **Três fases** (Rodrigo), 5 **Fundamentos intactos**, 6 **Instituições não
  saíram**, 7 **Long term holders** (Rodrigo), 8 "Já aconteceu antes, a tendência permanece" (ciclos e volatilidade), 9 Recomendação,
  10 "Mesmo comprando no pico, rebalancear depois da queda compensou", 11 "Em 48 datas de compra, o trimestral teve o melhor resultado
  médio", 12 "Se alocação tivesse ocorrido anteriormente, como performaria?" (em construção pelo grupo) e 13 Obrigado. As cópias originais
  do Rodrigo e o slide "Risco sob controle" saíram. Há edição simultânea: liste os slides antes de mexer, ache o slide pelo título (as
  posições mudam o tempo todo) e confira se o grupo editou o slide à mão antes de substituí-lo (leve as edições para o gerador).
- **Revisão de texto para a entrega (05/12/2026, feita direto no deck):** fontes só com os nomes das entidades, sem datas nem
  parênteses (ex.: "Fontes: blockchain.com, SoSoValue, Hashdex, SEC e BCB."); textos longos viraram uma frase; frases terminam com
  ponto (títulos, títulos de painel e legendas de gráfico ficam sem ponto). Os .pptx de `apresentacao/etapa3/` têm o texto de antes
  dessa revisão: o texto final está no deck.
- **Faixas verdes do slide "Já aconteceu antes"** (ao lado dos hexágonos, 05/12/2026): "O HASH11 repetiu os ciclos do Bitcoin e,
  historicamente, se recuperou das quedas." (o grupo acrescentou "Dessa vez não é nada diferente.") e "O mercado está amadurecendo:
  a volatilidade caiu de 98% para 38% e a queda atual é menor que a de 2022, como a tese indicava."
- **Limpeza de marcas de texto gerado (05/12/2026, direto no deck):** sem "→" nem "·" no texto corrido (só ficaram as setas dos cartões
  de KPI do slide de fundamentos e as que o grupo pôs no slide 12); sinal de menos "−", meia-risca "–" e travessão "—" trocados por hífen
  em todo o deck (inclusive tabelas e notas, pelo Substituir do PowerPoint); legendas de gráfico sem datas ("base 100 na estreia",
  "Capitalização de mercado do Bitcoin (US$ tri)"); títulos em caixa de frase ("Do topo à volatilidade: 14 meses de cripto em três
  fases"); legendas dos 14 eventos reescritas sem ponto e vírgula; frases mecânicas trocadas ("das 48 datas entre as 3 melhores, mais
  que as outras"). As datas dos eventos e dos picos de compra ficaram, porque são conteúdo. A nota de método do slide 11 ("Média das
  48 simulações, sem custos…") saiu do lugar das fontes.
- **Páginas do Rodrigo** (`Hashaton_rodrigo_desafio2.pptx`, na raiz, 16 páginas no template da Hashdex): as páginas 13, 15 e 16 foram
  levadas para o nosso template **sem mudar conteúdo** (texto, notas e dados dos gráficos idênticos; as partes do gráfico e a planilha
  embutida foram copiadas, só com cores do Majuba e Calibri). Saíram só as marcas do template dele (faixa "Hashdex Nasdaq CME Crypto
  Index FI", "Hashathon 2026 · Hashdex University Challenge", "Hashdex | 2026", número da página); entrou a nossa navegação. As fontes
  longas ficam no rodapé em duas linhas. Nas 13 e 16 o subtítulo ficou vazio (ele não tem). Na 15, fases: 1 em dourado-escuro `#8A6428`,
  2 em terracota `#A94B32` (a paleta não tem vermelho), 3 em musgo `#4F7A5C`.
  - `apresentacao/etapa3/slide_impacto_carteira.pptx` (p. 13): "Impacto na Carteira: 5% de HASH11 no lugar do Ibovespa", base 100 de
    31/07/2025 a 09/10/2026, original 127 × com HASH11 123, tabela de indicadores (retorno 27,3% × 22,8%, Sharpe 1,35 × 0,73).
  - `apresentacao/etapa3/slide_tres_fases.pptx` (p. 15): "Do Topo à Volatilidade: 14 Meses de Cripto em Três Fases", NCI acumulado com
    as três fases (−33,20%, −35,81%, +43,36%) e os 14 eventos.
  - `apresentacao/etapa3/slide_long_term_holders.pptx` (p. 16): "Bitcoin em mãos mais pacientes", fatia STH × LTH por mês (BGeometrics).
  - As cópias originais entraram pelo menu Inserir > Slides de > Reutilizar Slides (mantém a formatação de origem; o `paste object` do
    AppleScript não tem essa opção).
- **Slide 4, Fundamentos intactos** (`apresentacao/etapa3/slide04_fundamentos_intactos.pptx`, com notas): "O preço caiu, mas os
  fundamentos da tese seguem de pé". Quatro pilares, cada um com o status "Avançou", um número de 31/07/2025 → 10/10/2026 e **uma frase
  só** (o grupo pediu menos texto, porque vai apresentar: no slide fica só o que se fala; os detalhes estão nas notas, que começam por
  um roteiro de 1 minuto). Frases: "A rede ficou mais segura, mesmo com o BTC mais barato"; "Os ETFs seguiram captando durante a queda";
  "Os governos guardaram o BTC; nenhum grande vendeu"; "Os EUA definiram o BTC como commodity". Faixa: "Caiu o preço (BTC −30%), não a
  tese: nenhum dos quatro pilares piorou." A lei CLARITY (adiada no Senado em set/2026) saiu do slide porque o grupo a apagou no deck;
  está nas notas. Números e fontes por pilar:
  - **Oferta escassa:** hashrate (média de 7 dias) 895 → 988 EH/s (+10%) com o BTC de US$ 117,8 mil para US$ 82,6 mil
    (−30%); 19,90 → 20,10 mi de BTC emitidos (o 20º milhão saiu em mar/2026); emissão de 0,8% ao ano, 0,4% depois de 2028.
    Fonte: blockchain.com. O hashrate chegou a 826 EH/s no fim de jan/2026.
  - **Adoção:** fluxo líquido acumulado dos ETFs spot de BTC nos EUA de US$ 55,0 bi para US$ 57,2 bi (+US$ 2,2 bi com o BTC −30%);
    no fundo do preço (30/06/2026) o acumulado estava em US$ 51,2 bi, só 7% abaixo do de jul/2025, com o BTC 49% abaixo
    (pico do fluxo: US$ 62,7 bi em 09/10/2025). Série do gráfico do deck do Hashathon (p. 6 de `referencias/case-fase1-hashathon.pdf`);
    o SoSoValue dava ~US$ 57,6 bi no início de out/2026. Também: Vanguard liberou ETFs de cripto para 50 mi de clientes
    (02/12/2025) e o Bank of America passou a recomendar 1% a 4% (05/01/2026); os 2,8% do Majuba estão nessa faixa.
  - **Reserva de Valor:** BTC do governo dos EUA ~198 mil → ~328 mil: o DOJ apreendeu 127.271 BTC do Prince Group (14/10/2025)
    e, pela ordem executiva de mar/2025 (Reserva Estratégica de Bitcoin), o BTC apreendido é guardado, não leiloado. Governos
    somam ~598 mil BTC (set/2026; Market Pulse p. 22), +80% desde 2020; EUA, China e Reino Unido não reduziram na queda.
    Novos compradores: Texas (US$ 5 mi em IBIT, 20/11/2025) e banco central tcheco (carteira de teste de US$ 1 mi, 13/11/2025).
    A correlação com o ouro saiu do slide (pedido do grupo). Pergunta provável do conselho, nas notas: o ouro subiu 27%
    (US$ 3.291 → 4.194) e o BTC foi de 10% para 5,7% do valor do ouro.
- **Slide 5, Instituições não saíram** (`apresentacao/etapa3/slide05_instituicoes.pptx`, com notas): "Na queda, as instituições de
  longo prazo não saíram". Dois painéis com gráficos nativos vindos do deck do Hashathon, cortados em 10/10/2026 (o grupo tirou um
  terceiro, de investidores 13F, e pediu os dois maiores):
  - **ETFs:** fluxo líquido acumulado (área, US$ bi) × preço do BTC (linha, US$ mil, blockchain.com) de 31/07/2025 a 10/10/2026:
    55,0 → 51,2 (30/06/2026) → 57,2, com o BTC 117,8 → 60,1 → 82,6. No fundo, preço −49% e fluxo −7%. Os ETFs guardam ~1,29 mi BTC
    (08/10/2026, Finbold/Tokenpost), 6% da oferta.
  - **Governos:** BTC sob custódia por país (barras empilhadas, mil BTC), 2020 a set/2026: total 331,9 → 471,0 (2024) → 599,6 (2025)
    → 598,4; EUA 198 → 328,4, China 190 e Reino Unido 61,2 constantes; "Outros" 20,0 → 18,8 (vendas do Butão), por isso as notas
    falam em "os grandes não venderam".
  - **13F, só nas notas (para perguntas):** CoinShares, Bitcoin 13F Q2 2026 (09/10/2026). No 2º tri de 2026, o trimestre do fundo,
    as gestoras 13F foram de 261 para 264 mil BTC via ETFs (+1,3%), com os ETFs no total −6,3%, fora do 13F −8,3% e hedge funds −22%
    (48,6 → 37,8 mil); fatia 13F nos ETFs 20,8% → 22,4%. Abu Dhabi 8,4 mil BTC (mantido), Morgan Stanley 10,4 mil. Harvard cortou o
    IBIT em 21% (4º tri/25) e 43% (1º tri/26) antes de manter no 2º tri. Os 13F do 3º tri só saem em nov/2026.
  - Os números de ETFs e governos repetem os dos cards 2 e 3 do slide 4; o grupo pode enxugar um dos dois.
  - Como foi feito: gráficos gerados com pptxgenjs (com planilha embutida), ajustados no XML (rótulos só em alguns pontos, Calibri)
    e montados sobre o layout "Conteúdo – estilo DI1" da cópia do template.
- **Dicas técnicas:** "Salvar uma Cópia" no PowerPoint para Mac troca a janela aberta para a cópia local; reabra o original pelo
  Abrir Recentes. Para levar um slide ao deck: abrir o .pptx, `copy object` do slide, fechar a origem, `activate`, `go to slide`
  `activate pane 1 of w` (painel de miniaturas; confira `active of pane 1 of w`) e `paste object` (o slide entra depois do slide
  indicado). Sem o painel de miniaturas ativo, o PowerPoint cola o slide como imagem dentro do slide atual. Os layouts do template têm caminhos locais no texto alternativo
  das imagens; a cópia no repositório já foi limpa.

## Material de referência (`referencias/`, vindo da fase anterior do desafio)

- `Market-Pulse-Q326-BR.pdf` (Hashdex, 43 p., dados até 30/09/2026) e `notas-market-pulse-q326.md` (pontos com página).
  Os mais úteis para nós: **p. 33** (5% em NCI elevou o retorno em todas as janelas de 3 anos, +3,7 p.p. a.a. em média),
  **p. 34** (esperar o "momento certo" valeu a pena em só 52%, 40% e 12% dos casos para 1 mês, 6 meses e 2 anos),
  **p. 31** (NCI: 9 ativos, 87% do mercado investível, BTC 66%), p. 23 (duração das fases de baixa) e p. 25–28 (riscos).
- `case-fase1-hashathon.pdf`: o deck que o grupo entregou na fase 1 (versão final de 22/11/2026; indústria cripto, tese BTC como
  reserva de valor de consenso, stablecoins e RWAs). O texto de cada página está em `case-fase1-hashathon.md` (leia este, gasta
  menos), e o enunciado da fase 1 em `enunciado-fase1-hashathon.md`. Os números vão até nov/2026: na etapa 3, use só até 10/10/2026.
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
- 05/12/2026: início da etapa 3 (data de corte 10/10/2026): slide 4 "Fundamentos intactos" no template novo, inserido no
  `HASHPUC_APP_FINAL` (posição 6, antes de "Elementos do template").
- 05/12/2026: slide 4 revisado a pedido do grupo: Adoção mostra o fluxo dos ETFs (não só a Vanguard) e Reserva de Valor mostra os
  governos guardando BTC (saiu a correlação com o ouro); trocado no deck na posição 4. Texto do deck e do enunciado da fase 1 em
  `referencias/` (.md) e PDF do deck atualizado para a versão final.
- 05/12/2026: slide 5 "Instituições não saíram" (ETFs, governos e investidores 13F, sem a Strategy), com os gráficos do Hashathon
  atualizados até 10/10/2026, inserido no deck na posição 5.
- 05/12/2026: slide 5 revisado: saiu o painel 13F (ficou nas notas) e os dois gráficos cresceram; trocado no deck.
- 05/12/2026: slide "Fundamentos intactos" enxugado (um número e uma frase por pilar; detalhes e roteiro nas notas); trocado no deck,
  agora na posição 2.
- 05/12/2026: páginas 13, 15 e 16 do Rodrigo levadas para o template do Majuba sem mudar conteúdo (posições 2, 3 e 6 do deck) e
  cópias originais no fim do deck para conferência.
- 05/12/2026: revisão de texto do deck para a entrega: fontes enxutas e sem datas, textos longos em uma frase, pontuação final.
- 05/12/2026: textos nas faixas verdes do slide "Já aconteceu antes" (o padrão se manteve; a volatilidade caiu, como a tese dizia).
- 05/12/2026: limpeza de marcas de texto gerado no deck (setas, pontos médios, travessões, sinais de menos, datas em legendas,
  frases mecânicas).

## Próximos passos possíveis

- Etapa 3: terminar o slide 12 ("Se alocação tivesse ocorrido anteriormente", falta o "a" no título e o "?%" de dez/24) e decidir se as
  notas do apresentador ficam no arquivo entregue (as do slide de fundamentos têm roteiro e detalhes para perguntas).
- Etapa 3: fazer os slides 1–3 e 6–9 do plano do Rodrigo, com dados até 10/10/2026 (pendências dele: catalisadores da queda,
  long term holders, ciclos anteriores, regra de rebalanceamento e cenário de estresse).
- Etapa 3: combinar os nomes das seções da navegação.
- Etapa 3: decidir se os cards 2 e 3 do slide 4 (fluxo dos ETFs e BTC dos EUA) ficam como estão ou trocam de número, já que o slide 5
  mostra os mesmos dados em gráfico.

- Decidir com o grupo entre dados em USD (CSV) ou R$ (PTAX) para a apresentação.
- Fazer os slides 1 (capa) e 2 (Bitcoin) e os seguintes no mesmo padrão, com dados até 31/07/2025.
- Levar os gráficos do simulador e da análise de cenários para os slides.
- Testar a sensibilidade a rebalanceamento trimestral nos cenários da `analise/`.
- Decidir com o grupo entre a recomendada (5% do Ibovespa) e uma versão de fonte dividida (Ibovespa + MSCI World),
  e levar a comparação com a carteira original para os slides.
- Usar o Market Pulse (p. 33 e 34) e o estudo de reserva de valor nos slides de tese e de riscos.
