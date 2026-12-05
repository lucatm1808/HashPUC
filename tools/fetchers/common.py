"""Funções comuns aos coletores: HTTP com novas tentativas, CSV com cabeçalho de proveniência, agregação.

Cabeçalho de proveniência: linhas iniciadas por "# " antes do cabeçalho do CSV, no formato "# chave: valor".
Ler sempre com `read_csv_prov()` (ou `pd.read_csv(..., comment="#")`).
"""
from __future__ import annotations

import datetime as dt
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

USER_AGENT = "hashathon-data-check/1.0"


def get_json(url: str, tries: int = 4, timeout: int = 60, pause: float = 2.0):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 402, 403, 404):
                break  # não adianta repetir
            # 429 = limite de taxa (CoinGecko gratuita: poucas chamadas por minuto): espera mais
            time.sleep(30 * (k + 1) if e.code == 429 else pause * (k + 1))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(pause * (k + 1))
    raise RuntimeError(f"falha ao buscar {url}: {last}")


def ts_to_date(ts) -> dt.date:
    """Timestamp -> dia UTC mais próximo (as APIs gravam pontos diários alguns minutos antes ou depois da meia-noite)."""
    ts = float(ts)
    if ts > 1e11:  # milissegundos
        ts /= 1000
    return dt.datetime.fromtimestamp(ts + 43200, dt.timezone.utc).date()


def daily_series(pairs, name: str) -> pd.Series:
    """[(timestamp ou data, valor)] -> Series diária indexada por date, último valor do dia."""
    rows = {}
    for t, v in pairs:
        d = t if isinstance(t, dt.date) else ts_to_date(t)
        if v is None:
            continue
        rows[d] = float(v)
    s = pd.Series(rows, name=name).sort_index()
    s.index = pd.Index(s.index, name="data")
    return s


def aggregate_at(ref: pd.Series, d: dt.date, freq: str, agg: str) -> float | None:
    """Valor de referência comparável a uma linha do CSV datada `d`.

    agg=last: valor do próprio dia (ou do dia anterior mais próximo, até 3 dias).
    agg=sum/mean com freq=W: soma/média dos 7 dias a partir de d (exige os 7); freq=M: do mês de d (exige o mês todo).
    """
    if agg == "last":
        for k in range(0, 4):
            dd = d - dt.timedelta(days=k)
            if dd in ref.index:
                return float(ref.loc[dd])
        return None
    if freq == "W":
        days = [d + dt.timedelta(days=k) for k in range(7)]
    elif freq == "M":
        start = d.replace(day=1)
        end = (start + pd.offsets.MonthEnd(1)).date()
        days = [start + dt.timedelta(days=k) for k in range((end - start).days + 1)]
    else:
        days = [d]
    vals = [ref.get(x) for x in days]
    if any(v is None or pd.isna(v) for v in vals):
        return None
    return float(sum(vals)) if agg == "sum" else float(sum(vals) / len(vals))


def resample(ref: pd.Series, inicio: str | None, freq: str, agg: str) -> pd.DataFrame:
    """Série diária -> tabela na frequência pedida. W: semanas que começam na segunda (rótulo = segunda),
    só semanas completas. M: rótulo = último dia do mês; agg=last usa o último dia disponível do mês."""
    s = ref.copy()
    s.index = pd.to_datetime(s.index)
    if inicio:
        s = s[s.index >= pd.Timestamp(inicio)]
    if freq == "D":
        out = s
    elif freq == "W":
        start = s.index - pd.to_timedelta(s.index.weekday, unit="D")
        g = s.groupby(start)
        cnt = g.count()
        out = (g.sum() if agg == "sum" else g.mean() if agg == "mean" else g.last())[cnt == 7]
    elif freq == "M":
        g = s.groupby(s.index.to_period("M"))
        if agg == "last":
            out = g.last()
            last_day = g.apply(lambda x: x.index.max())
            out.index = last_day.values
        else:
            cnt = g.count()
            full = cnt == g.apply(lambda x: x.index[0].days_in_month)
            out = (g.sum() if agg == "sum" else g.mean())[full]
            out.index = out.index.to_timestamp(how="end").normalize()
    else:
        raise ValueError(freq)
    df = out.rename("valor").to_frame()
    df.index = pd.Index([pd.Timestamp(i).date().isoformat() for i in df.index], name="data")
    return df.reset_index()


def write_csv_prov(df: pd.DataFrame, path: str | Path, prov: dict) -> Path:
    """Grava o CSV com cabeçalho de proveniência (fonte, url, consulta, transformação)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    prov = dict(prov)
    prov.setdefault("consulta", dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    lines = [f"# {k}: {v}" for k, v in prov.items()]
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")
        df.to_csv(f, index=False, lineterminator="\n")
    return path


def read_csv_prov(path: str | Path) -> tuple[pd.DataFrame, dict]:
    prov = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                break
            k, _, v = line[1:].strip().partition(":")
            prov[k.strip()] = v.strip()
    return pd.read_csv(path, comment="#"), prov
