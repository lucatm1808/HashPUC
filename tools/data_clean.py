"""data_clean.py: normaliza um CSV bruto (LlamaAI ou coleta própria) para o formato do chart_engine.

Regras: datas ISO (aaaa-mm-dd) na primeira coluna, chamada `data` (ou `categoria` quando não é data); números com
ponto decimal; nomes de colunas em snake_case sem acento; linhas ordenadas; sem duplicatas; vazios ficam vazios
(nunca interpola). Colunas de apoio (n_tokens etc.) podem ser descartadas com --drop.

Uso:
    python tools/data_clean.py entrada.csv saida.csv [--drop n_tokens] [--rename "Total mcap (USD bn)=stable_bi"]
           [--escala coluna=1e-9]   # ex.: dólares -> bilhões
           [--ate 2026-11-15]       # descarta datas posteriores (ex.: o dia corrente, parcial)
           [--derivada "usdc_pct = usdc / (usdt + usdc)"]   # coluna calculada (pandas eval)
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd


def snake(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()
    return s or "col"


def parse_number(x):
    if pd.isna(x):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("US$", "").replace("$", "").replace("%", "").strip()
    if s in ("", "-", "—", "n/a", "N/A", "null", "None"):
        return None
    # "1.234,56" (pt-BR) ou "1,234.56" (en)
    if re.match(r"^-?\d{1,3}(\.\d{3})+(,\d+)?$", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.match(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$", s):
        s = s.replace(",", "")
    elif re.match(r"^-?\d+,\d+$", s):
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def clean(df: pd.DataFrame, drop: list[str] | None = None, rename: dict | None = None,
          escala: dict | None = None, ate: str | None = None, derivadas: list[str] | None = None) -> tuple[pd.DataFrame, dict]:
    log = {"colunas_originais": list(df.columns), "avisos": []}
    df = df.copy()
    df.columns = [snake(c) for c in df.columns]
    for c in drop or []:
        if snake(c) in df.columns:
            df = df.drop(columns=[snake(c)])
    first = df.columns[0]
    # primeira coluna: data ou categoria
    parsed = pd.to_datetime(df[first].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0], errors="coerce")
    if parsed.notna().mean() > 0.9:
        n_bad = int(parsed.isna().sum())
        if n_bad:
            log["avisos"].append(f"{n_bad} linha(s) sem data válida removida(s): {df.loc[parsed.isna(), first].tolist()[:5]}")
        df = df.loc[parsed.notna()].copy()
        df[first] = parsed[parsed.notna()].dt.strftime("%Y-%m-%d")
        df = df.rename(columns={first: "data"})
        first = "data"
    else:
        df = df.rename(columns={first: "categoria"})
        first = "categoria"
    for c in df.columns[1:]:
        df[c] = df[c].map(parse_number)
    for c, f in (escala or {}).items():
        c = snake(c)
        if c in df.columns:
            df[c] = df[c] * float(f)
    if rename:
        df = df.rename(columns={snake(k): snake(v) for k, v in rename.items()})
    if ate and first == "data":
        n0 = len(df)
        df = df[df["data"] <= ate]
        if len(df) < n0:
            log["avisos"].append(f"{n0 - len(df)} linha(s) depois de {ate} descartada(s)")
    for expr in derivadas or []:
        df = df.eval(expr.strip())
    dup = int(df.duplicated(subset=[first]).sum())
    if dup:
        log["avisos"].append(f"{dup} data(s) duplicada(s) removida(s)")
        df = df.drop_duplicates(subset=[first], keep="last")
    if first == "data":
        df = df.sort_values(first)
    df = df.reset_index(drop=True)
    log["colunas_finais"] = list(df.columns)
    log["linhas"] = len(df)
    log["vazios"] = {c: int(df[c].isna().sum()) for c in df.columns[1:]}
    return df, log


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--drop", nargs="*", default=[])
    ap.add_argument("--rename", nargs="*", default=[], help="antigo=novo")
    ap.add_argument("--escala", nargs="*", default=[], help="coluna=fator")
    ap.add_argument("--ate", default=None, help="última data mantida (AAAA-MM-DD)")
    ap.add_argument("--derivada", nargs="*", default=[], help='coluna calculada, ex. "c = a / (a + b)"')
    a = ap.parse_args(argv)
    df = pd.read_csv(a.entrada, dtype=str, comment="#")
    rename = dict(x.split("=", 1) for x in a.rename)
    escala = dict(x.split("=", 1) for x in a.escala)
    out, log = clean(df, a.drop, rename, escala, a.ate, a.derivada)
    Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.saida, index=False, encoding="utf-8")
    print(f"{a.entrada} -> {a.saida}: {log['linhas']} linhas, colunas {log['colunas_finais']}, vazios {log['vazios']}")
    for w in log["avisos"]:
        print("AVISO:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
