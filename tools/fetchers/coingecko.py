"""Coletor da API pública (gratuita, sem chave) da CoinGecko. Fonte independente da camada C.

Limites da API gratuita, verificados em 2026-11-16:
  * histórico de moedas só nos últimos 365 dias (`/coins/<id>/market_chart?days=365`);
  * capitalização total do mercado só o valor atual (`/global`); o histórico (`/global/market_cap_chart`) é PRO;
  * volume de exchange em BTC, últimos 365 dias (`/exchanges/<id>/volume_chart`).

Métricas (série diária em US$):
    price:<id>            preço (ex. price:bitcoin)
    mcap:<id>             capitalização de uma moeda (ex. mcap:tether)
    total_mcap            capitalização total, só o dia de hoje
    stablecoins_total     capitalização da categoria stablecoins, só o dia de hoje
    btc_dominance         dominância do BTC (%), só o dia de hoje
    cex_volume:<id>       volume diário de uma exchange em US$ (BTC × preço do BTC), 365 dias

Uso:
    python tools/fetchers/coingecko.py price:bitcoin --out x.csv
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import daily_series, get_json, write_csv_prov  # noqa: E402

BASE = "https://api.coingecko.com/api/v3"
FONTE = "CoinGecko (API pública)"
JANELA_DIAS = 365


def url_for(metric: str) -> str:
    kind, _, arg = metric.partition(":")
    return {
        "price": f"{BASE}/coins/{arg}/market_chart?vs_currency=usd&days={JANELA_DIAS}&interval=daily",
        "mcap": f"{BASE}/coins/{arg}/market_chart?vs_currency=usd&days={JANELA_DIAS}&interval=daily",
        "total_mcap": f"{BASE}/global",
        "btc_dominance": f"{BASE}/global",
        "stablecoins_total": f"{BASE}/coins/categories",
        "cex_volume": f"{BASE}/exchanges/{arg}/volume_chart?days={JANELA_DIAS}",
    }[kind]


_MEMO: dict = {}


def fetch(metric: str, inicio: str | None = None) -> pd.Series:
    """Mesma métrica pedida duas vezes no mesmo processo não volta à API (limite de taxa da versão gratuita)."""
    if metric not in _MEMO:
        _MEMO[metric] = _fetch(metric)
    return _MEMO[metric]


def _fetch(metric: str) -> pd.Series:
    kind, _, arg = metric.partition(":")
    today = dt.datetime.now(dt.timezone.utc).date()
    if kind in ("price", "mcap"):
        js = get_json(url_for(metric))
        key = "prices" if kind == "price" else "market_caps"
        return daily_series(js[key], metric)
    if kind == "total_mcap":
        js = get_json(url_for(metric))
        return daily_series([(today, js["data"]["total_market_cap"]["usd"])], metric)
    if kind == "btc_dominance":
        js = get_json(url_for(metric))
        return daily_series([(today, js["data"]["market_cap_percentage"]["btc"] / 100)], metric)
    if kind == "stablecoins_total":
        js = get_json(url_for(metric))
        cat = next(c for c in js if c.get("id") == "stablecoins")
        return daily_series([(today, cat["market_cap"])], metric)
    if kind == "cex_volume":
        vol = daily_series([(t, float(v)) for t, v in get_json(url_for(metric))], "vol_btc")
        px = fetch("price:bitcoin")
        df = pd.concat([vol, px], axis=1, join="inner")
        return (df.iloc[:, 0] * df.iloc[:, 1]).rename(metric)
    raise ValueError(f"métrica desconhecida: {metric}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("metrica")
    ap.add_argument("--coluna", default="valor")
    ap.add_argument("--escala", type=float, default=1.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    s = fetch(a.metrica) * a.escala
    df = s.rename(a.coluna).reset_index()
    df["data"] = df["data"].astype(str)
    write_csv_prov(df, a.out, {"fonte": FONTE, "metrica": a.metrica, "url": url_for(a.metrica),
                               "transformacao": f"diária, escala {a.escala:g}"})
    print(f"{a.out}: {len(df)} linhas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
