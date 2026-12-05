"""Coletor do FRED (Federal Reserve Bank of St. Louis): juros, ouro, S&P etc. Fonte independente da camada C
para métricas macro.

Situação em 2026-11-16: desta máquina, `fred.stlouisfed.org` recusa a conexão (reset) e a API oficial
(`api.stlouisfed.org`) exige uma chave gratuita. Com a chave na variável de ambiente FRED_API_KEY o coletor usa a API;
sem ela, tenta o CSV público (`fredgraph.csv`). A chave é criada pelo próprio Rodrigo em
https://fred.stlouisfed.org/docs/api/api_key.html (a IA não cria contas).

Métricas: fred:<série>, ex. fred:DGS10 (Treasury 10 anos), fred:SP500, fred:DTWEXBGS (dólar).
(A série de ouro LBMA saiu do FRED; para ouro usar outra fonte e registrar no laudo.)

Uso:
    python tools/fetchers/fred.py fred:DGS10 --out x.csv
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import USER_AGENT, daily_series, get_json, write_csv_prov  # noqa: E402

FONTE = "FRED, Federal Reserve Bank of St. Louis"


def url_for(metric: str) -> str:
    serie = metric.partition(":")[2]
    key = os.environ.get("FRED_API_KEY")
    if key:
        return f"https://api.stlouisfed.org/fred/series/observations?series_id={serie}&api_key={key}&file_type=json"
    return f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={serie}"


def fetch(metric: str, inicio: str | None = None) -> pd.Series:
    url = url_for(metric)
    if "api.stlouisfed.org" in url:
        js = get_json(url)
        pairs = [(pd.Timestamp(o["date"]).date(), None if o["value"] == "." else float(o["value"])) for o in js["observations"]]
        return daily_series(pairs, metric)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        df = pd.read_csv(io.StringIO(r.read().decode("utf-8")))
    col = df.columns[1]
    df[col] = pd.to_numeric(df[col], errors="coerce")
    return daily_series([(pd.Timestamp(d).date(), v) for d, v in zip(df.iloc[:, 0], df[col]) if pd.notna(v)], metric)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("metrica")
    ap.add_argument("--coluna", default="valor")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    s = fetch(a.metrica)
    df = s.rename(a.coluna).reset_index()
    df["data"] = df["data"].astype(str)
    write_csv_prov(df, a.out, {"fonte": FONTE, "metrica": a.metrica, "url": url_for(a.metrica).split("&api_key")[0]})
    print(f"{a.out}: {len(df)} linhas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
