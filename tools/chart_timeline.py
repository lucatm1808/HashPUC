"""chart_timeline.py: 9º arquétipo, linha do tempo em faixas (uma por jurisdição), como gráfico de dispersão nativo
do PowerPoint, com planilha embutida ("Editar dados" funciona).

Dados (df): data, jurisdicao, marco, pendente (0/1), posicao (t/b do rótulo).
Spec:
    arquetipo: linha_do_tempo
    faixas: [{nome: Brasil, cor: accent1}, {nome: EUA, cor: accent2}, {nome: UE, cor: accent5}]   # de cima para baixo
    eixo_x: {inicio: 2022-07-01, fim: 2027-03-31}
    hoje: 2026-11-16            # linha tracejada "hoje" (opcional)

Visual: faixa = linha cinza clara; marco = círculo de 8 pt na cor da faixa (vazado se pendente); rótulo em duas linhas
(marco em negrito 9 pt na cor da faixa, "mmm/aa" em 8 pt cinza) com fundo branco; nome da faixa à esquerda, 10 pt negrito.

Posição dos rótulos (coluna `posicao` do CSV): t/b usam o espaço entre faixas, que é estreito; em marcos próximos da
mesma faixa, usar l para o primeiro e r para o segundo (o rótulo fica sobre a faixa). Faixa de cima: t; de baixo: t ou b.
"""
from __future__ import annotations

import pandas as pd
from pptx.chart.data import XyChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches

from chart_engine import (AXIS_FONT_PT, COLOR_CYCLE, EXCEL_EPOCH, NS, TEXT_COLOR_FOR, color_el, el, fill_sppr,
                          line_sppr, no_fill_sppr, rich_tx, sub, txpr)

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _serial(d) -> float:
    return float((pd.Timestamp(d).date() - EXCEL_EPOCH).days)


def _rich_two_lines(l1: str, l2: str, color1: str, size1: float, size2: float):
    tx = el("c:tx")
    rich = sub(tx, "c:rich")
    sub(rich, "a:bodyPr", {"rot": "0", "vert": "horz", "wrap": "none"})
    sub(rich, "a:lstStyle")
    for txt, col, sz, bold in ((l1, color1, size1, True), (l2, "eixo_texto", size2, False)):
        p = sub(rich, "a:p")
        ppr = sub(p, "a:pPr")
        sub(ppr, "a:defRPr", {"sz": int(sz * 100)})
        r = sub(p, "a:r")
        rpr = sub(r, "a:rPr", {"lang": "pt-BR", "sz": int(sz * 100), "b": "1" if bold else "0"})
        rpr.append(color_el(col))
        sub(rpr, "a:latin", {"typeface": "+mn-lt"})
        sub(r, "a:t", text=txt)
    return tx


def _dlbl(idx: int, tx, pos: str | None, fundo: bool = True):
    """Rótulo de um ponto. Fundo branco: rótulo à esquerda/direita fica sobre a linha da faixa e a cobre."""
    d = el("c:dLbl")
    sub(d, "c:idx", {"val": idx})
    d.append(tx)
    d.append(fill_sppr("bg1") if fundo else no_fill_sppr())
    if pos:
        sub(d, "c:dLblPos", {"val": pos})
    for k, v in (("showLegendKey", 0), ("showVal", 1), ("showCatName", 0), ("showSerName", 0),
                 ("showPercent", 0), ("showBubbleSize", 0)):
        sub(d, f"c:{k}", {"val": v})
    return d


def _dlbls(points: list):
    dls = el("c:dLbls")
    for d in points:
        dls.append(d)
    dls.append(no_fill_sppr())
    dls.append(txpr(9, "eixo_texto"))
    for k in ("showLegendKey", "showVal", "showCatName", "showSerName", "showPercent", "showBubbleSize"):
        sub(dls, f"c:{k}", {"val": "0"})
    return dls


def _marker(symbol: str, size: int | None = None, fill: str | None = None, line: tuple[str, int] | None = None):
    mk = el("c:marker")
    sub(mk, "c:symbol", {"val": symbol})
    if size:
        sub(mk, "c:size", {"val": size})
    if fill:
        sp = sub(mk, "c:spPr")
        sp.append(color_el(fill))
        if line:
            ln = sub(sp, "a:ln", {"w": str(line[1])})
            ln.append(color_el(line[0]))
    return mk


def add_timeline(slide, spec: dict, df: pd.DataFrame, x_in: float, y_in: float, w_in: float, h_in: float,
                 name: str | None = None):
    faixas = spec.get("faixas") or [{"nome": j, "cor": COLOR_CYCLE[i]} for i, j in enumerate(df["jurisdicao"].unique())]
    nf = len(faixas)
    ex = spec.get("eixo_x") or {}
    x0 = pd.Timestamp(ex.get("inicio") or (pd.Timestamp(df["data"].min()) - pd.Timedelta(days=200)))
    x1 = pd.Timestamp(ex.get("fim") or (pd.Timestamp(df["data"].max()) + pd.Timedelta(days=120)))
    # rótulos de ano em 1º de janeiro: começa ao meio-dia de 1/jan e anda 365,25 dias por marca
    xmin = _serial(pd.Timestamp(year=x0.year, month=1, day=1)) + 0.5
    xmax = _serial(x1)
    cd = XyChartData()
    plan = []
    for k, f in enumerate(faixas):
        y = nf - k
        sl = cd.add_series(f["nome"])
        sl.add_data_point(xmin, y)
        sl.add_data_point(xmax, y)
        plan.append(("faixa", f, None))
        rows = df[df["jurisdicao"] == f["nome"]].sort_values("data").reset_index(drop=True)
        sm = cd.add_series(f"{f['nome']}: marcos")
        for d in rows["data"]:
            sm.add_data_point(_serial(d), y)
        plan.append(("marcos", f, rows))
    if spec.get("hoje"):
        sh = cd.add_series("hoje")
        sh.add_data_point(_serial(spec["hoje"]), 0.35)
        sh.add_data_point(_serial(spec["hoje"]), nf + 0.75)
        plan.append(("hoje", None, None))
    gf = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, Inches(x_in), Inches(y_in),
                                Inches(w_in), Inches(h_in), cd)
    if name:
        gf.name = name
    cs = gf.chart._chartSpace
    # sem <c:date1904 val="0"/> o PowerPoint usa o calendário de 1904 e desloca as datas em 4 anos
    if cs.find("c:date1904", NS) is None:
        cs.insert(0, el("c:date1904", {"val": "0"}))
    cchart = cs.find("c:chart", NS)
    plot = cchart.find("c:plotArea", NS)
    sc = plot.find("c:scatterChart", NS)
    sc.find("c:scatterStyle", NS).set("val", "lineMarker")
    for ser, (kind, f, rows) in zip(sc.findall("c:ser", NS), plan):
        for tag in ("c:spPr", "c:marker", "c:dPt", "c:dLbls", "c:smooth"):
            for old in ser.findall(tag, NS):
                ser.remove(old)
        anchor = ser.find("c:tx", NS)
        if kind == "faixa":
            sp, mk = line_sppr("eixo_linha", 1.0), _marker("none")
            anchor.addnext(sp)
            sp.addnext(mk)
            lab = _dlbl(0, rich_tx(f["nome"], 10, TEXT_COLOR_FOR.get(f["cor"], f["cor"]), bold=True), "l")
            mk.addnext(_dlbls([lab]))
        elif kind == "marcos":
            sp, mk = no_fill_sppr(), _marker("circle", 8, f["cor"], ("bg1", 9525))
            anchor.addnext(sp)
            sp.addnext(mk)
            last, labels = mk, []
            for i, r in rows.iterrows():
                if int(r.get("pendente", 0) or 0) == 1:   # pendente: círculo vazado
                    dpt = el("c:dPt")
                    sub(dpt, "c:idx", {"val": i})
                    dpt.append(_marker("circle", 8, "bg1", (f["cor"], 19050)))
                    sub(dpt, "c:bubble3D", {"val": "0"})
                    last.addnext(dpt)
                    last = dpt
                d = pd.Timestamp(r["data"])
                quando = f"{MESES[d.month - 1]}/{str(d.year)[2:]}"
                labels.append(_dlbl(i, _rich_two_lines(str(r["marco"]), quando, TEXT_COLOR_FOR.get(f["cor"], f["cor"]), 9, 8),
                                    str(r.get("posicao") or "t")))
            last.addnext(_dlbls(labels))
        else:
            sp, mk = line_sppr("eixo_texto", 0.75, dash="dash"), _marker("none")
            anchor.addnext(sp)
            sp.addnext(mk)
            mk.addnext(_dlbls([_dlbl(1, rich_tx("hoje", 8, "eixo_texto", bold=False), "r")]))
        sub(ser, "c:smooth", {"val": "0"})
    ids = [a.get("val") for a in sc.findall("c:axId", NS)]
    for ax in plot.findall("c:valAx", NS):
        plot.remove(ax)
    for old in plot.findall("c:spPr", NS):
        plot.remove(old)
    axx = el("c:valAx")
    sub(axx, "c:axId", {"val": ids[0]})
    scl = sub(axx, "c:scaling")
    sub(scl, "c:orientation", {"val": "minMax"})
    sub(scl, "c:max", {"val": xmax})
    sub(scl, "c:min", {"val": xmin})
    sub(axx, "c:delete", {"val": "0"})
    sub(axx, "c:axPos", {"val": "b"})
    sub(axx, "c:numFmt", {"formatCode": "yyyy", "sourceLinked": "0"})
    sub(axx, "c:majorTickMark", {"val": "none"})
    sub(axx, "c:minorTickMark", {"val": "none"})
    sub(axx, "c:tickLblPos", {"val": "low"})
    spx = sub(axx, "c:spPr")
    sub(spx, "a:noFill")
    lnx = sub(spx, "a:ln", {"w": "9525"})
    lnx.append(color_el("eixo_linha"))
    axx.append(txpr(AXIS_FONT_PT, "eixo_texto"))
    sub(axx, "c:crossAx", {"val": ids[1]})
    sub(axx, "c:crosses", {"val": "autoZero"})
    sub(axx, "c:crossBetween", {"val": "midCat"})
    sub(axx, "c:majorUnit", {"val": 365.25})
    axy = el("c:valAx")
    sub(axy, "c:axId", {"val": ids[1]})
    scy = sub(axy, "c:scaling")
    sub(scy, "c:orientation", {"val": "minMax"})
    sub(scy, "c:max", {"val": nf + 0.75})
    sub(scy, "c:min", {"val": 0.35})
    sub(axy, "c:delete", {"val": "1"})
    sub(axy, "c:axPos", {"val": "l"})
    sub(axy, "c:numFmt", {"formatCode": "General", "sourceLinked": "0"})
    sub(axy, "c:majorTickMark", {"val": "none"})
    sub(axy, "c:minorTickMark", {"val": "none"})
    sub(axy, "c:tickLblPos", {"val": "nextTo"})
    sub(axy, "c:crossAx", {"val": ids[0]})
    sub(axy, "c:crosses", {"val": "autoZero"})
    sub(axy, "c:crossBetween", {"val": "midCat"})
    plot.append(axx)
    plot.append(axy)
    plot.append(no_fill_sppr())
    lay = plot.find("c:layout", NS)
    if lay is None:
        lay = el("c:layout")
        plot.insert(0, lay)
    for old in list(lay):
        lay.remove(old)
    ml = sub(lay, "c:manualLayout")
    sub(ml, "c:layoutTarget", {"val": "inner"})
    sub(ml, "c:xMode", {"val": "edge"})
    sub(ml, "c:yMode", {"val": "edge"})
    for k, v in (("x", 0.085), ("y", 0.02), ("w", 0.895), ("h", 0.84)):
        sub(ml, f"c:{k}", {"val": v})
    for old in cchart.findall("c:legend", NS):
        cchart.remove(old)
    atd = cchart.find("c:autoTitleDeleted", NS)
    if atd is not None:
        atd.set("val", "1")
    for old in cchart.findall("c:title", NS):
        cchart.remove(old)
    for old in cs.findall("c:spPr", NS) + cs.findall("c:txPr", NS):
        cs.remove(old)
    ext = cs.find("c:externalData", NS)
    sp = no_fill_sppr()
    ext.addprevious(sp)
    sp.addnext(txpr(AXIS_FONT_PT, "eixo_texto", rot=None))
    return gf
