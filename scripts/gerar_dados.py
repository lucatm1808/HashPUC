"""Gera simulador/dados.js a partir de precos.csv (dados do desafio) e dados/ptax_usdbrl.csv (BCB, série SGS 1).

Uso: python3 scripts/gerar_dados.py
- Mantém só dias úteis brasileiros (linhas com CDI preenchido).
- Preenche lacunas das demais séries com o último valor conhecido (forward fill).
- PTAX também é forward-filled; é usada só se o usuário escolher converter NCI/MSCI World para R$.
"""
import csv, json, os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS = ["cdi", "ima_b", "ibovespa", "ihfa", "ifix", "commodities", "msci_world", "nci"]

ptax = {}
with open(os.path.join(RAIZ, "dados", "ptax_usdbrl.csv")) as f:
    for r in csv.DictReader(f):
        ptax[r["date"]] = float(r["usdbrl"])

datas, series, fx = [], {c: [] for c in COLS}, []
ultimo = {c: None for c in COLS}
ultimo_fx = None
with open(os.path.join(RAIZ, "precos.csv")) as f:
    for r in csv.DictReader(f):
        for c in COLS:
            if r[c] != "":
                ultimo[c] = float(r[c])
        if r["date"] in ptax:
            ultimo_fx = ptax[r["date"]]
        if r["cdi"] == "" or any(ultimo[c] is None for c in COLS) or ultimo_fx is None:
            continue  # fim de semana/feriado, ou série ainda sem valor
        datas.append(r["date"])
        for c in COLS:
            series[c].append(float("%.7g" % ultimo[c]))
        fx.append(ultimo_fx)

saida = {"datas": datas, "series": series, "ptax": fx}
with open(os.path.join(RAIZ, "simulador", "dados.js"), "w") as f:
    f.write("// Gerado por scripts/gerar_dados.py. Não edite à mão.\n")
    f.write("const DADOS = " + json.dumps(saida, separators=(",", ":")) + ";\n")
print(f"{len(datas)} dias úteis, de {datas[0]} a {datas[-1]}")
