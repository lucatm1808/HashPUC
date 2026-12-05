"""Coletor da API pública do DefiLlama (sem chave). Usado na camada B da validação e no plano B.

Métricas (série diária em US$, salvo preço):
    stablecoins_total          soma de todas as stablecoins, todas as redes (stablecoins.llama.fi/stablecoincharts/all)
    stablecoin:<id>            uma stablecoin (ids: 1 = USDT, 2 = USDC; lista em stablecoins.llama.fi/stablecoins)
    dex_volume_total           volume diário somado de todas as DEXs (api.llama.fi/overview/dexs)
    perps_volume_total         volume diário de perpétuos on-chain (api.llama.fi/overview/derivatives; PAGO desde 2026-11, HTTP 402)
    dex_spot_mais_perps        soma das duas anteriores
    protocol_revenue:<slug>    receita diária de um protocolo (api.llama.fi/summary/fees/<slug>?dataType=dailyRevenue)
    protocol_fees:<slug>       taxas diárias de um protocolo
    chain_tvl:<chain>          TVL diário de uma rede (api.llama.fi/v2/historicalChainTvl/<chain>)
    price:<coingecko_id>       preço diário em US$ (coins.llama.fi/chart/coingecko:<id>)

Uso (plano B, CSV próprio com proveniência):
    python tools/fetchers/defillama.py stablecoins_total --inicio 2020-01-01 --freq M --agg last \
        --escala 1e-9 --coluna stable_bi --out slides/NN/data/g1_clean.csv
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import daily_series, get_json, resample, write_csv_prov  # noqa: E402

FONTE = "DefiLlama (API pública)"


def url_for(metric: str) -> str:
    kind, _, arg = metric.partition(":")
    return {
        "stablecoins_total": "https://stablecoins.llama.fi/stablecoincharts/all",
        "stablecoin": f"https://stablecoins.llama.fi/stablecoincharts/all?stablecoin={arg}",
        "dex_volume_total": "https://api.llama.fi/overview/dexs?excludeTotalDataChart=false&excludeTotalDataChartBreakdown=true&dataType=dailyVolume",
        "perps_volume_total": "https://api.llama.fi/overview/derivatives?excludeTotalDataChart=false&excludeTotalDataChartBreakdown=true&dataType=dailyVolume",
        "dex_spot_mais_perps": "https://api.llama.fi/overview/dexs + https://api.llama.fi/overview/derivatives",
        "protocol_revenue": f"https://api.llama.fi/summary/fees/{arg}?dataType=dailyRevenue",
        "protocol_fees": f"https://api.llama.fi/summary/fees/{arg}?dataType=dailyFees",
        "chain_tvl": f"https://api.llama.fi/v2/historicalChainTvl/{arg}",
        "price": f"https://coins.llama.fi/chart/coingecko:{arg}",
    }[kind]


def fetch(metric: str, inicio: str = "2015-01-01") -> pd.Series:
    """Série diária (index = date) da métrica."""
    kind, _, arg = metric.partition(":")
    if kind in ("stablecoins_total", "stablecoin"):
        js = get_json(url_for(metric))
        pairs = [(r["date"], sum((r.get("totalCirculatingUSD") or {}).values())) for r in js]
        return daily_series(pairs, metric)
    if kind == "dex_spot_mais_perps":
        a, b = fetch("dex_volume_total"), fetch("perps_volume_total")
        return a.add(b, fill_value=0).rename(metric)
    if kind in ("dex_volume_total", "perps_volume_total", "protocol_revenue", "protocol_fees"):
        js = get_json(url_for(metric))
        return daily_series(js["totalDataChart"], metric)
    if kind == "chain_tvl":
        js = get_json(url_for(metric))
        return daily_series([(r["date"], r["tvl"]) for r in js], metric)
    if kind == "price":
        start = int(dt.datetime.fromisoformat(inicio).replace(tzinfo=dt.timezone.utc).timestamp())
        now = int(time.time())
        pairs = []
        while start < now - 86400:
            js = get_json(f"{url_for(metric)}?start={start}&span=365&period=1d")
            pts = js["coins"].get(f"coingecko:{arg}", {}).get("prices", [])
            if not pts:
                break
            pairs += [(p["timestamp"], p["price"]) for p in pts]
            nxt = int(pts[-1]["timestamp"]) + 86400
            if nxt <= start:
                break  # sem avanço
            start = nxt
        return daily_series(pairs, metric)
    raise ValueError(f"métrica desconhecida: {metric}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("metrica")
    ap.add_argument("--inicio", default="2020-01-01")
    ap.add_argument("--freq", default="D", choices=["D", "W", "M"])
    ap.add_argument("--agg", default="last", choices=["last", "sum", "mean"])
    ap.add_argument("--escala", type=float, default=1.0, help="multiplica os valores (1e-9 = bilhões)")
    ap.add_argument("--coluna", default="valor")
    ap.add_argument("--descartar-hoje", action="store_true", default=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    s = fetch(a.metrica, a.inicio)
    if a.descartar_hoje:
        s = s[s.index < dt.datetime.now(dt.timezone.utc).date()]  # dia corrente é parcial
    df = resample(s, a.inicio, a.freq, a.agg)
    df["valor"] = df["valor"] * a.escala
    df = df.rename(columns={"valor": a.coluna})
    write_csv_prov(df, a.out, {
        "fonte": FONTE, "metrica": a.metrica, "url": url_for(a.metrica),
        "transformacao": f"diária -> {a.freq} ({a.agg}), escala {a.escala:g}, dia corrente descartado",
        "coleta": "propria (plano B)",
    })
    print(f"{a.out}: {len(df)} linhas, {df['data'].iloc[0]} a {df['data'].iloc[-1]}, último {df[a.coluna].iloc[-1]:.4g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
