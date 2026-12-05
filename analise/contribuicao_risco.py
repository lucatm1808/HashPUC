"""Covariância e contribuição de risco da carteira do Majuba, antes e depois de 5% de NCI tirado do Ibovespa.

Usa a matriz de covariância dos retornos diários (dias úteis, mesmas premissas do motor), anualizada por 252,
em %² ao ano (retornos em %). Pesos fixos, sem rebalanceamento.

    cov(i, carteira) = (Σ w)_i
    variância da carteira = w' Σ w   (volatilidade = raiz da variância)
    contribuição de risco da classe i = w_i × cov(i, carteira) ÷ variância da carteira   (soma 100%)

Rodar: python3 analise/contribuicao_risco.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor  # noqa: E402

NOMES = ["CDI", "IMA-B", "Ibovespa", "IHFA", "IFIX", "Commodities", "MSCI World", "NCI"]
CARTEIRAS = {
    "Hoje": [26, 25, 18, 10, 4, 4, 13, 0],
    "Com 5% de NCI (do Ibovespa)": [26, 25, 13, 10, 4, 4, 13, 5],
}


def br(x, casas=1):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main():
    _, P = motor.carregar("orig")
    r = P[1:] / P[:-1] - 1
    S = np.cov(r.T) * 252 * 1e4  # %² ao ano

    print("Matriz de covariância das classes (%² ao ano)")
    print(" " * 12 + "".join(f"{n:>12}" for n in NOMES))
    for i, n in enumerate(NOMES):
        print(f"{n:<12}" + "".join(f"{br(S[i, j]):>12}" for j in range(len(NOMES))))

    for nome, w in CARTEIRAS.items():
        w = np.array(w) / 100
        cov = S @ w
        var = w @ cov
        rc = w * cov / var
        print(f"\n{nome}: variância {br(var)} %², volatilidade {br(np.sqrt(var), 2)}% a.a.")
        print(f"{'Classe':<12}{'Peso':>8}{'Cov. c/ carteira':>18}{'Contribuição':>14}")
        for i, n in enumerate(NOMES):
            print(f"{n:<12}{br(w[i] * 100, 0) + '%':>8}{br(cov[i]):>18}{br(rc[i] * 100) + '%':>14}")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
