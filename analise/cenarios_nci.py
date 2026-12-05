"""Varre todas as formas de colocar até 5% em NCI na carteira do Majuba, tirando só de ativos de risco.

- NCI de 0,25% a 5%, em passos de 0,25 p.p.
- O NCI sai de qualquer combinação de Ibovespa, Multimercado (IHFA), IFIX, Commodities e MSCI World,
  também em passos de 0,25 p.p., sem zerar abaixo de 0. CDI e IMA-B ficam intactos.
- Métricas no período inteiro com os dados do desafio (NCI/MSCI World em USD, como no CSV), e testes de
  robustez: mesmo cálculo com NCI/MSCI World convertidos para R$ (PTAX), janela 2022–2025 (inclui o
  inverno cripto) e o ano de 2022 isolado.

Uso: python3 analise/cenarios_nci.py   (gera analise/resultados_cenarios.csv)
"""
import csv
import itertools
import os

import numpy as np

import motor as m

AQUI = os.path.dirname(os.path.abspath(__file__))
PASSO = 0.25  # p.p.
MAX_NCI = 5.0
ATUAL = {"cdi": 26, "ima_b": 25, "ibovespa": 18, "ihfa": 10, "ifix": 4, "commodities": 4, "msci_world": 13, "nci": 0}
RISCO = ["ibovespa", "ihfa", "ifix", "commodities", "msci_world"]


def cenarios():
    """Lista de dicts {coluna: % retirado} para cada combinação válida (inclui a carteira atual, tudo 0)."""
    u_max = int(MAX_NCI / PASSO)
    lim = [int(ATUAL[c] / PASSO) for c in RISCO]
    out = [dict.fromkeys(RISCO, 0.0)]
    for k in range(1, u_max + 1):
        # todas as composições de k unidades em 5 partes, respeitando o peso de cada classe
        for cortes in itertools.combinations(range(k + len(RISCO) - 1), len(RISCO) - 1):
            partes, ant = [], -1
            for c in cortes + (k + len(RISCO) - 1,):
                partes.append(c - ant - 1)
                ant = c
            if all(p <= L for p, L in zip(partes, lim)):
                out.append({c: p * PASSO for c, p in zip(RISCO, partes)})
    return out


def pesos(tirado):
    w = dict(ATUAL)
    for c, x in tirado.items():
        w[c] -= x
    w["nci"] = sum(tirado.values())
    return np.array([w[c] for c in m.COLS]) / 100


def rodar(W, moeda, chunk=4000):
    datas, P = m.carregar(moeda)
    i22 = next(i for i, d in enumerate(datas) if d >= "2022-01-01") - 1   # último dia útil de 2021
    f22 = max(i for i, d in enumerate(datas) if d <= "2022-12-31")
    cdi = P[:, 0] / P[0, 0]
    res = {}
    for a in range(0, len(W), chunk):
        V = m.simular(W[a:a + chunk], P, datas)
        blocos = {
            "": m.metricas(V, cdi, datas),
            "j22_": m.metricas(V[:, i22:], cdi[i22:], datas[i22:]),
            "a22_": m.metricas(V[:, i22:f22 + 1], cdi[i22:f22 + 1], datas[i22:f22 + 1]),
        }
        for pref, met in blocos.items():
            for k, v in met.items():
                res.setdefault(pref + k, []).append(v)
    return {k: np.concatenate(v) for k, v in res.items()}


def main():
    lista = cenarios()
    W = np.vstack([pesos(t) for t in lista])
    print(f"{len(lista)} cenários (incluindo a carteira atual)")
    usd = rodar(W, "orig")
    brl = rodar(W, "brl")
    campos_usd = ["ret_total", "cagr", "vol", "sharpe", "sortino", "mdd", "calmar", "pior_mes", "melhor_mes",
                  "pior_12m", "var95_diario", "j22_cagr", "j22_vol", "j22_sharpe", "j22_mdd", "a22_ret_total", "a22_mdd"]
    campos_brl = ["cagr", "vol", "sharpe", "mdd", "pior_12m"]
    cab = ["id", "nci"] + [f"tira_{c}" for c in RISCO] + [f"w_{c}" for c in m.COLS] + campos_usd + [f"brl_{c}" for c in campos_brl]
    with open(os.path.join(AQUI, "resultados_cenarios.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(cab)
        for i, t in enumerate(lista):
            wr.writerow([i, sum(t.values())] + [t[c] for c in RISCO] + [round(x * 100, 4) for x in W[i]]
                        + [f"{usd[c][i]:.6g}" for c in campos_usd] + [f"{brl[c][i]:.6g}" for c in campos_brl])
    print("ok: analise/resultados_cenarios.csv")


if __name__ == "__main__":
    main()
