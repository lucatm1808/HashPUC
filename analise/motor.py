"""Motor de simulação vetorizado (numpy), com as mesmas premissas do simulador web (simulador/app.js).

- Dias úteis brasileiros (linhas com CDI), lacunas preenchidas com o último valor.
- Rebalanceamento mensal: no primeiro dia útil de cada mês, depois de aplicar o retorno do dia.
- Anualização com 252 dias úteis; Sharpe e Sortino usam o CDI do período como taxa livre de risco.
"""
import csv
import os

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS = ["cdi", "ima_b", "ibovespa", "ihfa", "ifix", "commodities", "msci_world", "nci"]
USD = {"msci_world", "nci"}
DU = 252


def carregar(moeda="orig"):
    """Retorna (datas, P) com P em shape (T, 8) na ordem de COLS."""
    ptax = {}
    with open(os.path.join(RAIZ, "dados", "ptax_usdbrl.csv")) as f:
        for r in csv.DictReader(f):
            ptax[r["date"]] = float(r["usdbrl"])
    datas, linhas, ultimo, fx = [], [], {}, None
    with open(os.path.join(RAIZ, "precos.csv")) as f:
        for r in csv.DictReader(f):
            for c in COLS:
                if r[c] != "":
                    ultimo[c] = float(r[c])
            if r["date"] in ptax:
                fx = ptax[r["date"]]
            if r["cdi"] == "" or len(ultimo) < len(COLS) or fx is None:
                continue
            linha = [ultimo[c] * (fx if moeda == "brl" and c in USD else 1.0) for c in COLS]
            datas.append(r["date"])
            linhas.append(linha)
    return datas, np.array(linhas)


def simular(W, P, datas):
    """W: (S, 8) pesos que somam 1. Retorna V: (S, T), valor da carteira começando em 1."""
    S, T = W.shape[0], P.shape[0]
    V = np.empty((S, T))
    V[:, 0] = 1.0
    # pontos de rebalanceamento: dia 0 e primeiro dia útil de cada mês
    reb = [0] + [t for t in range(1, T) if datas[t][:7] != datas[t - 1][:7]] + [T - 1]
    # errstate: o BLAS Accelerate do macOS emite avisos falsos de overflow no matmul com numpy 2.0
    # (resultados conferidos contra um cálculo dia a dia sem numpy).
    with np.errstate(all="ignore"):
        for a, b in zip(reb[:-1], reb[1:]):
            rel = P[a:b + 1] / P[a]                      # (L, 8)
            V[:, a:b + 1] = V[:, [a]] * (W @ rel.T)      # holdings crescem com os preços dentro do mês
    return V


def metricas(V, cdi, datas):
    """V: (S, n+1) caminho; cdi: (n+1,) índice do CDI no mesmo trecho. Retorna dict de arrays (S,)."""
    V = V / V[:, [0]]          # janelas parciais não começam em 1
    cdi = cdi / cdi[0]
    n = V.shape[1] - 1
    r = V[:, 1:] / V[:, :-1] - 1
    rf = cdi[1:] / cdi[:-1] - 1
    cagr = V[:, -1] ** (DU / n) - 1
    cdi_cagr = (cdi[-1] / cdi[0]) ** (DU / n) - 1
    vol = r.std(axis=1) * np.sqrt(DU)
    down = np.sqrt((np.minimum(0, r - rf) ** 2).mean(axis=1) * DU)
    pico = np.maximum.accumulate(V, axis=1)
    dd = V / pico - 1
    mdd = dd.min(axis=1)
    fim_mes = [t for t in range(1, n + 1) if t == n or datas[t][:7] != datas[t + 1][:7]]
    Vm = V[:, [0] + fim_mes]
    mensal = Vm[:, 1:] / Vm[:, :-1] - 1
    out = {
        "ret_total": V[:, -1] - 1,
        "cagr": cagr,
        "vol": vol,
        "sharpe": (cagr - cdi_cagr) / vol,
        "sortino": (cagr - cdi_cagr) / down,
        "mdd": mdd,
        "calmar": cagr / -mdd,
        "pior_mes": mensal.min(axis=1),
        "melhor_mes": mensal.max(axis=1),
        "var95_diario": np.percentile(r, 5, axis=1),
    }
    if n > DU:
        out["pior_12m"] = (V[:, DU:] / V[:, :-DU] - 1).min(axis=1)
    return out
