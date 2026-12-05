"""Coletor de funding rate de perpétuos de BTC (APIs públicas, sem chave): Binance e Bybit (BTCUSDT).

Grava o histórico bruto (uma linha por cobrança, a cada 8 h) e a série diária somada.
Uso:
    python tools/fetchers/funding.py <pasta de saída> [--inicio 2020-11-01]
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import get_json  # noqa: E402


def _ms(d: str) -> int:
    return int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def binance(inicio: str) -> pd.DataFrame:
    out, start = [], _ms(inicio)
    while True:
        js = get_json(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT&limit=1000&startTime={start}")
        if not js:
            break
        out += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in js]
        if len(js) < 1000:
            break
        start = int(js[-1]["fundingTime"]) + 1
    return pd.DataFrame(out, columns=["ts", "taxa"]).drop_duplicates("ts")


def bybit(inicio: str) -> pd.DataFrame:
    out, end, ini = [], None, _ms(inicio)
    while True:
        url = "https://api.bybit.com/v5/market/funding/history?category=linear&symbol=BTCUSDT&limit=200"
        if end:
            url += f"&endTime={end}"
        lst = get_json(url)["result"]["list"]
        if not lst:
            break
        out += [(int(x["fundingRateTimestamp"]), float(x["fundingRate"])) for x in lst]
        menor = min(int(x["fundingRateTimestamp"]) for x in lst)
        if menor <= ini or len(lst) < 200:
            break
        end = menor - 1
    df = pd.DataFrame(out, columns=["ts", "taxa"]).drop_duplicates("ts")
    return df[df.ts >= ini]


def diario(df: pd.DataFrame) -> pd.Series:
    d = pd.to_datetime(df.ts, unit="ms", utc=True).dt.floor("D").dt.tz_localize(None)
    return df.groupby(d)["taxa"].sum().rename_axis("date")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("saida")
    ap.add_argument("--inicio", default="2020-11-01")
    a = ap.parse_args(argv)
    pasta = Path(a.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, fn in (("binance", binance), ("bybit", bybit)):
        df = fn(a.inicio)
        df.to_csv(pasta / f"funding_raw_{nome}.csv", index=False)
        s = diario(df)
        print(f"{nome}: {len(df)} cobranças, {s.index.min().date()} a {s.index.max().date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
