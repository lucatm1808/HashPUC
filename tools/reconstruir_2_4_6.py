"""reconstruir_2_4_6.py: cria os specs dos slides 2, 4 e 6 a partir do deck original (Fase 7, correção da conferência).

Mantém o conteúdo do Rodrigo e corrige só a forma: acentuação, "U$" -> "US$", itálico em termos estrangeiros,
ênfase de no máximo um trecho por conclusão, títulos de gráfico com unidade. Gráficos refeitos pelo chart_engine a
partir dos dados embutidos nos originais (ou do CSV de origem, quando o gráfico não tinha dados embutidos).
Textos do slide 6 (4 linhas) e o do bloco largo do slide 2 (números que não batem com o CSV) entram como PROPOSTA,
com o original guardado em `texto_original`, para aprovação.

Uso: python tools/reconstruir_2_4_6.py
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "fetchers"))
from common import write_csv_prov  # noqa: E402

CACHE = ROOT / "deck" / "build" / "charts-style" / "data"
DL = Path(r"C:\Users\UKGC\Downloads")


def runs(txt: str) -> list[dict]:
    """**ênfase** (negrito sublinhado) e _itálico_ -> runs do spec."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*)", txt):
        if not part:
            continue
        enf = part.startswith("**")
        inner = part[2:-2] if enf else part
        for q in re.split(r"(_[^_]+_)", inner):
            if not q:
                continue
            it = q.startswith("_") and q.endswith("_") and len(q) > 2
            r = {"t": q[1:-1] if it else q}
            if enf:
                r["enfase"] = True
            if it:
                r["italico"] = True
            out.append(r)
    return out


def texto(txt: str, original: str | None = None, proposta: bool = False) -> dict:
    d = {"runs": runs(txt), "rascunho": txt}
    if original:
        d["original"] = original
    if proposta:
        d["proposta"] = True
    return d


def copiar(nome_cache: str, destino: Path, rename: dict | None = None, prov: dict | None = None) -> str:
    df = pd.read_csv(CACHE / f"{nome_cache}.csv")
    if rename:
        df = df.rename(columns=rename)
    destino.parent.mkdir(parents=True, exist_ok=True)
    write_csv_prov(df, destino, prov or {"fonte": "dados embutidos no gráfico original do deck", "coleta": "cache do gráfico"})
    return f"data/{destino.name}"


def salvar(slug: str, spec: dict) -> None:
    d = ROOT / "slides" / slug
    (d / "preview").mkdir(parents=True, exist_ok=True)
    (d / "spec.yaml").write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print("spec:", (d / "spec.yaml").relative_to(ROOT))


# ------------------------------------------------------------------ slide 2: Panorama
def slide2():
    d = ROOT / "slides" / "02-panorama" / "data"
    a1 = copiar("chart1", d / "g1_clean.csv", {"serie_": "Outros"},
                {"fonte": "LlamaAI (DefiLlama), arquivo btc_dominance.xlsx de 10/11/2026", "coleta": "cache do gráfico original"})
    a2 = copiar("chart2", d / "g2_clean.csv", {"max_total_mcap_trilhoes_usd": "mcap"},
                {"fonte": "LlamaAI (DefiLlama), valor-de-mercado-total-de-cripto-mensal-2017-2026.csv de 12/11/2026",
                 "ressalva": "capitalização total = soma dos tokens rastreados pelo DefiLlama (proxy); sem conferência independente gratuita"})
    src = DL / "btc-ap-s-halvings-ndice-100-no-dia-do-halving-730-dias-2016-2020-2024.csv"
    c = pd.read_csv(src)
    c.columns = ["dias", "ciclo_2016", "ciclo_2020", "ciclo_2024"]
    write_csv_prov(c, d / "g3_clean.csv", {"fonte": "LlamaAI (DefiLlama), " + src.name + " de 12/11/2026",
                                           "transformacao": "colunas renomeadas; o gráfico original não tinha dados embutidos (#N/A)"})
    picos = {}
    for col in ("ciclo_2016", "ciclo_2020", "ciclo_2024"):
        i = c[col].idxmax()
        v, dia = c.loc[i, col] / 100, int(c.loc[i, "dias"])
        txt = f"{v:.0f}x em {dia} dias" if v >= 10 else f"{v:.1f}x em {dia} dias".replace(".", ",")
        picos[col] = (dia, txt)
    spec = {
        "slide": 2, "tema": "1. Panorama", "layout": "Quatro graficos", "titulo": "Panorama do Setor",
        "subtitulo": "Um mercado maior, mais concentrado em Bitcoin e com quedas cada vez menores",
        "status": "texto", "origem": "reconstrução do slide original (Fase 7): forma corrigida, conteúdo do Rodrigo",
        "fontes": [{"nome": "DefiLlama (via LlamaAI)", "data_consulta": "2026-11-12"}],
        "blocos": [
            {"id": "g1", "posicao": "cima_esquerda", "arquetipo": "empilhado_100",
             "titulo_grafico": "_Share_ da capitalização do mercado cripto por ativo (%), 2016–2026",
             "dados": {"arquivo_limpo": a1, "origem_final": "llamaai (cache do gráfico)", "veredito": "nao_verificado"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
             "series": [{"coluna": "BTC", "cor": "accent2"}, {"coluna": "ETH", "cor": "eth"},
                        {"coluna": "Stablecoins", "cor": "stable"}, {"coluna": "Outros", "cor": "outros"}],
             "eixo_y": {"formato": "0%", "min": 0, "max": 1, "passo": 0.2}, "legenda": "baixo",
             "texto": texto("O mercado cripto é altamente concentrado em BTC, ETH e _stablecoins_, com a **dominância do Bitcoin** sobre as _altcoins_ tendo subido nos últimos 5 anos.")},
            {"id": "g2", "posicao": "cima_direita", "arquetipo": "linha_pontos",
             "titulo_grafico": "Capitalização do mercado cripto (US$ tri), 2017–2026",
             "dados": {"arquivo_limpo": a2, "origem_final": "llamaai (cache do gráfico)", "veredito": "nao_confiavel_sem_conferencia"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
             "series": [{"coluna": "mcap", "nome": "Capitalização (US$ tri)", "cor": "accent1"}],
             "eixo_y": {"formato": "0.0", "min": 0, "max": 5, "passo": 1}, "legenda": "nenhuma",
             "rotulos": [{"serie": "mcap", "pontos": [12, 24, 58, 105], "posicao": "t", "formato": "0.00"},
                         {"serie": "mcap", "pontos": [71, 114], "posicao": "b", "formato": "0.00"}],
             "anotacoes": [{"tipo": "colchete_queda", "serie": "mcap", "de": "2018-01-01", "ate": "2019-01-01"},
                           {"tipo": "colchete_queda", "serie": "mcap", "de": "2021-11-01", "ate": "2022-12-01"},
                           {"tipo": "colchete_queda", "serie": "mcap", "de": "2025-10-01", "ate": "2026-07-01"}],
             "texto": texto("O mercado superou US$ 4 tri em 2025, tendo crescido de forma cíclica e com fortes quedas. Seu teor é altamente especulativo, oscilando entre ganância e medo. **As quedas cada vez menores indicam maturação gradual do setor.**")},
            {"id": "g3", "posicao": "baixo_esquerda", "arquetipo": "linha_evento",
             "titulo_grafico": "Variação do preço do BTC após o _halving_ (base 100 no dia do _halving_, escala log)",
             "dados": {"arquivo_limpo": "data/g3_clean.csv", "origem_final": "llamaai (CSV de origem)", "veredito": "nao_verificado"},
             "eixo_x": {"tipo": "numero", "formato": '0"d"', "passo_rotulos": 90},
             "series": [{"coluna": "ciclo_2016", "nome": "2016", "cor": "eth", "espessura": 1.5},
                        {"coluna": "ciclo_2020", "nome": "2020", "cor": "accent1", "espessura": 1.5},
                        {"coluna": "ciclo_2024", "nome": "2024", "cor": "accent2", "espessura": 3}],
             "eixo_y": {"formato": "#,##0", "log": 2, "min": 50, "max": 4000}, "legenda": "nenhuma",
             "rotulos": ([{"serie": col, "pontos": [picos[col][0]], "posicao": pos, "texto": picos[col][1]}
                          for col, pos in (("ciclo_2016", "l"), ("ciclo_2020", "b"), ("ciclo_2024", "b"))]
                         + [{"serie": col, "pontos": ["ultimo"], "posicao": "r", "texto": col[-4:]}
                            for col in ("ciclo_2016", "ciclo_2020", "ciclo_2024")]),
             "anotacoes": [{"tipo": "faixa", "de": 500, "ate": 560, "rotulo": "janela do pico"}],
             "texto": texto(
                 "Nos três últimos ciclos, o Bitcoin atingiu o pico entre 525 e 547 dias após o _halving_. A alta, porém, encolheu de 30x para 2x, um sinal de que o mercado está maior e menos explosivo. Com o impacto cada vez menor do _halving_ na oferta do Bitcoin, **permanece incerto se o ciclo de quatro anos continuará se repetindo**.",
                 original="Nos três últimos ciclos, o Bitcoin atingiu o pico entre 529 e 553 dias após o halving. A alta, porém, encolheu de 28x para 1,9x [...] continuara se repetindo.",
                 proposta=True)},
        ],
    }
    salvar("02-panorama", spec)


# ------------------------------------------------------------------ slide 4: Infraestrutura
def slide4():
    d = ROOT / "slides" / "04-infraestrutura" / "data"
    a1 = copiar("chart8", d / "g1_clean.csv", None, {"fonte": "LlamaAI (DefiLlama), binance-vs-dex-weekly-volume-5-years.csv de 13/11/2026",
                                                      "ressalva": "spot + perps; sem conferência independente gratuita (Fase 5)"})
    a2 = copiar("chart9", d / "g2_clean.csv", {"IBIT market share": "ibit", "Coinbase market share": "coinbase"},
                {"fonte": "The Block Data (Artemis), 'Spot Bitcoin ETF AUM', lido em 12/11/2026; custódia: CryptoSlate (12/04/2026)",
                 "url": "https://www.theblock.co/data/etfs/spot-bitcoin-etf-assets"})
    a3 = copiar("chart10", d / "g3_clean.csv", {"USDT (US$ bi)": "usdt", "USDC (US$ bi)": "usdc", "serie_": "strategy"},
                {"fonte": "Strategy (strategy.com/ledger), Blockchain.com (oferta de BTC), DefiLlama (USDT e USDC), lidos em 12/11/2026"})
    a4 = copiar("chart11", d / "g4_clean.csv", {"serie_": "USDC", "serie__2": "Binance", "serie__3": "Terra/Luna", "serie__4": "FTX"},
                {"fonte": "LlamaAI (DefiLlama), crypto-market-cap-after-each-event-day-0-100.csv de 13/11/2026"})
    spec = {
        "slide": 4, "tema": "3. Infraestrutura e participantes", "layout": "1_Quatro graficos",
        "titulo": "Infraestrutura e Participantes",
        "subtitulo": "O mercado possui 6 grandes nomes: Binance, Coinbase, BlackRock, Strategy, Tether e Circle",
        "status": "texto", "origem": "reconstrução do slide original (Fase 7): forma corrigida, conteúdo do Rodrigo",
        "fontes": [{"nome": "DefiLlama", "data_consulta": "2026-11-13"}, {"nome": "The Block Data (Artemis)", "data_consulta": "2026-11-12"},
                   {"nome": "CryptoSlate", "data_consulta": "2026-11-12"}, {"nome": "Strategy", "data_consulta": "2026-11-12"},
                   {"nome": "Blockchain.com", "data_consulta": "2026-11-12"}, {"nome": "CoinGecko", "data_consulta": "2026-11-13"}],
        "blocos": [
            {"id": "g1", "posicao": "cima_esquerda", "arquetipo": "empilhado_100",
             "titulo_grafico": "_Market share_ de volume negociado na Binance vs. nas DEXs (_spot_ + _perps_), 2021–2026",
             "dados": {"arquivo_limpo": a1, "origem_final": "llamaai (cache do gráfico)", "veredito": "nao_confiavel_sem_conferencia"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "days"},
             "series": [{"coluna": "Binance", "cor": "accent1", "tipo": "coluna"}, {"coluna": "DEXs", "cor": "accent2", "tipo": "coluna"}],
             "eixo_y": {"formato": "0%", "min": 0, "max": 1, "passo": 0.2},
             "rotulos": [{"serie": "Binance", "pontos": [3, 255], "posicao": "ctr", "formato": "0%", "modo": "participacao", "cor": "bg1"},
                         {"serie": "DEXs", "pontos": [3, 255], "posicao": "inEnd", "formato": "0%", "modo": "participacao", "cor": "bg1"}],
             "texto": texto("A Binance possui mais de 30% de _share_ do volume _spot_ e _perps_ negociado em CEXs, sendo a _exchange_ mais líquida do mercado. No entanto, **a infraestrutura descentralizada tem ganhado mais espaço nos últimos anos**.")},
            {"id": "g2", "posicao": "cima_direita", "arquetipo": "linha_pontos",
             "titulo_grafico": "_Market share_ do IBIT no AUM de ETFs de Bitcoin e da Coinbase na custódia (%), 2024–2026",
             "dados": {"arquivo_limpo": a2, "origem_final": "coleta própria (The Block Data)", "veredito": "conferido_na_planilha"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
             "series": [{"coluna": "ibit", "nome": "IBIT", "cor": "accent1"}, {"coluna": "coinbase", "nome": "Coinbase (custódia)", "cor": "accent2"}],
             "eixo_y": {"formato": "0%", "min": 0, "max": 1, "passo": 0.2},
             "rotulos": [{"serie": "ibit", "pontos": ["primeiro"], "posicao": "r", "formato": "0%"},
                         {"serie": "ibit", "pontos": ["ultimo"], "posicao": "b", "formato": "0%"},
                         {"serie": "coinbase", "pontos": ["primeiro", "ultimo"], "posicao": "t", "formato": "0%"}],
             "texto": texto("O IBIT, da BlackRock, passou de 11% para 62% do AUM dos ETFs _spot_ de Bitcoin desde 2024. A Coinbase custodia 81% desses ativos.")},
            {"id": "g3", "posicao": "baixo_esquerda", "arquetipo": "coluna_linha",
             "titulo_grafico": "USDT e USDC em circulação (US$ bi) e BTC da Strategy (% da oferta total), 2021–2026",
             "dados": {"arquivo_limpo": a3, "origem_final": "coleta própria (Strategy, Blockchain.com, DefiLlama)", "veredito": "confiavel"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
             "series": [{"coluna": "usdt", "nome": "USDT (US$ bi)", "cor": "stable", "empilhado": "normal"},
                        {"coluna": "usdc", "nome": "USDC (US$ bi)", "cor": "usdc", "empilhado": "normal"},
                        {"coluna": "strategy", "nome": "Strategy (% da oferta de BTC)", "tipo": "linha", "eixo": "secundario", "cor": "accent2"}],
             "eixo_y": {"formato": "#,##0", "min": 0, "max": 500, "passo": 100},
             "eixo_y2": {"formato": "0%", "min": 0, "max": 0.05, "passo": 0.01},
             "rotulos": [{"serie": "usdc", "pontos": [50], "posicao": "inEnd", "formato": '"US$ "#,##0" bi"', "modo": "acumulado"},
                         {"serie": "strategy", "pontos": ["primeiro", "ultimo"], "posicao": "t", "formato": "0.0%"}],
             "texto": texto("A Strategy multiplicou por 7x sua fatia da oferta de BTC desde 2021 e já detém **mais de 4% do total**. Enquanto isso, a Tether e a Circle concentram 86% das _stablecoins_, o que reflete a **demanda por dólar digital**.")},
            {"id": "g4", "posicao": "baixo_direita", "arquetipo": "linha_evento",
             "titulo_grafico": "Valor de mercado cripto nos 14 dias após cada evento (base 100)",
             "dados": {"arquivo_limpo": a4, "origem_final": "llamaai (cache do gráfico)", "veredito": "nao_verificado"},
             "eixo_x": {"tipo": "numero", "formato": '0"d"', "passo_rotulos": 2},
             "series": [{"coluna": "USDC", "nome": "Depeg do USDC", "cor": "accent1"}, {"coluna": "Binance", "nome": "Hack da Binance", "cor": "accent2"},
                        {"coluna": "Terra/Luna", "cor": "accent5"}, {"coluna": "FTX", "cor": "accent3"}],
             "eixo_y": {"formato": "0", "min": 60, "max": 140, "passo": 20},
             "rotulos": [{"serie": c, "pontos": ["ultimo"], "posicao": p, "formato": "0%", "fator": 0.01, "offset": -1, "sinal": True}
                         for c, p in (("USDC", "r"), ("Binance", "t"), ("Terra/Luna", "r"), ("FTX", "b"))],
             "texto": texto("**O mercado reage mal quando um grande participante falha**: FTX e Terra/Luna caíram 23% e 18% em 14 dias. O USDC subiu por fatores macro, e a Binance caiu só 10% porque não chegou a quebrar.")},
        ],
    }
    salvar("04-infraestrutura", spec)


# ------------------------------------------------------------------ slide 6: Formas de acesso
def slide6():
    d = ROOT / "slides" / "06-formas-de-acesso" / "data"
    a1 = copiar("chart13", d / "g1_clean.csv", {"serie_": "btc", "serie__2": "mnav"},
                {"fonte": "Strategy (purchases, ledger, shares), Yahoo Finance; conferido com BitcoinTreasuries; lido em 13/11/2026"})
    a2 = copiar("chart14", d / "g2_clean.csv", {"serie__2": "dex"},
                {"fonte": "LlamaAI (DefiLlama), dex-share-of-spot-volume-60-days-before-after-ftx-2022-11-08.csv de 14/11/2026"})
    a3 = copiar("chart12", d / "g3_clean.csv", {"serie_": "fluxo", "serie__2": "btc"},
                {"fonte": "LlamaAI, btc-etfs-eua-fluxo-acumulado-x-pre-o-di-rio-2024.csv de 13/11/2026"})
    spec = {
        "slide": 6, "tema": "5. Formas de acesso", "layout": "1_Quatro graficos", "titulo": "Formas de Acesso",
        "subtitulo": "DEXs e CEXs, ETFs, ações de _treasury companies_, derivativos (_perps_)",
        "status": "texto", "origem": "reconstrução do slide original (Fase 7); bloco 4 vazio, passa pelo /slide depois",
        "fontes": [{"nome": "Strategy", "data_consulta": "2026-11-13"}, {"nome": "Yahoo Finance", "data_consulta": "2026-11-13"},
                   {"nome": "DefiLlama", "data_consulta": "2026-11-14"}, {"nome": "CoinShares", "data_consulta": "2026-11-13"}],
        "blocos": [
            {"id": "g1", "posicao": "cima_esquerda", "arquetipo": "area_linha",
             "titulo_grafico": "mNAV máximo e BTC acumulado da Strategy (mi de BTC), 2021–2026",
             "dados": {"arquivo_limpo": a1, "origem_final": "coleta própria (Strategy)", "veredito": "conferido_na_planilha"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
             "series": [{"coluna": "btc", "nome": "BTC acumulado (mi)", "tipo": "area", "eixo": "secundario", "cor": "accent2_claro"},
                        {"coluna": "mnav", "nome": "mNAV", "tipo": "linha", "cor": "accent1"}],
             "eixo_y": {"formato": '0"x"', "min": 0, "max": 4, "passo": 1},
             "eixo_y2": {"formato": "0.00,,", "min": 0, "max": 1000000, "passo": 250000},
             "rotulos": [{"serie": "mnav", "pontos": [2], "posicao": "t", "formato": '0.00"x"'},
                         {"serie": "mnav", "pontos": ["pico"], "posicao": "r", "formato": '0.00"x"'},
                         {"serie": "mnav", "pontos": ["ultimo"], "posicao": "b", "formato": '0.00"x"'},
                         {"serie": "btc", "pontos": ["ultimo"], "posicao": "t", "formato": '0," mil"'}],
             "texto": texto(
                 "As _treasury companies_ dão exposição indireta a cripto via ações. A Strategy compra BTC com dívida e novas ações, o que **alavanca a exposição**, mas o acionista paga prêmio sobre o BTC (mNAV) e assume o **risco da dívida**.",
                 original="[...] e assume o risco da dívida. Antes dos ETFs, era a via de fundos restritos a regulados.", proposta=True)},
            {"id": "g2", "posicao": "cima_direita", "arquetipo": "coluna_linha",
             "titulo_grafico": "Participação das DEXs no volume _spot_ ao redor do _crash_ da FTX (%)",
             "dados": {"arquivo_limpo": a2, "origem_final": "llamaai (cache do gráfico)", "veredito": "nao_verificado"},
             "eixo_x": {"tipo": "numero", "formato": '\\+0"d";\\-0"d";0"d"', "passo_rotulos": 20},
             "series": [{"coluna": "dex", "nome": "DEXs", "tipo": "linha", "cor": "accent1", "espessura": 1.75}],
             "eixo_y": {"formato": '0"%"', "min": 0, "max": 25, "passo": 5}, "legenda": "cima",
             "rotulos": [{"serie": "dex", "pontos": ["pico"], "posicao": "r", "formato": '0.0"%"'}],
             "anotacoes": [{"tipo": "evento", "x": 0, "rotulo": "Crash da FTX"},
                           {"tipo": "media", "serie": "dex", "de": -60, "ate": -1, "nome": "Média antes", "formato": '0.0"%"', "cor": "accent5"},
                           {"tipo": "media", "serie": "dex", "de": 1, "ate": 60, "nome": "Média depois", "formato": '0.0"%"', "cor": "accent2"}],
             "texto": texto(
                 "A quebra da FTX expôs o **risco de custódia das CEXs**: o _share_ das DEXs foi a 19,3% em dois dias, mas a média voltou perto da anterior (7,6% vs. 6,1%). As CEXs atendem **quem quer simplicidade**; as DEXs, quem domina carteiras.",
                 original="[...] já que as CEXs atendem quem quer simplicidade e liquidez. As DEXs, quem domina carteiras e aceita o risco dos contratos inteligentes.",
                 proposta=True)},
            {"id": "g3", "posicao": "baixo_esquerda", "arquetipo": "area_linha",
             "titulo_grafico": "Fluxo acumulado dos ETFs de Bitcoin nos EUA (US$ bi) e preço do BTC (US$), 2024–2026",
             "dados": {"arquivo_limpo": a3, "origem_final": "llamaai (cache do gráfico)", "veredito": "nao_verificado"},
             "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "days"},
             "series": [{"coluna": "fluxo", "nome": "Fluxo acumulado (US$ bi)", "tipo": "area", "cor": "accent1"},
                        {"coluna": "btc", "nome": "Preço do BTC (US$)", "tipo": "linha", "eixo": "secundario", "cor": "accent2"}],
             "eixo_y": {"formato": "0,,,", "min": 0, "max": 75000000000, "passo": 15000000000},
             "eixo_y2": {"formato": '0," mil"', "min": 0, "max": 150000, "passo": 30000},
             "rotulos": [{"serie": "fluxo", "pontos": ["ultimo"], "formato": "0.0", "fator": 1e-9},
                         {"serie": "btc", "pontos": ["primeiro", "pico"], "posicao": "t", "formato": '0," mil"'},
                         {"serie": "btc", "pontos": ["ultimo"], "posicao": "b", "formato": '0," mil"'}],
             "texto": texto(
                 "Os ETFs _spot_ de Bitcoin deram **acesso regulado a cripto** a fundos e pessoas físicas. Os _inflows_ acumulados subiram com o preço e ficaram estáveis na queda de 2026, sinal de **capital menos especulativo**. Em troca, cobram taxa e não dão a custódia do BTC.",
                 original="Os ETFs spot de Bitcoin deram acesso regulado a cripto a fundos e pessoas físicas e ajudaram a impulsionar o rali de 2024/25. [...]",
                 proposta=True)},
        ],
    }
    salvar("06-formas-de-acesso", spec)


if __name__ == "__main__":
    slide2()
    slide4()
    slide6()
