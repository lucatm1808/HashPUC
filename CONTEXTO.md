# Contexto do projeto HashPUC (desafio Hashdex)

Arquivo de passagem de bastão para pessoas e agentes de IA que continuarem o trabalho.
Leia tudo antes de mexer no projeto. Atualize a seção "Histórico" ao terminar uma etapa.

## O desafio

Grupo da PUC no desafio da Hashdex (gestora de cripto: ETFs HASH11, BITH11 etc.).
Nosso "cliente" é um gestor fictício, o **Majuba Family Office**, e a tese é avaliar
a inclusão de cripto, via **NCI (Nasdaq CME Crypto Index, base do HASH11)**, na carteira dele.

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

## Próximos passos possíveis

- Decidir com o grupo entre dados em USD (CSV) ou R$ (PTAX) para a apresentação.
- Levar os gráficos do simulador para o template de slides.
- Testar janelas de estresse (2022) e a sensibilidade a rebalanceamento trimestral.
