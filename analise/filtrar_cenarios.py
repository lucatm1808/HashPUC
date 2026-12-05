"""Filtra os 53.018 cenários de analise/resultados_cenarios.csv e grava analise/filtros_cenarios_nci.xlsx.

Filtros (25 melhores em cada): maior aumento de Sharpe, maior aumento de retorno, maior queda de volatilidade,
maior melhora do máximo drawdown e melhor equilíbrio entre retorno, volatilidade e drawdown (fronteira de Pareto),
levando em conta a correlação (razão de diversificação, correlação com a carteira original e com o Ibovespa,
parcela do risco que vem do NCI).

Uso: python3 analise/cenarios_nci.py && python3 analise/filtrar_cenarios.py
Depois abra o .xlsx no Excel e salve (as colunas Δ são fórmulas).
"""
import os

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import motor as m
from gerar_planilha import CURTO, NOME, RISCO, descr, ler

AQUI = os.path.dirname(os.path.abspath(__file__))
TOP = 25

F = Font(name="Arial", size=10)
FB = Font(name="Arial", size=10, bold=True)
FH = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FT = Font(name="Arial", size=14, bold=True)
FS = Font(name="Arial", size=10, italic=True, color="595959")
HDR = PatternFill("solid", fgColor="1F3328")
ORIG = PatternFill("solid", fgColor="F3E9D2")
DEST = PatternFill("solid", fgColor="DCEBFB")
PCT, NUM, NUM3 = "0.00%", "0.00", "0.000"
DPP = '+0.00" p.p.";-0.00" p.p.";0.00" p.p."'
DPP3 = '+0.000" p.p.";-0.000" p.p.";0.000" p.p."'
DNUM = "+0.000;-0.000;0.000"
WRAP = Alignment(wrap_text=True, vertical="top")


# ---------------------------------------------------------------- cálculos
def correlacoes(R):
    """Acrescenta a cada cenário: correlação diária com a carteira original e com o Ibovespa, razão de
    diversificação (soma de peso × vol de cada classe ÷ vol da carteira) e parcela do risco que vem do NCI."""
    datas, P = m.carregar()
    ra = P[1:] / P[:-1] - 1                                  # retornos diários das classes (T-1, 8)
    sd_a = ra.std(axis=0)
    ib, nc = m.COLS.index("ibovespa"), m.COLS.index("nci")
    W = np.array([[r["w_" + k] / 100 for k in m.COLS] for r in R])
    i0 = next(i for i, r in enumerate(R) if r["id"] == 0)
    V0 = m.simular(W[[i0]], P, datas)
    r0 = (V0[0, 1:] / V0[0, :-1] - 1)
    out = {k: [] for k in ("corr_orig", "corr_ibov", "div_ratio", "risco_nci")}
    np.seterr(all="ignore")   # avisos falsos do BLAS Accelerate no matmul (resultados conferidos com np.corrcoef)
    for a in range(0, len(W), 4000):
        V = m.simular(W[a:a + 4000], P, datas)
        rp = V[:, 1:] / V[:, :-1] - 1
        rc = rp - rp.mean(axis=1, keepdims=True)
        sd = rp.std(axis=1)

        def corr(x):
            xc = x - x.mean()
            return (rc @ xc) / len(xc) / (sd * x.std())
        out["corr_orig"].append(corr(r0))
        out["corr_ibov"].append(corr(ra[:, ib]))
        out["div_ratio"].append((W[a:a + 4000] * sd_a).sum(axis=1) / sd)
        cov_nci = (rc @ (ra[:, nc] - ra[:, nc].mean())) / ra.shape[0]
        out["risco_nci"].append(W[a:a + 4000, nc] * cov_nci / sd ** 2)
    for k, v in out.items():
        for r, x in zip(R, np.concatenate(v)):
            r[k] = float(x)
    return datas, P


def pareto(R):
    """Marca os cenários que nenhum outro supera ao mesmo tempo em retorno, volatilidade e drawdown."""
    X = np.array([[r["cagr"], -r["vol"], r["mdd"]] for r in R])
    for a in range(0, len(X), 400):
        B = X[a:a + 400, None, :]
        dom = ((X[None] >= B).all(axis=2) & (X[None] > B).any(axis=2)).any(axis=1)
        for r, d in zip(R[a:a + 400], dom):
            r["pareto"] = not d


def percentil(R, k, menor_melhor=False):
    v = np.array([r[k] for r in R])
    ordem = (-v if menor_melhor else v).argsort().argsort()
    return ordem / (len(v) - 1)


def equilibrio(R):
    """Índice 0–1: média dos percentis de retorno, volatilidade (menor), drawdown e razão de diversificação."""
    p = [percentil(R, "cagr"), percentil(R, "vol", True), percentil(R, "mdd"), percentil(R, "div_ratio")]
    for i, r in enumerate(R):
        r["eq_sem_corr"] = float((p[0][i] + p[1][i] + p[2][i]) / 3)
        r["eq"] = float((p[0][i] + p[1][i] + p[2][i] + p[3][i]) / 4)


# ---------------------------------------------------------------- planilha
COLS = [  # (cabeçalho, chave, formato, largura, delta?)
    ("Cenário", "descr", None, 46, None),
    ("% NCI", "nci", PCT, 8, None),
] + [(f"Tira {CURTO[k]}", "tira_" + k, PCT, 9, None) for k in RISCO] + [
    ("Retorno a.a.", "cagr", PCT, 11, None),
    ("Volatilidade", "vol", PCT, 11, None),
    ("Sharpe", "sharpe", NUM3, 9, None),
    ("Máx. drawdown", "mdd", PCT, 11, None),
    ("Δ Retorno a.a.", "cagr", DPP, 12, "d"),
    ("Δ Volatilidade", "vol", DPP3, 12, "d"),
    ("Δ Sharpe", "sharpe", DNUM, 10, "d"),
    ("Δ Máx. drawdown", "mdd", DPP3, 12, "d"),
    ("Calmar", "calmar", NUM3, 9, None),
    ("Sharpe 2022–25", "j22_sharpe", NUM3, 10, None),
    ("Correl. com a original", "corr_orig", NUM3, 11, None),
    ("Correl. com o Ibovespa", "corr_ibov", NUM3, 11, None),
    ("Razão de diversificação", "div_ratio", NUM3, 12, None),
    ("% do risco vindo do NCI", "risco_nci", "0.0%", 11, None),
    ("Fronteira eficiente", "pareto", None, 10, None),
    ("Índice de equilíbrio", "eq", NUM3, 11, None),
]
PCT_KEYS = {"nci"} | {"tira_" + k for k in RISCO}   # guardados em p.p. no CSV


def br(x, casas=2):
    return f"{x:.{casas}f}".replace(".", ",")


def valor(r, k):
    if k == "descr":
        return descr(r)
    if k == "pareto":
        return "Sim" if r["pareto"] else "Não"
    return r[k] / 100 if k in PCT_KEYS else r[k]


def aba_lista(wb, nome, titulo, nota, base, lista):
    ws = wb.create_sheet(nome)
    ws["A1"] = titulo
    ws["A1"].font = FT
    ws["A2"] = nota
    ws["A2"].font = FS
    ws.append([])
    cab = ["Posição"] + [h for h, *_ in COLS]
    ws.append(cab)                                            # linha 4
    for j, h in enumerate(cab, 1):
        cl = ws.cell(4, j)
        cl.font, cl.fill, cl.alignment = FH, HDR, Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[4].height = 42
    ws.column_dimensions["A"].width = 8
    for j, (_, _, _, w, _) in enumerate(COLS, 2):
        ws.column_dimensions[get_column_letter(j)].width = w
    col_de = {k: get_column_letter(j) for j, (_, k, _, _, d) in enumerate(COLS, 2) if d is None}

    def escreve(lin, pos, r, fill=None, bold=False):
        ws.cell(lin, 1, pos).font = FB if bold else F
        for j, (_, k, fmt, _, d) in enumerate(COLS, 2):
            if d:
                v = f"={col_de[k]}{lin}-{col_de[k]}$5"
            else:
                v = valor(r, k)
            cl = ws.cell(lin, j, v)
            cl.font = FB if bold else F
            if fmt:
                cl.number_format = fmt
        if fill:
            for j in range(1, len(COLS) + 2):
                ws.cell(lin, j).fill = fill

    escreve(5, "—", base, ORIG, bold=True)                   # carteira original como referência
    for i, r in enumerate(lista, 1):
        escreve(5 + i, i, r, DEST if i == 1 else None)
    ws.freeze_panes = "C6"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(COLS) + 1)}{5 + len(lista)}"
    return ws


def main():
    R = ler()
    print(f"{len(R)} cenários")
    datas, P = correlacoes(R)
    pareto(R)
    equilibrio(R)
    base = next(r for r in R if r["id"] == 0)
    X = [r for r in R if r["id"] != 0]
    fronteira = [r for r in X if r["pareto"]]

    filtros = [
        ("Maior Sharpe", "Maior aumento do Sharpe", "sharpe", True,
         "Os 25 cenários que mais aumentam o Sharpe (retorno acima do CDI por unidade de volatilidade)."),
        ("Maior retorno", "Maior aumento do retorno anualizado", "cagr", True,
         "Os 25 cenários que mais aumentam o retorno anualizado."),
        ("Menor volatilidade", "Maior redução da volatilidade", "vol", False,
         "Os 25 cenários com menor volatilidade. Só 4 dos 53.017 reduzem a volatilidade (até 1% de NCI tirado do Ibovespa); "
         "os demais aumentam, e aqui estão os que menos aumentam."),
        ("Menor drawdown", "Maior melhora do máximo drawdown", "mdd", True,
         "Os 25 cenários com o máximo drawdown menos negativo. Só 64 dos 53.017 melhoram o drawdown da carteira original."),
    ]
    listas = {}
    wb = Workbook()
    resumo = wb.active
    resumo.title = "Resumo"
    for nome, titulo, k, maior, nota in filtros:
        lista = sorted(X, key=lambda r: -r[k] if maior else r[k])[:TOP]
        listas[nome] = lista
        aba_lista(wb, nome, titulo, nota, base, lista)
    eq = sorted(fronteira, key=lambda r: -r["eq"])
    listas["Equilíbrio"] = eq
    aba_lista(wb, "Equilíbrio", "Melhor equilíbrio entre retorno, volatilidade e drawdown, com correlação",
              f"Só entram os {len(fronteira)} cenários da fronteira eficiente (nenhum outro tem, ao mesmo tempo, retorno maior, "
              "volatilidade menor e drawdown melhor). Ordem pelo índice de equilíbrio: média dos percentis de retorno, volatilidade, "
              "drawdown e razão de diversificação.", base, eq)

    # ---------- Resumo ----------
    ws = resumo
    ws["A1"] = "Filtros dos 53.017 cenários com até 5% de NCI"
    ws["A1"].font = FT
    ws["A2"] = ("O primeiro colocado de cada filtro contra a carteira original. Cada aba traz os 25 melhores do filtro "
                "(a de Equilíbrio traz os 40 da fronteira eficiente), com a original na primeira linha. Dados do desafio (NCI e MSCI World em US$), 06/01/2020 a 31/07/2025.")
    ws["A2"].font = FS
    picks = [("Carteira original", base)] + [(n, listas[n][0]) for n in ["Maior Sharpe", "Maior retorno", "Menor volatilidade",
                                                                          "Menor drawdown", "Equilíbrio"]]
    ws.append([])
    ws.append(["", "Melhor se"] + [n for n, _ in picks])     # linha 4
    for j in range(1, len(picks) + 3):
        cl = ws.cell(4, j)
        cl.font, cl.fill, cl.alignment = FH, HDR, Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.append(["Cenário", ""] + [descr(r) for _, r in picks])
    for j in range(1, len(picks) + 3):
        ws.cell(5, j).font = FB
        ws.cell(5, j).alignment = WRAP
    ws.row_dimensions[5].height = 40
    linhas = [("Retorno a.a.", "maior", "cagr", PCT, DPP), ("Volatilidade", "menor", "vol", PCT, DPP3),
              ("Sharpe", "maior", "sharpe", NUM3, DNUM), ("Máx. drawdown", "maior", "mdd", PCT, DPP3),
              ("Calmar", "maior", "calmar", NUM3, DNUM), ("Sharpe 2022–25", "maior", "j22_sharpe", NUM3, DNUM),
              ("Correlação com a original", "—", "corr_orig", NUM3, DNUM),
              ("Correlação com o Ibovespa", "menor", "corr_ibov", NUM3, DNUM),
              ("Razão de diversificação", "maior", "div_ratio", NUM3, DNUM),
              ("% do risco vindo do NCI", "—", "risco_nci", "0.0%", DPP),
              ("Índice de equilíbrio", "maior", "eq", NUM3, DNUM)]
    lin = 6
    for rot, ms, k, fmt, dfmt in linhas:
        ws.cell(lin, 1, rot).font = F
        ws.cell(lin, 2, ms).font = FS
        for j, (_, r) in enumerate(picks, 3):
            cl = ws.cell(lin, j, r[k])
            cl.number_format, cl.font = fmt, F
        lin += 1
    ws.cell(lin, 1, "Diferença vs original").font = FB
    lin += 1
    for i, (rot, _, k, _, dfmt) in enumerate(linhas):
        src = 6 + i
        ws.cell(lin, 1, "Δ " + rot).font = F
        for j in range(4, len(picks) + 3):
            col = get_column_letter(j)
            cl = ws.cell(lin, j, f"={col}{src}-$C{src}")
            cl.number_format, cl.font = dfmt, F
        lin += 1
    for i in range(len(linhas)):
        ws.cell(6 + i, 3).fill = ORIG
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 10
    for j in range(3, len(picks) + 3):
        ws.column_dimensions[get_column_letter(j)].width = 20

    # correlação entre as carteiras escolhidas
    lin += 1
    ws.cell(lin, 1, "Correlação diária entre as carteiras acima").font = FB
    lin += 1
    W = np.array([[r["w_" + k] / 100 for k in m.COLS] for _, r in picks])
    V = m.simular(W, P, datas)
    C = np.corrcoef(V[:, 1:] / V[:, :-1] - 1)
    ws.cell(lin, 1, "").fill = HDR
    for j, (n, _) in enumerate(picks, 3):
        cl = ws.cell(lin, j, n)
        cl.font, cl.fill, cl.alignment = FH, HDR, Alignment(wrap_text=True)
    lin += 1
    for i, (n, _) in enumerate(picks):
        ws.cell(lin, 1, n).font = FB
        for j in range(len(picks)):
            cl = ws.cell(lin, 3 + j, float(C[i, j]))
            cl.number_format, cl.font = "0.0000", F
        lin += 1

    # leitura
    lin += 1
    n_baixa_vol = sum(r["vol"] < base["vol"] for r in X)
    n_dd = sum(r["mdd"] > base["mdd"] for r in X)
    textos = [
        "Leitura",
        f"1. O mesmo cenário lidera Sharpe e drawdown: {descr(listas['Maior Sharpe'][0])}. Trocar Ibovespa por NCI é o que mais "
        "melhora o retorno ajustado ao risco e o único caminho que também melhora o drawdown.",
        f"2. Maior retorno ({descr(listas['Maior retorno'][0])}) vem de esvaziar o IFIX, mas com mais volatilidade e drawdown pior "
        "que a original.",
        f"3. Só {n_baixa_vol} cenários reduzem a volatilidade e só {n_dd} melhoram o drawdown: colocar NCI quase sempre sobe um pouco "
        "o risco, e a recompensa vem no retorno.",
        f"4. Correlação: o NCI tem correlação diária de só {f'{np.corrcoef(P[1:, 2] / P[:-1, 2] - 1, P[1:, 7] / P[:-1, 7] - 1)[0, 1]:.2f}'.replace('.', ',')} "
        f"com o Ibovespa. Na recomendada, a correlação da carteira com o Ibovespa cai de {br(base['corr_ibov'])} para "
        f"{br(listas['Equilíbrio'][0]['corr_ibov'])} e a razão de diversificação sobe de {br(base['div_ratio'])} para "
        f"{br(listas['Equilíbrio'][0]['div_ratio'])}.",
        f"5. Mas o NCI pesa no risco: com 5% do patrimônio, ele responde por {br(100 * listas['Equilíbrio'][0]['risco_nci'], 0)}% da "
        "variância da carteira, porque oscila muito (cerca de 63% a.a.). A correlação baixa é o que impede esse risco de virar "
        "drawdown maior.",
        "6. As carteiras filtradas são muito parecidas entre si (correlação diária de 0,93 a 1,00 com a original): a mudança é de "
        "ajuste fino, não de perfil. O Majuba continua sendo o mesmo fundo, só com uma fatia de cripto.",
        "Atenção: período 2020–2025, com forte alta de cripto e Ibovespa fraco. Rentabilidade passada não garante rentabilidade futura.",
    ]
    for t in textos:
        cl = ws.cell(lin, 1, t)
        cl.font = FB if t == "Leitura" else F
        lin += 1

    # ---------- Correlações entre as classes ----------
    wc = wb.create_sheet("Correlação das classes")
    wc["A1"] = "Correlação entre as classes da carteira"
    wc["A1"].font = FT
    wc["A2"] = ("Diária: dias úteis brasileiros (NCI e MSCI World fecham em outro horário, o que reduz a correlação diária). "
                "Mensal: último dia útil de cada mês, menos afetada pela diferença de horário.")
    wc["A2"].font = FS
    ra = P[1:] / P[:-1] - 1
    fm = [t for t in range(len(datas)) if t == len(datas) - 1 or datas[t][:7] != datas[t + 1][:7]]
    rm = P[fm][1:] / P[fm][:-1] - 1
    i22 = [t for t in range(1, len(datas)) if datas[t][:4] == "2022"]
    r22 = P[i22] / P[[t - 1 for t in i22]] - 1
    lin = 4
    for titulo, M in [("Retornos diários, 2020–2025", np.corrcoef(ra.T)), ("Retornos mensais, 2020–2025", np.corrcoef(rm.T)),
                      ("Retornos diários, só 2022 (inverno cripto)", np.corrcoef(r22.T))]:
        wc.cell(lin, 1, titulo).font = FB
        lin += 1
        wc.cell(lin, 1, "").fill = HDR
        for j, k in enumerate(m.COLS, 2):
            cl = wc.cell(lin, j, NOME[k])
            cl.font, cl.fill, cl.alignment = FH, HDR, Alignment(wrap_text=True)
        wc.row_dimensions[lin].height = 30
        lin += 1
        for i, k in enumerate(m.COLS):
            wc.cell(lin, 1, NOME[k]).font = FB
            for j in range(len(m.COLS)):
                cl = wc.cell(lin, 2 + j, float(M[i, j]))
                cl.number_format, cl.font = NUM, F
                if i != j and m.COLS[i] == "nci" or m.COLS[j] == "nci" and i != j:
                    cl.fill = DEST
            lin += 1
        lin += 1
    wc.cell(lin, 1, "Volatilidade anualizada de cada classe").font = FB
    lin += 1
    for k, s in zip(m.COLS, ra.std(axis=0) * np.sqrt(m.DU)):
        wc.cell(lin, 1, NOME[k]).font = F
        cl = wc.cell(lin, 2, float(s))
        cl.number_format, cl.font = PCT, F
        lin += 1
    wc.column_dimensions["A"].width = 26
    for j in range(2, 10):
        wc.column_dimensions[get_column_letter(j)].width = 13

    # ---------- Metodologia ----------
    wm = wb.create_sheet("Metodologia")
    wm.column_dimensions["A"].width = 140
    for t, f in [
        ("Metodologia", FT),
        ("Base: os 53.017 cenários de analise/resultados_cenarios.csv (NCI de 0,25% a 5%, tirado só de Ibovespa, IHFA, IFIX, "
         "Commodities e MSCI World; CDI e IMA-B intactos), mais a carteira original. Mesmas premissas de simulacao_cenarios_nci.xlsx.", F),
        ("Filtros", FB),
        ("Maior Sharpe, maior retorno, menor volatilidade e menor drawdown: os 25 melhores em cada métrica, no período inteiro.", F),
        ("Equilíbrio: primeiro a fronteira eficiente (cenários que nenhum outro supera ao mesmo tempo em retorno, volatilidade e "
         "drawdown); depois a ordem pelo índice de equilíbrio.", F),
        ("Índice de equilíbrio (0 a 1): média de 4 percentis entre os 53.018 cenários: retorno anualizado (maior), volatilidade "
         "(menor), máximo drawdown (maior) e razão de diversificação (maior). O peso da correlação é 1/4.", F),
        ("Correlação", FB),
        ("Correlação com a original e com o Ibovespa: correlação dos retornos diários da carteira simulada com os da carteira "
         "original e com os do Ibovespa.", F),
        ("Razão de diversificação = soma de (peso × volatilidade) de cada classe ÷ volatilidade da carteira. Quanto maior, "
         "mais a baixa correlação entre as classes reduz o risco. Igual a 1 se todas andassem juntas.", F),
        ("% do risco vindo do NCI = peso do NCI × covariância do NCI com a carteira ÷ variância da carteira (contribuição "
         "para o risco, com o peso-alvo).", F),
        ("Colunas Δ: fórmulas contra a linha da carteira original (linha 5 de cada aba).", F),
        ("Reprodução: python3 analise/cenarios_nci.py && python3 analise/filtrar_cenarios.py; depois abrir no Excel e salvar.", F),
    ]:
        cl = wm.cell(wm.max_row + 1 if wm.max_row > 1 or wm["A1"].value else 1, 1, t)
        cl.font, cl.alignment = f, Alignment(wrap_text=True, vertical="top")

    out = os.path.join(AQUI, "filtros_cenarios_nci.xlsx")
    wb.save(out)
    print("ok:", out)
    for n, l in listas.items():
        print(f"  {n}: {descr(l[0])}")
    print(f"  fronteira eficiente: {len(fronteira)} cenários")


if __name__ == "__main__":
    main()
