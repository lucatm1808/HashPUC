"""Monta analise/simulacao_cenarios_nci.xlsx a partir de analise/resultados_cenarios.csv.

Uso: python3 analise/cenarios_nci.py && python3 analise/gerar_planilha.py
"""
import csv
import os

import numpy as np
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import motor as m

AQUI = os.path.dirname(os.path.abspath(__file__))
RISCO = ["ibovespa", "ihfa", "ifix", "commodities", "msci_world"]
NOME = {"cdi": "Renda Fixa Pós (CDI)", "ima_b": "Inflação (IMA-B)", "ibovespa": "Ibovespa", "ihfa": "Multimercado (IHFA)",
        "ifix": "Fundo Imobiliário (IFIX)", "commodities": "Commodities", "msci_world": "RV Global (MSCI World)", "nci": "Cripto (NCI)"}
CURTO = {"ibovespa": "Ibov", "ihfa": "IHFA", "ifix": "IFIX", "commodities": "Commod.", "msci_world": "MSCI World"}
# Índice de equilíbrio: metade retorno ajustado ao risco, metade risco puro (cada critério normalizado 0–1).
CRIT_RET = ["sharpe", "sortino", "calmar", "j22_sharpe", "brl_sharpe"]
CRIT_RISCO = ["vol", "mdd", "pior_12m", "a22_mdd", "brl_mdd"]
MENOR_MELHOR = {"vol"}

# ---------- estilos ----------
ARIAL = "Arial"
F = Font(name=ARIAL, size=10)
FB = Font(name=ARIAL, size=10, bold=True)
FH = Font(name=ARIAL, size=10, bold=True, color="FFFFFF")
FT = Font(name=ARIAL, size=14, bold=True)
FS = Font(name=ARIAL, size=10, italic=True, color="595959")
HDR = PatternFill("solid", fgColor="1F3328")
ORIG = PatternFill("solid", fgColor="F3E9D2")
REC = PatternFill("solid", fgColor="DCEBFB")
SEC = PatternFill("solid", fgColor="EDEDED")
PCT, PCT1, NUM, INT = "0.00%", "0.0%", "0.00", "#,##0"
DPP = '+0.00" p.p.";-0.00" p.p.";0.00" p.p."'   # diferença de percentuais, em pontos percentuais
DNUM = "+0.00;-0.00;0.00"

ws_ = None


def c(v, font=F, fmt=None, fill=None, al=None):
    cell = WriteOnlyCell(ws_, value=v)
    cell.font = font
    if fmt:
        cell.number_format = fmt
    if fill:
        cell.fill = fill
    if al:
        cell.alignment = al
    return cell


def ler():
    R = []
    with open(os.path.join(AQUI, "resultados_cenarios.csv")) as f:
        for r in csv.DictReader(f):
            R.append({k: (int(v) if k == "id" else float(v)) for k, v in r.items()})
    mn = {k: min(r[k] for r in R) for k in CRIT_RET + CRIT_RISCO}
    mx = {k: max(r[k] for r in R) for k in CRIT_RET + CRIT_RISCO}
    for r in R:
        s = []
        for k in CRIT_RET + CRIT_RISCO:
            x = (r[k] - mn[k]) / (mx[k] - mn[k])
            s.append(1 - x if k in MENOR_MELHOR else x)
        r["score"] = sum(s) / len(s)
    R.sort(key=lambda r: -r["score"])
    for i, r in enumerate(R, 1):
        r["rank"] = i
    return R


def descr(r):
    if r["nci"] == 0:
        return "Carteira original"
    partes = [f"{r['tira_' + k]:.2f}".replace(".", ",").rstrip("0").rstrip(",") + f" {CURTO[k]}" for k in RISCO if r["tira_" + k] > 0]
    return f"{r['nci']:.2f}".replace(".", ",").rstrip("0").rstrip(",") + "% NCI, tirado de " + " + ".join(partes)


def anuais(ids, R):
    datas, P = m.carregar()
    por_id = {r["id"]: r for r in R}
    W = np.array([[por_id[i]["w_" + k] / 100 for k in m.COLS] for i in ids])
    V = m.simular(W, P, datas)
    anos = sorted(set(d[:4] for d in datas))
    out = {}
    for a in anos:
        e = max(t for t, d in enumerate(datas) if d[:4] == a)
        s = max([t for t, d in enumerate(datas) if d[:4] < a] or [0])
        out[a] = V[:, e] / V[:, s] - 1
    return anos, out


JANELA = 756  # 3 anos de dias úteis


def janelas3(ids, R):
    """Retorno a.a. em cada janela de 3 anos (entrada em cada dia útil). Retorna {id: array}."""
    datas, P = m.carregar()
    por_id = {r["id"]: r for r in R}
    W = np.array([[por_id[i]["w_" + k] / 100 for k in m.COLS] for i in ids])
    V = m.simular(W, P, datas)
    r3 = (V[:, JANELA:] / V[:, :-JANELA]) ** (m.DU / JANELA) - 1
    return dict(zip(ids, r3))


def main():
    global ws_
    R = ler()
    base = next(r for r in R if r["id"] == 0)
    N = len(R)
    peso0 = {k: base["w_" + k] for k in RISCO}

    # ---------- cenários destacados ----------
    def melhor(filtro, chave="score"):
        return max((r for r in R if filtro(r)), key=lambda r: r[chave])
    dest = [
        ("Recomendada: maior índice de equilíbrio", melhor(lambda r: True)),
        ("Quase igual, sem cortar mais de 25% de nenhuma classe", melhor(lambda r: all(r["tira_" + k] <= 0.25 * peso0[k] + 1e-9 for k in RISCO))),
        ("Fonte dividida: no máximo 2,5 p.p. de cada classe", melhor(lambda r: all(r["tira_" + k] <= 2.5 + 1e-9 for k in RISCO))),
        ("Risco neutro: volatilidade igual à original", melhor(lambda r: r["vol"] <= base["vol"] + 1e-9, "cagr")),
        ("Proporcional entre os ativos de risco", next(r for r in R if r["nci"] == 5 and [r["tira_" + k] for k in RISCO] == [1.75, 1.0, 0.5, 0.5, 1.25])),
    ]
    anos, ret_ano = anuais([base["id"]] + [r["id"] for _, r in dest], R)
    j3 = janelas3([base["id"]] + [r["id"] for _, r in dest], R)
    n_j3 = len(j3[base["id"]])
    d_rec = j3[dest[0][1]["id"]] - j3[base["id"]]

    wb = Workbook(write_only=True)
    wb.calculation.fullCalcOnLoad = True

    # =============== Resumo ===============
    ws_ = ws = wb.create_sheet("Resumo")
    ws.sheet_properties.tabColor = "1F3328"
    for col, w in zip("ABCDEFGHIJKLM", [34, 11, 15, 15, 12, 15, 12, 15, 12, 15, 12, 15, 12]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "C7"
    ws.append([c("Simulação completa: até 5% de NCI na carteira do Majuba", FT)])
    ws.append([c(f"{N - 1:,} combinações testadas".replace(",", ".") + " (NCI de 0,25% a 5%, em passos de 0,25 p.p., tirado só de ativos de risco; CDI e IMA-B intactos). "
                 "Período 06/01/2020 a 31/07/2025, rebalanceamento mensal, sem custos. Detalhes na aba Metodologia.", FS)])
    ws.append([c(f"Recomendação: {descr(dest[0][1])}. Maior índice de equilíbrio entre os {N:,} cenários".replace(",", ".") +
                 "; melhora Sharpe, Sortino, Calmar, drawdown máximo e pior janela de 12 meses ao mesmo tempo.", FB)])
    ws.append([])
    # cabeçalho
    cab1 = [c("", FH, fill=HDR), c("Melhor se", FH, fill=HDR), c("Carteira original", FH, fill=HDR, al=Alignment(wrap_text=True))]
    for nome, _ in dest:
        cab1 += [c(nome, FH, fill=HDR, al=Alignment(wrap_text=True, vertical="top")), c("Δ vs original", FH, fill=HDR, al=Alignment(wrap_text=True, vertical="top"))]
    ws.append([c("Cenário", FB)] + [c("")] * 12)
    ws.append(cab1)
    row = 6

    def linha(rotulo, melhor_se, chave, fmt, dfmt, fill=None, getter=None):
        nonlocal row
        row += 1
        get = getter or (lambda r, k=chave: r[k])
        cells = [c(rotulo, F, fill=fill), c(melhor_se, FS, fill=fill), c(get(base), F, fmt, fill=ORIG)]
        for j, (_, r) in enumerate(dest):
            col_v = get_column_letter(4 + 2 * j)
            cells += [c(get(r), F, fmt, fill=REC if j == 0 else fill), c(f"={col_v}{row}-$C{row}", F, dfmt, fill=fill)]
        ws.append(cells)

    def secao(t):
        nonlocal row
        row += 1
        ws.append([c(t, FB, fill=SEC)] + [c("", fill=SEC) for _ in range(12)])

    secao("Alocação (% do patrimônio)")
    for k in m.COLS:
        linha(NOME[k], "", "w_" + k, PCT, DPP, getter=lambda r, k=k: r["w_" + k] / 100)
    secao("Período inteiro (dados do desafio)")
    for rot, ms, k, fmt, dfmt in [
        ("Retorno acumulado", "maior", "ret_total", PCT, DPP), ("Retorno anualizado", "maior", "cagr", PCT, DPP),
        ("Volatilidade anualizada", "menor", "vol", PCT, DPP), ("Sharpe (vs CDI)", "maior", "sharpe", NUM, DNUM),
        ("Sortino", "maior", "sortino", NUM, DNUM), ("Máximo drawdown", "maior (menos negativo)", "mdd", PCT, DPP),
        ("Calmar (retorno a.a. ÷ |drawdown|)", "maior", "calmar", NUM, DNUM), ("Pior mês", "maior", "pior_mes", PCT, DPP),
        ("Pior janela de 12 meses", "maior", "pior_12m", PCT, DPP), ("VaR 95% diário", "maior", "var95_diario", PCT, DPP)]:
        linha(rot, ms, k, fmt, dfmt)
    secao("Robustez")
    for rot, ms, k, fmt, dfmt in [
        ("Sharpe 2022–2025 (inclui inverno cripto)", "maior", "j22_sharpe", NUM, DNUM),
        ("Retorno em 2022", "maior", "a22_ret_total", PCT, DPP), ("Drawdown em 2022", "maior", "a22_mdd", PCT, DPP),
        ("Retorno a.a. com NCI/MSCI em R$", "maior", "brl_cagr", PCT, DPP), ("Sharpe com NCI/MSCI em R$", "maior", "brl_sharpe", NUM, DNUM),
        ("Drawdown máx. com NCI/MSCI em R$", "maior", "brl_mdd", PCT, DPP)]:
        linha(rot, ms, k, fmt, dfmt)
    secao(f"Janelas de 3 anos ({n_j3} janelas, uma começando em cada dia útil)")
    linha("Retorno a.a. médio nas janelas", "maior", None, PCT, DPP, getter=lambda r: float(j3[r["id"]].mean()))
    linha("Pior janela de 3 anos (retorno a.a.)", "maior", None, PCT, DPP, getter=lambda r: float(j3[r["id"]].min()))
    row += 1
    cells = [c("Janelas em que rendeu mais que a original"), c("maior", FS), c("—", F, fill=ORIG)]
    for j, (_, r) in enumerate(dest):
        cells += [c(float((j3[r["id"]] > j3[base["id"]]).mean()), F, PCT, fill=REC if j == 0 else None), c("")]
    ws.append(cells)
    secao("Retorno por ano")
    ids = [base["id"]] + [r["id"] for _, r in dest]
    for a in anos:
        vals = dict(zip(ids, ret_ano[a]))
        rot = a + (" (até 31/07)" if a == anos[-1] else " (desde 06/01)" if a == anos[0] else "")
        linha(rot, "maior", None, PCT, DPP, getter=lambda r, v=vals: float(v[r["id"]]))
    secao("Índice de equilíbrio")
    linha("Índice de equilíbrio (0 a 1)", "maior", "score", "0.000", "+0.000;-0.000;0.000")
    linha(f"Posição entre os {N:,} cenários".replace(",", "."), "menor", "rank", INT, "+#,##0;-#,##0;0")
    ws.append([])
    for t in [
        "Conclusões",
        "1. Colocar NCI melhora o retorno ajustado ao risco em todos os níveis testados: o Sharpe sobe a cada 0,25 p.p. de NCI, até o limite de 5%.",
        "2. De onde sai o NCI importa tanto quanto o tamanho da posição: tirar do Ibovespa quase não aumenta a volatilidade, porque o Ibovespa foi o ativo de risco mais caro da carteira (vol. ~25% a.a. para ~2,4% a.a. de retorno).",
        "3. A recomendada ganha da carteira original em 5 dos 6 anos; o custo aparece em 2022 (inverno cripto), quando renderia bem menos e o drawdown do ano seria maior.",
        "4. Se o comitê não quiser reduzir tanto o Ibovespa, dividir a fonte com MSCI World entrega quase o mesmo resultado (ver colunas de alternativas).",
        "5. Para quem quer começar sem aumentar o risco: 1% de NCI tirado do Ibovespa mantém a volatilidade igual à original e ainda sobe o retorno.",
        f"6. Em {100 * (d_rec > 0).mean():.0f}% das {n_j3} janelas de 3 anos a recomendada rendeu mais que a original (em média {f'{100 * d_rec.mean():+.1f}'.replace('.', ',')} p.p. a.a.; "
        f"no pior caso {f'{100 * d_rec.min():+.1f}'.replace('.', ',')} p.p.). A Hashdex chega a conclusão parecida com outra carteira e outro período: 5% em NCI elevou o retorno "
        "em todas as janelas de 3 anos, +3,7 p.p. a.a. em média (Market Pulse T3'26, p. 33; em referencias/).",
        "Atenção: o resultado depende do período 2020–2025, que teve forte alta de cripto e Ibovespa fraco. Rentabilidade passada não garante rentabilidade futura.",
    ]:
        ws.append([c(t, FB if t in ("Conclusões",) else F)])

    # =============== Melhor por nível de NCI ===============
    ws_ = ws = wb.create_sheet("Por nível de NCI")
    ws.freeze_panes = "B5"
    widths = [10] + [8] * 5 + [11] * 6 + [3] + [8] * 5 + [11] * 4
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.append([c("Melhor e pior combinação para cada nível de NCI (pelo índice de equilíbrio)", FT)])
    ws.append([c("Mostra quanto a escolha de onde tirar o NCI muda o resultado. Valores de “tira” em p.p. do patrimônio.", FS)])
    ws.append([c("", FH, fill=HDR)] + [c("MELHOR combinação", FH, fill=HDR)] + [c("", fill=HDR) for _ in range(10)] + [c("")] +
              [c("PIOR combinação", FH, fill=HDR)] + [c("", fill=HDR) for _ in range(8)])
    cab = ["% NCI"] + [f"Tira {CURTO[k]}" for k in RISCO] + ["Retorno a.a.", "Volatilidade", "Sharpe", "Máx. drawdown", "Retorno 2022", "Índice"] + [""] + \
          [f"Tira {CURTO[k]}" for k in RISCO] + ["Retorno a.a.", "Sharpe", "Máx. drawdown", "Índice"]
    ws.append([c(h, FH, fill=HDR, al=Alignment(wrap_text=True)) if h else c("") for h in cab])
    ws.append([c(0, F, PCT, ORIG)] + [c(0, F, PCT, ORIG) for _ in RISCO] + [c(base["cagr"], F, PCT, ORIG), c(base["vol"], F, PCT, ORIG),
              c(base["sharpe"], F, NUM, ORIG), c(base["mdd"], F, PCT, ORIG), c(base["a22_ret_total"], F, PCT, ORIG), c(base["score"], F, "0.000", ORIG),
              c(""), c("← carteira original", FS)])
    for u in range(1, 21):
        n = u * 0.25
        grupo = [r for r in R if abs(r["nci"] - n) < 1e-9]
        b, w = grupo[0], grupo[-1]  # R está ordenado por índice
        ws.append([c(n / 100, F, PCT)] + [c(b["tira_" + k] / 100, F, PCT) for k in RISCO] +
                  [c(b["cagr"], F, PCT), c(b["vol"], F, PCT), c(b["sharpe"], F, NUM), c(b["mdd"], F, PCT), c(b["a22_ret_total"], F, PCT), c(b["score"], F, "0.000"), c("")] +
                  [c(w["tira_" + k] / 100, F, PCT) for k in RISCO] + [c(w["cagr"], F, PCT), c(w["sharpe"], F, NUM), c(w["mdd"], F, PCT), c(w["score"], F, "0.000")])
    ws.append([])
    ws.append([c("Números de cenários por nível: de 5 (0,25%) a 10.556 (5%).", FS)])

    # =============== Efeito por ativo ===============
    ws_ = ws = wb.create_sheet("Efeito por ativo")
    ws.freeze_panes = "B4"
    for i, w in enumerate([30, 10, 12, 12, 10, 12, 12, 12, 12, 12, 12], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.append([c("Tirando o NCI de uma classe só", FT)])
    ws.append([c("Compara de qual ativo de risco é melhor tirar. IFIX e Commodities só têm 4% na carteira, então o máximo vindo deles é 4%.", FS)])
    cab = ["Cenário", "% NCI", "Retorno a.a.", "Volatilidade", "Sharpe", "Máx. drawdown", "Sharpe 2022–25", "Sharpe em R$",
           "Δ Retorno a.a.", "Δ Volatilidade", "Δ Sharpe"]
    ws.append([c(h, FH, fill=HDR, al=Alignment(wrap_text=True)) for h in cab])
    ws.append([c("Carteira original", FB, fill=ORIG), c(0, F, PCT, ORIG), c(base["cagr"], F, PCT, ORIG), c(base["vol"], F, PCT, ORIG),
               c(base["sharpe"], F, NUM, ORIG), c(base["mdd"], F, PCT, ORIG), c(base["j22_sharpe"], F, NUM, ORIG), c(base["brl_sharpe"], F, NUM, ORIG)])
    row = 4
    for nivel in (1.0, 5.0):
        for k in RISCO:
            alvo = min(nivel, peso0[k])
            r = next((x for x in R if x["nci"] == alvo and x["tira_" + k] == alvo), None)
            if r is None:
                continue
            row += 1
            ws.append([c(descr(r)), c(r["nci"] / 100, F, PCT), c(r["cagr"], F, PCT), c(r["vol"], F, PCT), c(r["sharpe"], F, NUM), c(r["mdd"], F, PCT),
                       c(r["j22_sharpe"], F, NUM), c(r["brl_sharpe"], F, NUM),
                       c(f"=C{row}-$C$4", F, DPP), c(f"=D{row}-$D$4", F, DPP), c(f"=E{row}-$E$4", F, DNUM)])

    # =============== Todos os cenários ===============
    ws_ = ws = wb.create_sheet("Todos os cenários")
    cols = [("Posição", "rank", INT, 8), ("Cenário", None, None, 44), ("% NCI", "nci", PCT, 8)] + \
           [(f"Tira {CURTO[k]}", "tira_" + k, PCT, 8) for k in RISCO] + \
           [(f"Novo peso {CURTO[k]}", "w_" + k, PCT, 9) for k in RISCO] + [
        ("Retorno acumulado", "ret_total", PCT, 11), ("Retorno a.a.", "cagr", PCT, 10), ("Volatilidade", "vol", PCT, 10), ("Sharpe", "sharpe", NUM, 8),
        ("Sortino", "sortino", NUM, 8), ("Máx. drawdown", "mdd", PCT, 10), ("Calmar", "calmar", NUM, 8), ("Pior mês", "pior_mes", PCT, 9),
        ("Pior 12 meses", "pior_12m", PCT, 9), ("VaR 95% diário", "var95_diario", PCT, 9), ("Sharpe 2022–25", "j22_sharpe", NUM, 9),
        ("Retorno 2022", "a22_ret_total", PCT, 9), ("Drawdown 2022", "a22_mdd", PCT, 9), ("Retorno a.a. em R$", "brl_cagr", PCT, 10),
        ("Sharpe em R$", "brl_sharpe", NUM, 9), ("Máx. drawdown em R$", "brl_mdd", PCT, 10), ("Índice de equilíbrio", "score", "0.000", 10)]
    deltas = [("Δ Retorno a.a.", "cagr", DPP), ("Δ Volatilidade", "vol", DPP), ("Δ Sharpe", "sharpe", DNUM), ("Δ Máx. drawdown", "mdd", DPP)]
    for i, (_, _, _, w) in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for j in range(len(deltas)):
        ws.column_dimensions[get_column_letter(len(cols) + 1 + j)].width = 11
    col_de = {k: get_column_letter(i) for i, (_, k, _, _) in enumerate(cols, 1) if k}
    ws.freeze_panes = "D6"
    ws.append([c(f"Todos os {N:,} cenários, do mais equilibrado para o menos".replace(",", "."), FT)])
    ws.append([c("Use os filtros do cabeçalho. “Tira” = p.p. do patrimônio retirados da classe para comprar NCI. CDI (26%) e IMA-B (25%) ficam iguais em todos. "
                 "Os Δ comparam com a carteira original (linha 4).", FS)])
    ws.append([])

    def valores(r, fill=None, bold=False):
        out = []
        for _, k, fmt, _ in cols:
            if k is None:
                v = descr(r)
            elif k in ("nci",) or k.startswith("tira_") or k.startswith("w_"):
                v = r[k] / 100
            else:
                v = r[k]
            out.append(c(v, FB if bold else F, fmt, fill))
        return out
    ws.append(valores(base, ORIG, True) + [c("← carteira original (referência)", FS)])
    hdr = [h for h, _, _, _ in cols] + [h for h, _, _ in deltas]
    ws.append([c(h, FH, fill=HDR, al=Alignment(wrap_text=True, vertical="top")) for h in hdr])
    for i, r in enumerate(R):
        row = 6 + i
        ws.append(valores(r, REC if i == 0 else None) + [c(f"={col_de[k]}{row}-{col_de[k]}$4", F, fmt) for _, k, fmt in deltas])
    ws.auto_filter.ref = f"A5:{get_column_letter(len(hdr))}{5 + N}"

    # =============== Metodologia ===============
    ws_ = ws = wb.create_sheet("Metodologia")
    ws.column_dimensions["A"].width = 130
    for t, f in [
        ("Metodologia", FT),
        ("Dados", FB),
        ("precos.csv do desafio, diário de 06/01/2020 a 31/07/2025. Só dias úteis brasileiros (linhas com CDI); lacunas preenchidas com o último valor (1.398 dias).", F),
        ("No CSV, NCI e MSCI World estão em dólar (sem câmbio). Resultado principal usa os dados como vieram; as colunas “em R$” convertem os dois pela PTAX do Banco Central (SGS 1).", F),
        ("Cenários", FB),
        ("Carteira original do Majuba: CDI 26%, IMA-B 25%, Ibovespa 18%, IHFA 10%, IFIX 4%, Commodities 4%, MSCI World 13%.", F),
        ("NCI de 0,25% a 5% em passos de 0,25 p.p.; o NCI sai de qualquer combinação de Ibovespa, IHFA, IFIX, Commodities e MSCI World, em passos de 0,25 p.p. "
         "CDI e IMA-B nunca são reduzidos. Total: 53.017 combinações + a carteira original.", F),
        ("Simulação", FB),
        ("Rebalanceamento mensal (primeiro dia útil de cada mês), sem taxas, impostos ou custos de transação, como no simulador da Hashdex.", F),
        ("Retornos diários; anualização com 252 dias úteis. Sharpe = (retorno anualizado − CDI anualizado) ÷ volatilidade anualizada. "
         "Sortino usa só o desvio dos dias abaixo do CDI. Calmar = retorno anualizado ÷ |máximo drawdown|.", F),
        ("Pior janela de 12 meses = pior retorno em 252 dias úteis seguidos. VaR 95% diário = 5º percentil dos retornos diários.", F),
        ("Robustez: Sharpe 2022–2025 (janela que começa no inverno cripto), retorno e drawdown só de 2022, e as métricas com NCI/MSCI World convertidos para R$.", F),
        ("Janelas de 3 anos: retorno anualizado de cada período de 756 dias úteis seguidos, com entrada em cada dia útil (mesmo teste do Market Pulse T3'26 da Hashdex, p. 33).", F),
        ("Índice de equilíbrio", FB),
        ("Média de 10 critérios, cada um normalizado de 0 (pior cenário testado) a 1 (melhor). Metade mede retorno ajustado ao risco "
         "(Sharpe, Sortino, Calmar, Sharpe 2022–2025, Sharpe em R$) e metade mede risco puro (volatilidade, máximo drawdown, pior janela de 12 meses, "
         "drawdown em 2022, máximo drawdown em R$). Pesos iguais; para mudar, edite CRIT_RET/CRIT_RISCO em analise/gerar_planilha.py.", F),
        ("Reprodução", FB),
        ("python3 analise/cenarios_nci.py && python3 analise/gerar_planilha.py  (o motor está em analise/motor.py e bate com o simulador web).", F),
        ("Aviso", FB),
        ("Simulação teórica com índices de mercado. Rentabilidade passada não garante rentabilidade futura; o período 2020–2025 teve forte alta de cripto.", F),
    ]:
        ws.append([c(t, f, al=Alignment(wrap_text=True, vertical="top"))])

    out = os.path.join(AQUI, "simulacao_cenarios_nci.xlsx")
    wb.save(out)
    print("ok:", out)
    for nome, r in dest:
        print(f"  {nome}: {descr(r)} | posição {r['rank']}")
    print("  original: posição", base["rank"])


if __name__ == "__main__":
    main()
