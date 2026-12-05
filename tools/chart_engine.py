"""chart_engine.py: cria gráficos nativos do PowerPoint, com planilha embutida, no estilo do Hashathon.

Os oito arquétipos do plano (seção 1.6) e as regras da skill `.claude/skills/hashathon-chart-style/SKILL.md`.
O python-pptx cria o gráfico e embute a planilha; a área de plotagem é reconstruída com lxml para ter
eixo secundário, combinações (área + linha, coluna + linha), escala log, rótulos em pontos específicos,
formatos numéricos e anotações.

Uso como biblioteca:
    from chart_engine import add_chart, chart_facts, load_data
    df = load_data("slides/05-regulacao/data/g1_clean.csv")
    gf = add_chart(slide, spec, df, x_in, y_in, w_in, h_in)      # spec = dict do spec.yaml (bloco)
    fatos = chart_facts(df, spec)

Uso na linha de comando (teste rápido):
    python tools/chart_engine.py spec.yaml dados.csv saida.pptx
"""
from __future__ import annotations

import copy
import datetime as dt
import math
import re
import sys
from pathlib import Path

import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS = {"c": C, "a": A}

# ---------------------------------------------------------------- tokens de estilo (SKILL.md)

COLORS = {
    "accent1": ("scheme", "accent1", None),
    "accent2": ("scheme", "accent2", None),
    "accent2_escuro": ("scheme", "accent2", [("lumMod", 75000)]),
    "accent2_claro": ("scheme", "accent2", [("lumMod", 60000), ("lumOff", 40000)]),
    "accent3": ("scheme", "accent3", None),
    "accent5": ("scheme", "accent5", None),
    "accent6": ("scheme", "accent6", None),
    "eth": ("srgb", "627EEA", None),
    "stable": ("srgb", "26A17B", None),
    "usdc": ("srgb", "2775CA", None),
    "outros": ("srgb", "A6A6A6", None),
    "faixa": ("srgb", "F0F0F0", None),
    "bg1": ("scheme", "bg1", None),
    "tx1": ("scheme", "tx1", None),
    "eixo_texto": ("srgb", "595959", None),
    "eixo_linha": ("srgb", "D9D9D9", None),
    "grade": ("srgb", "D9D9D9", None),
}
COLOR_CYCLE = ["accent1", "accent2", "accent5", "accent3", "accent6"]
# cor do texto associada a cada cor de série (rótulos, eixo secundário)
TEXT_COLOR_FOR = {"accent2": "accent2_escuro", "accent2_claro": "accent2_escuro", "faixa": "tx1"}

AXIS_FONT_PT = 10
LEGEND_FONT_PT = 10
LABEL_FONT_PT = 12
LINE_W_PT = 2.25
LINE_W_MANY_PT = 1.75
MARKER_SIZE = 6
GAP_WIDTH = {"simples": 219, "empilhado": 20, "empilhado_100": 0, "evento": 500, "faixa": 0}

ARCHETYPES = {
    "linha_pontos":     {"tipo": "linha"},
    "linha_dois_eixos": {"tipo": "linha"},
    "linha_base100":    {"tipo": "linha"},
    "linha_evento":     {"tipo": "linha", "rotulo_fim": True},
    "empilhado_100":    {"tipo": "area", "empilhado": "100%"},
    "colunas_rotulo":   {"tipo": "coluna", "eixo_y_oculto": True, "rotulos_todos": True},
    "area_linha":       {"tipo": "area"},
    "coluna_linha":     {"tipo": "coluna"},
}

EXCEL_EPOCH = dt.date(1899, 12, 30)


# ---------------------------------------------------------------- utilidades XML

def q(tag: str) -> str:
    p, t = tag.split(":")
    return f"{{{NS[p]}}}{t}"


def el(tag: str, attrib: dict | None = None, *children, text: str | None = None):
    e = etree.Element(q(tag))
    for k, v in (attrib or {}).items():
        e.set(k, str(v))
    for ch in children:
        if ch is not None:
            e.append(ch)
    if text is not None:
        e.text = text
    return e


def sub(parent, tag: str, attrib: dict | None = None, text: str | None = None):
    e = el(tag, attrib, text=text)
    parent.append(e)
    return e


def color_el(token_or_hex: str):
    """<a:solidFill> para um token da paleta ou um hex RRGGBB."""
    kind, val, mods = COLORS.get(token_or_hex, ("srgb", token_or_hex.lstrip("#").upper(), None))
    sf = el("a:solidFill")
    c = sub(sf, "a:schemeClr" if kind == "scheme" else "a:srgbClr", {"val": val})
    for name, v in mods or []:
        sub(c, f"a:{name}", {"val": v})
    return sf


def no_fill_sppr(line_too: bool = True):
    sp = el("c:spPr")
    sub(sp, "a:noFill")
    if line_too:
        ln = sub(sp, "a:ln")
        sub(ln, "a:noFill")
    return sp


def line_sppr(color: str, w_pt: float, dash: str | None = None, round_cap: bool = True, fill: str | None = None):
    sp = el("c:spPr")
    if fill:
        sp.append(color_el(fill))
    else:
        sub(sp, "a:noFill")
    ln = sub(sp, "a:ln", {"w": int(round(w_pt * 12700)), "cap": "rnd" if round_cap else "flat"})
    ln.append(color_el(color))
    if dash:
        sub(ln, "a:prstDash", {"val": dash})
    sub(ln, "a:round")
    return sp


def fill_sppr(color: str, border: tuple[str, float] | None = None):
    sp = el("c:spPr")
    sp.append(color_el(color))
    ln = sub(sp, "a:ln")
    if border:
        ln.set("w", str(int(round(border[1] * 12700))))
        ln.append(color_el(border[0]))
    else:
        sub(ln, "a:noFill")
    return sp


def txpr(size_pt: float, color: str, bold: bool = False, rot: int | None = 0):
    t = el("c:txPr")
    bp = sub(t, "a:bodyPr", {"vert": "horz", "wrap": "square", "anchor": "ctr", "anchorCtr": "1"})
    if rot is not None:
        bp.set("rot", str(rot))
    sub(t, "a:lstStyle")
    p = sub(t, "a:p")
    ppr = sub(p, "a:pPr")
    d = sub(ppr, "a:defRPr", {"sz": int(round(size_pt * 100)), "b": "1" if bold else "0", "i": "0", "u": "none",
                               "strike": "noStrike", "kern": "1200", "baseline": "0"})
    d.append(color_el(color))
    sub(d, "a:latin", {"typeface": "+mn-lt"})
    sub(d, "a:ea", {"typeface": "+mn-ea"})
    sub(d, "a:cs", {"typeface": "+mn-cs"})
    sub(p, "a:endParaRPr", {"lang": "pt-BR"})
    return t


def rich_tx(text: str, size_pt: float, color: str, bold: bool = True):
    tx = el("c:tx")
    rich = sub(tx, "c:rich")
    sub(rich, "a:bodyPr", {"rot": "0", "vert": "horz", "wrap": "none"})
    sub(rich, "a:lstStyle")
    p = sub(rich, "a:p")
    r = sub(p, "a:r")
    rpr = sub(r, "a:rPr", {"lang": "pt-BR", "sz": int(round(size_pt * 100)), "b": "1" if bold else "0"})
    rpr.append(color_el(color))
    sub(rpr, "a:latin", {"typeface": "+mn-lt"})
    sub(r, "a:t", text=text)
    return tx


# ---------------------------------------------------------------- formatação pt-BR

def fmt_br(value: float, fmt: str, sinal: bool = False) -> str:
    """Formata um número como o PowerPoint faria com `fmt`, mas com vírgula decimal e ponto de milhar.

    Suporta: prefixo/sufixo entre aspas, #,##0, 0.0, %, vírgulas de escala no fim (0,, = milhões).
    """
    m = re.match(r'^(?:"([^"]*)")?([#,0]*?)(,*)(?:\.(0+))?(,*)(%?)(?:"([^"]*)")?$', fmt or "#,##0")
    if not m:
        return str(value)
    prefix, intpart, scale1, decs, scale2, pct, suffix = m.groups()
    nd = len(decs or "")
    v = value * 100 if pct else value
    v = v / (1000 ** (len(scale1) + len(scale2)))
    s = f"{v:,.{nd}f}"
    s = s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    if "," not in (intpart or ""):
        s = s.replace(".", "")  # sem separador de milhar
    if sinal and v > 0:
        s = "+" + s
    return f"{prefix or ''}{s}{pct}{suffix or ''}"


def fmt_has_decimals(fmt: str) -> bool:
    return bool(re.search(r"\.0", fmt or ""))


# ---------------------------------------------------------------- dados

def load_data(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, comment="#")   # CSVs do plano B têm cabeçalho de proveniência
    return df


def _categories(df: pd.DataFrame, spec: dict) -> tuple[list, str, str]:
    ex = spec.get("eixo_x") or {}
    col = ex.get("coluna") or df.columns[0]
    kind = ex.get("tipo")
    raw = df[col].tolist()
    if kind is None:
        kind = "data" if isinstance(raw[0], str) and re.match(r"^\d{4}-\d{2}-\d{2}", str(raw[0])) else \
               ("numero" if pd.api.types.is_numeric_dtype(df[col]) else "texto")
    if kind == "data":
        cats = [pd.Timestamp(x).date() for x in raw]
    elif kind == "numero":
        cats = [float(x) if not float(x).is_integer() else int(x) for x in raw]
    else:
        cats = [str(x) for x in raw]
    return cats, col, kind


def _cat_pos(cats: list, kind: str, x) -> int:
    """Índice da categoria x (data ISO, número ou texto)."""
    if kind == "data":
        d = pd.Timestamp(x).date()
        for i, c in enumerate(cats):
            if c >= d:
                return i
        return len(cats) - 1
    if kind == "numero":
        best = min(range(len(cats)), key=lambda i: abs(cats[i] - float(x)))
        return best
    return cats.index(str(x))


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * mag:
            return m * mag
    return 10 * mag


# ---------------------------------------------------------------- séries e planilha

def _resolve_series(spec: dict, df: pd.DataFrame) -> list[dict]:
    arch = ARCHETYPES[spec["arquetipo"]]
    out = []
    for i, s in enumerate(spec["series"]):
        s = dict(s)
        s.setdefault("nome", s["coluna"])
        s.setdefault("eixo", "primario")
        s.setdefault("tipo", arch["tipo"])
        s.setdefault("cor", COLOR_CYCLE[i % len(COLOR_CYCLE)])
        s.setdefault("empilhado", arch.get("empilhado"))
        s["papel"] = "dado"
        s["valores"] = [None if pd.isna(v) else float(v) for v in df[s["coluna"]].tolist()]
        out.append(s)
    return out


def _annotation_series(spec: dict, cats: list, kind: str, series: list[dict], y_max_primary: float) -> list[dict]:
    """Anotações viram séries auxiliares (evento, faixa, média)."""
    out = []
    n = len(cats)
    eventos = [an for an in (spec.get("anotacoes") or []) if an["tipo"] == "evento"]
    if eventos:
        idxs = [_cat_pos(cats, kind, an["x"]) for an in eventos]
        vals = [y_max_primary if j in idxs else None for j in range(n)]
        nome = eventos[0].get("rotulo", "Evento") if len(eventos) == 1 else spec.get("nome_eventos", "Eventos")
        out.append({"coluna": "_eventos", "nome": nome, "eixo": "primario", "tipo": "coluna",
                    "cor": eventos[0].get("cor", "accent3"), "papel": "evento", "valores": vals,
                    "legenda": all(an.get("legenda", True) for an in eventos),
                    "rotulos_evento": [(i, an["rotulo"], an.get("deslocamento")) for i, an in zip(idxs, eventos) if an.get("rotulo_no_grafico")]})
    for k, an in enumerate(spec.get("anotacoes") or []):
        t = an["tipo"]
        if t == "evento":
            continue
        elif t == "faixa":
            i0, i1 = _cat_pos(cats, kind, an["de"]), _cat_pos(cats, kind, an["ate"])
            vals = [y_max_primary if i0 <= j <= i1 else None for j in range(n)]
            out.append({"coluna": f"_faixa{k}", "nome": an.get("rotulo", "Faixa"), "eixo": "primario", "tipo": "coluna",
                        "cor": an.get("cor", "faixa"), "papel": "faixa", "valores": vals, "legenda": False,
                        "rotulo": an.get("rotulo"), "rotulo_idx": (i0 + i1) // 2,
                        "rotulo_pos": an.get("posicao_rotulo", "inEnd")})
        elif t == "media":
            ref = next(s for s in series if s["coluna"] == an["serie"])
            i0, i1 = _cat_pos(cats, kind, an["de"]), _cat_pos(cats, kind, an["ate"])
            vals_ref = [v for v in ref["valores"][i0:i1 + 1] if v is not None]
            media = sum(vals_ref) / len(vals_ref)
            vals = [media if i0 <= j <= i1 else None for j in range(n)]
            nome_m = an.get("nome", an.get("rotulo", "Média"))
            na_legenda = bool(an.get("rotulo_na_legenda"))   # valor no nome da legenda, sem rótulo sobre a linha
            if na_legenda:
                nome_m = f"{nome_m} ({fmt_br(media, an.get('formato', '0.0%'))})"
            out.append({"coluna": f"_media{k}", "nome": nome_m, "eixo": ref["eixo"], "tipo": "linha",
                        "cor": an.get("cor", "accent5"), "papel": "media", "tracejado": True, "espessura": 1.75,
                        "valores": vals, "legenda": an.get("legenda", True),
                        "rotulo": None if na_legenda else (an.get("rotulo") or ((an.get("nome", "Média") + " ") + fmt_br(media, an.get("formato", "0.0%")))), "rotulo_idx": (i0 + i1) // 2,
                        "rotulo_pos": an.get("posicao", "t"), "media": media})
    return out


# ---------------------------------------------------------------- construção do XML da área de plotagem

def _group_for(s: dict) -> tuple:
    return (s["tipo"], s["eixo"], s.get("empilhado") or "")


def _new_group(tipo: str, empilhado: str, ax_ids: tuple[int, int], gap: int | None = None):
    if tipo == "linha":
        g = el("c:lineChart")
        sub(g, "c:grouping", {"val": "standard"})
        sub(g, "c:varyColors", {"val": "0"})
    elif tipo == "area":
        g = el("c:areaChart")
        sub(g, "c:grouping", {"val": "percentStacked" if empilhado == "100%" else ("stacked" if empilhado else "standard")})
        sub(g, "c:varyColors", {"val": "0"})
    else:
        g = el("c:barChart")
        sub(g, "c:barDir", {"val": "col"})
        sub(g, "c:grouping", {"val": "percentStacked" if empilhado == "100%" else ("stacked" if empilhado else "clustered")})
        sub(g, "c:varyColors", {"val": "0"})
    return g


def _close_group(g, tipo: str, empilhado: str, ax_ids: tuple[int, int], gap: int | None):
    """Elementos que vêm depois das séries, na ordem do schema."""
    dl = sub(g, "c:dLbls")
    for k in ("showLegendKey", "showVal", "showCatName", "showSerName", "showPercent", "showBubbleSize"):
        sub(dl, f"c:{k}", {"val": "0"})
    if tipo == "coluna":
        sub(g, "c:gapWidth", {"val": gap if gap is not None else (GAP_WIDTH["empilhado_100"] if empilhado == "100%" else (GAP_WIDTH["empilhado"] if empilhado else GAP_WIDTH["simples"]))})
        if empilhado:
            sub(g, "c:overlap", {"val": "100"})
    elif tipo == "linha":
        sub(g, "c:marker", {"val": "1"})
        sub(g, "c:smooth", {"val": "0"})
    sub(g, "c:axId", {"val": ax_ids[0]})
    sub(g, "c:axId", {"val": ax_ids[1]})


def _style_ser(ser, s: dict, n_lines: int):
    """Reescreve spPr/marker da série conforme o tipo; mantém idx, order, tx, cat, val."""
    for tag in ("c:spPr", "c:marker", "c:smooth", "c:dPt", "c:dLbls", "c:invertIfNegative"):
        for old in ser.findall(tag, NS):
            ser.remove(old)
    tx = ser.find("c:tx", NS)
    anchor = tx if tx is not None else ser.find("c:order", NS)
    tipo = s["tipo"]
    if tipo == "linha":
        w = s.get("espessura") or (LINE_W_MANY_PT if n_lines >= 3 else LINE_W_PT)
        sp = line_sppr(s["cor"], w, dash="lgDash" if s.get("tracejado") else None)
        if s.get("invisivel"):                  # linha sem traço: só carrega rótulos (ex. total sobre colunas empilhadas)
            ln = sp.find("a:ln", NS)
            for ch in list(ln):
                ln.remove(ch)
            sub(ln, "a:noFill")
        mk = el("c:marker")
        sub(mk, "c:symbol", {"val": "none"})
        anchor.addnext(sp)
        sp.addnext(mk)
        # smooth vai no fim (depois de val)
        sub(ser, "c:smooth", {"val": "0"})
    elif tipo == "area":
        border = ("bg1", 0.5) if s.get("empilhado") == "100%" else None
        sp = fill_sppr(s["cor"], border)
        anchor.addnext(sp)
    else:
        dense = sum(1 for v in s["valores"] if v is not None) > 60 and s["papel"] == "dado"
        sp = fill_sppr(s["cor"], (s["cor"], 1.5) if dense else None)
        anchor.addnext(sp)
        inv = el("c:invertIfNegative", {"val": "0"})
        sp.addnext(inv)


def _add_point_marker(ser, idx: int, color: str, size: int = MARKER_SIZE):
    dpt = el("c:dPt")
    sub(dpt, "c:idx", {"val": idx})
    mk = sub(dpt, "c:marker")
    sub(mk, "c:symbol", {"val": "circle"})
    sub(mk, "c:size", {"val": size})
    sp = sub(mk, "c:spPr")
    sp.append(color_el(color))
    ln = sub(sp, "a:ln", {"w": "9525"})
    ln.append(color_el("bg1"))
    sub(dpt, "c:bubble3D", {"val": "0"})
    # dPt entra depois de marker (linha) / spPr (área, coluna) e antes de dLbls/cat
    ref = ser.find("c:marker", NS)
    if ref is None:
        ref = ser.find("c:invertIfNegative", NS)
    if ref is None:
        ref = ser.find("c:spPr", NS)
    last_dpt = ser.findall("c:dPt", NS)
    (last_dpt[-1] if last_dpt else ref).addnext(dpt)


def _add_point_labels(ser, points: list[dict], text_color: str, size_pt: float = LABEL_FONT_PT, show_all_fmt: str | None = None):
    """points: [{idx, pos, text?, fmt?}]. Se show_all_fmt, todos os pontos recebem rótulo com esse formato."""
    dls = el("c:dLbls")
    for p in points:
        d = sub(dls, "c:dLbl")
        sub(d, "c:idx", {"val": p["idx"]})
        if p.get("desloc"):                     # deslocamento manual (fração do gráfico; y positivo = para baixo)
            ml = sub(sub(d, "c:layout"), "c:manualLayout")
            sub(ml, "c:x", {"val": p["desloc"][0]})
            sub(ml, "c:y", {"val": p["desloc"][1]})
        if p.get("text") is not None:
            d.append(rich_tx(p["text"], size_pt, p.get("color", text_color), bold=p.get("bold", True)))
        if p.get("fmt"):
            sub(d, "c:numFmt", {"formatCode": p["fmt"], "sourceLinked": "0"})
        d.append(no_fill_sppr())
        d.append(txpr(size_pt, p.get("color", text_color), bold=p.get("bold", True)))
        if p.get("pos"):
            sub(d, "c:dLblPos", {"val": p["pos"]})
        for k, v in (("showLegendKey", 0), ("showVal", 1), ("showCatName", 0), ("showSerName", 0), ("showPercent", 0), ("showBubbleSize", 0)):
            sub(d, f"c:{k}", {"val": v})
    if show_all_fmt:
        sub(dls, "c:numFmt", {"formatCode": show_all_fmt, "sourceLinked": "0"})
    dls.append(no_fill_sppr())
    dls.append(txpr(size_pt, text_color, bold=True))
    if show_all_fmt:
        sub(dls, "c:dLblPos", {"val": "outEnd"})
    for k, v in (("showLegendKey", 0), ("showVal", 1 if show_all_fmt else 0), ("showCatName", 0), ("showSerName", 0), ("showPercent", 0), ("showBubbleSize", 0)):
        sub(dls, f"c:{k}", {"val": v})
    cat = ser.find("c:cat", NS)
    cat.addprevious(dls)


def _axis_x(kind: str, ax_id: int, cross_id: int, spec_x: dict, deleted: bool, cats: list):
    tag = "c:dateAx" if kind == "data" else "c:catAx"
    ax = el(tag)
    sub(ax, "c:axId", {"val": ax_id})
    sc = sub(ax, "c:scaling")
    sub(sc, "c:orientation", {"val": "minMax"})
    if kind == "data" and spec_x.get("fixar_escala"):
        sub(sc, "c:max", {"val": (cats[-1] - EXCEL_EPOCH).days})
        sub(sc, "c:min", {"val": (cats[0] - EXCEL_EPOCH).days})
    sub(ax, "c:delete", {"val": "1" if deleted else "0"})
    sub(ax, "c:axPos", {"val": "b"})
    fmt = spec_x.get("formato") or ("yyyy" if kind == "data" else ("General" if kind == "texto" else "0"))
    sub(ax, "c:numFmt", {"formatCode": fmt, "sourceLinked": "0"})
    sub(ax, "c:majorTickMark", {"val": "none"})
    sub(ax, "c:minorTickMark", {"val": "none"})
    sub(ax, "c:tickLblPos", {"val": "low" if spec_x.get("rotulos_embaixo") else "nextTo"})   # low: rótulos no pé mesmo com valores negativos
    sp = sub(ax, "c:spPr")
    sub(sp, "a:noFill")
    ln = sub(sp, "a:ln", {"w": "9525", "cap": "flat", "cmpd": "sng", "algn": "ctr"})
    ln.append(color_el("eixo_linha"))
    sub(ln, "a:round")
    ax.append(txpr(AXIS_FONT_PT, "eixo_texto"))
    sub(ax, "c:crossAx", {"val": cross_id})
    sub(ax, "c:crosses", {"val": "autoZero"})
    sub(ax, "c:auto", {"val": "1"})
    if kind != "data":
        sub(ax, "c:lblAlgn", {"val": "ctr"})
    sub(ax, "c:lblOffset", {"val": "100"})
    if kind == "data":
        sub(ax, "c:baseTimeUnit", {"val": spec_x.get("unidade_base", "days")})
        sub(ax, "c:majorUnit", {"val": spec_x.get("passo", 1)})
        sub(ax, "c:majorTimeUnit", {"val": spec_x.get("unidade_passo", "years")})
    else:
        if spec_x.get("passo_rotulos"):
            sub(ax, "c:tickLblSkip", {"val": spec_x["passo_rotulos"]})
        sub(ax, "c:noMultiLvlLbl", {"val": "0"})
    return ax


def _axis_y(ax_id: int, cross_id: int, spec_y: dict, secondary: bool, text_color: str, grade: bool,
            deleted: bool, cross_between: str):
    ax = el("c:valAx")
    sub(ax, "c:axId", {"val": ax_id})
    sc = sub(ax, "c:scaling")
    if spec_y.get("log"):
        sub(sc, "c:logBase", {"val": spec_y["log"]})
    sub(sc, "c:orientation", {"val": "minMax"})
    if spec_y.get("max") is not None:
        sub(sc, "c:max", {"val": spec_y["max"]})
    if spec_y.get("min") is not None:
        sub(sc, "c:min", {"val": spec_y["min"]})
    sub(ax, "c:delete", {"val": "1" if deleted else "0"})
    sub(ax, "c:axPos", {"val": "r" if secondary else "l"})
    if grade:
        mg = sub(ax, "c:majorGridlines")
        sp = sub(mg, "c:spPr")
        ln = sub(sp, "a:ln", {"w": "9525", "cap": "flat", "cmpd": "sng", "algn": "ctr"})
        ln.append(color_el("grade"))
        sub(ln, "a:round")
    sub(ax, "c:numFmt", {"formatCode": spec_y.get("formato", "General"), "sourceLinked": "0"})
    sub(ax, "c:majorTickMark", {"val": "none"})
    sub(ax, "c:minorTickMark", {"val": "none"})
    sub(ax, "c:tickLblPos", {"val": "nextTo"})
    ax.append(no_fill_sppr())
    ax.append(txpr(AXIS_FONT_PT, text_color))
    sub(ax, "c:crossAx", {"val": cross_id})
    sub(ax, "c:crosses", {"val": "max" if secondary else "autoZero"})
    sub(ax, "c:crossBetween", {"val": cross_between})
    if spec_y.get("passo") is not None:
        sub(ax, "c:majorUnit", {"val": spec_y["passo"]})
    return ax


def _legend(pos: str, hidden_idx: list[int]):
    lg = el("c:legend")
    sub(lg, "c:legendPos", {"val": {"cima": "t", "baixo": "b", "direita": "r"}.get(pos, "t")})
    for i in hidden_idx:
        le = sub(lg, "c:legendEntry")
        sub(le, "c:idx", {"val": i})
        sub(le, "c:delete", {"val": "1"})
    sub(lg, "c:overlay", {"val": "0"})
    lg.append(no_fill_sppr())
    lg.append(txpr(LEGEND_FONT_PT, "eixo_texto"))
    return lg


# ---------------------------------------------------------------- pontos-chave

def _key_points(values: list[float | None], pontos: list, cats: list, kind: str) -> list[tuple[int, str]]:
    """Devolve [(idx, posicao_padrao)] para os pontos pedidos."""
    valid = [(i, v) for i, v in enumerate(values) if v is not None]
    if not valid:
        return []
    out = []
    for p in pontos:
        if p == "primeiro":
            out.append((valid[0][0], "t"))
        elif p == "ultimo":
            out.append((valid[-1][0], "r"))
        elif p == "pico":
            out.append((max(valid, key=lambda t: t[1])[0], "t"))
        elif p == "vale":
            out.append((min(valid, key=lambda t: t[1])[0], "b"))
        elif isinstance(p, int) and kind != "numero":
            out.append((p, "t"))
        else:
            out.append((_cat_pos(cats, kind, p), "t"))
    seen = set()
    uniq = []
    for i, pos in out:
        if i not in seen:
            seen.add(i)
            uniq.append((i, pos))
    return uniq


# ---------------------------------------------------------------- função principal

def add_chart(slide, spec: dict, df: pd.DataFrame, x_in: float, y_in: float, w_in: float, h_in: float, name: str | None = None):
    """Cria o gráfico no slide e devolve o graphicFrame. Posições em polegadas."""
    if spec["arquetipo"] == "linha_do_tempo":
        from chart_timeline import add_timeline   # 9º arquétipo, em módulo próprio
        return add_timeline(slide, spec, df, x_in, y_in, w_in, h_in, name)
    arch = ARCHETYPES[spec["arquetipo"]]
    cats, cat_col, kind = _categories(df, spec)
    series = _resolve_series(spec, df)
    n_lines = sum(1 for s in series if s["tipo"] == "linha")

    # escala do eixo Y primário (precisa ser conhecida para as anotações de coluna cheia)
    spec_y = dict(spec.get("eixo_y") or {})
    spec_y2 = dict(spec.get("eixo_y2") or {})
    prim = [s for s in series if s["eixo"] == "primario"]
    if spec_y.get("max") is None and any(a["tipo"] in ("evento", "faixa") for a in spec.get("anotacoes") or []):
        vmax = 0.0
        if prim and prim[0].get("empilhado"):
            vmax = max(sum(s["valores"][i] or 0 for s in prim) for i in range(len(cats)))
        else:
            vmax = max(v for s in prim for v in s["valores"] if v is not None)
        spec_y["max"] = 1.0 if prim[0].get("empilhado") == "100%" else _nice_max(vmax * 1.05)
    y_top = spec_y.get("max") if spec_y.get("max") is not None else 1.0
    if prim and prim[0].get("empilhado") == "100%":
        y_top = 1.0
    ann = _annotation_series(spec, cats, kind, series, y_top)
    all_series = series + ann

    # 1) python-pptx cria o gráfico (linha) e embute a planilha com TODAS as colunas
    cd = CategoryChartData(number_format=spec.get("formato_planilha", "General"))
    cd.categories = cats
    if kind == "data":
        cd.categories.number_format = "yyyy-mm-dd"
    elif kind == "numero":
        cd.categories.number_format = (spec.get("eixo_x") or {}).get("formato", "0")
    for s in all_series:
        cd.add_series(s["nome"], s["valores"])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.LINE, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in), cd)
    if name:
        gf.name = name
    chart = gf.chart
    cs = chart._chartSpace
    cchart = cs.find("c:chart", NS)
    plot = cchart.find("c:plotArea", NS)
    sers = plot.findall(".//c:ser", NS)
    assert len(sers) == len(all_series)

    # 2) limpa a área de plotagem e reconstrói
    for child in list(plot):
        plot.remove(child)
    sub(plot, "c:layout")

    AX = {"x1": 500000001, "y1": 500000002, "x2": 500000003, "y2": 500000004}
    has_secondary = any(s["eixo"] == "secundario" for s in all_series)
    groups: dict[tuple, etree._Element] = {}
    order = {"area": 0, "coluna": 1, "linha": 2}
    keys = sorted({_group_for(s) for s in all_series}, key=lambda k: (order[k[0]], k[1]))
    gap_override = spec.get("gap_colunas")
    for key in keys:
        tipo, eixo, emp = key
        ids = (AX["x1"], AX["y1"]) if eixo == "primario" else (AX["x2"], AX["y2"])
        g = _new_group(tipo, emp, ids)
        groups[key] = g
        plot.append(g)
    # move e estiliza as séries
    for s, ser in zip(all_series, sers):
        key = _group_for(s)
        g = groups[key]
        # séries de anotação em coluna formam grupo próprio? Não: compartilham o grupo de colunas do eixo.
        g.append(ser)
        _style_ser(ser, s, n_lines)
    # fecha os grupos (gapWidth especial quando o grupo de colunas só tem anotações)
    for key, g in groups.items():
        tipo, eixo, emp = key
        ids = (AX["x1"], AX["y1"]) if eixo == "primario" else (AX["x2"], AX["y2"])
        gap = gap_override
        members = [s for s in all_series if _group_for(s) == key]
        if tipo == "coluna" and all(m["papel"] in ("evento", "faixa") for m in members):
            gap = GAP_WIDTH["evento"] if any(m["papel"] == "evento" for m in members) else GAP_WIDTH["faixa"]
            if any(m["papel"] == "faixa" for m in members) and any(m["papel"] == "evento" for m in members):
                gap = GAP_WIDTH["faixa"]
        _close_group(g, tipo, emp, ids, gap)

    # 3) rótulos nos pontos-chave
    label_specs = spec.get("rotulos") or []
    if arch.get("rotulo_fim") and not label_specs:
        label_specs = [{"serie": s["coluna"], "pontos": ["ultimo"], "posicao": "r", "formato": spec_y.get("formato_rotulo") or spec_y.get("formato", "0")} for s in series]
    for ls in label_specs:
        s, ser = next((s, ser) for s, ser in zip(all_series, sers) if s["coluna"] == ls["serie"])
        fmt = ls.get("formato") or (spec_y2 if s["eixo"] == "secundario" else spec_y).get("formato", "General")
        text_color = TEXT_COLOR_FOR.get(s["cor"], s["cor"])
        pts = []
        for idx, pos_default in _key_points(s["valores"], ls.get("pontos", ["primeiro", "ultimo"]), cats, kind):
            pos = ls.get("posicao") or pos_default
            if s["tipo"] == "coluna" and pos in ("r", "l"):
                pos = "outEnd" if not s.get("empilhado") else "ctr"
            if s["tipo"] == "area":
                pos = None   # gráficos de área não aceitam dLblPos (o PowerPoint recusa o arquivo)
            if s["tipo"] == "coluna" and s.get("empilhado") and pos == "outEnd":
                pos = "inEnd"   # colunas empilhadas não aceitam outEnd (o PowerPoint recusa o arquivo)
            p = {"idx": idx, "pos": pos}
            if ls.get("deslocamento"):
                p["desloc"] = ls["deslocamento"]
            if ls.get("cor"):
                p["color"] = ls["cor"]          # ex. bg1 para rótulo dentro de coluna escura
            v = s["valores"][idx]
            modo = ls.get("modo")
            if modo == "participacao":          # fatia do total empilhado naquela categoria
                tot = sum((o["valores"][idx] or 0) for o in series if o["eixo"] == s["eixo"] and o["tipo"] == s["tipo"])
                v = v / tot if tot else 0.0
            elif modo == "acumulado":           # soma das séries empilhadas até esta
                k = series.index(s)
                v = sum((o["valores"][idx] or 0) for o in series[:k + 1] if o["eixo"] == s["eixo"] and o["tipo"] == s["tipo"])
            v = v * ls.get("fator", 1) + ls.get("offset", 0)
            if ls.get("texto"):
                p["text"] = ls["texto"]
            elif modo in ("participacao", "acumulado", "literal") or ls.get("fator") or ls.get("offset") or ls.get("sinal")                     or fmt_has_decimals(fmt):
                # texto calculado pelo motor: vírgula decimal garantida (o numFmt seguiria o separador do Windows)
                p["text"] = fmt_br(v, fmt, sinal=bool(ls.get("sinal")))
            else:
                p["fmt"] = fmt
            pts.append(p)
            if s["tipo"] in ("linha",) and not s.get("invisivel"):
                _add_point_marker(ser, idx, s["cor"])
        _add_point_labels(ser, pts, text_color)
    if arch.get("rotulos_todos") and not label_specs:
        for s, ser in zip(series, sers):
            fmt = spec_y.get("formato_rotulo") or spec_y.get("formato", "#,##0")
            if fmt_has_decimals(fmt):
                pts = [{"idx": i, "pos": "outEnd", "text": fmt_br(v, fmt)} for i, v in enumerate(s["valores"]) if v is not None]
                _add_point_labels(ser, pts, TEXT_COLOR_FOR.get(s["cor"], s["cor"]))
            else:
                _add_point_labels(ser, [], TEXT_COLOR_FOR.get(s["cor"], s["cor"]), show_all_fmt=fmt)
    # rótulos dos eventos, escritos dentro do gráfico no topo da linha vertical
    for s, ser in zip(all_series, sers):
        if s["papel"] == "evento" and s.get("rotulos_evento"):
            _add_point_labels(ser, [{"idx": i, "pos": "inEnd", "text": t, "bold": False, "color": "eixo_texto", "desloc": dl}
                                    for i, t, dl in s["rotulos_evento"]], "eixo_texto", size_pt=9)
    # destaques: pinta pontos de uma série de colunas com outra cor (ex. último ano)
    for d in spec.get("destaques") or []:
        s, ser = next((s, ser) for s, ser in zip(all_series, sers) if s["coluna"] == d["serie"])
        for idx, _ in _key_points(s["valores"], d.get("pontos", ["ultimo"]), cats, kind):
            dpt = el("c:dPt")
            sub(dpt, "c:idx", {"val": idx})
            sub(dpt, "c:invertIfNegative", {"val": "0"})
            sub(dpt, "c:bubble3D", {"val": "0"})
            dpt.append(fill_sppr(d.get("cor", "accent2")))
            ref = ser.find("c:invertIfNegative", NS)
            last = ser.findall("c:dPt", NS)
            (last[-1] if last else ref).addnext(dpt)
    # rótulos de anotações (faixa, média)
    for s, ser in zip(all_series, sers):
        if s.get("rotulo") and s["papel"] in ("faixa", "media"):
            color = "tx1" if s["papel"] == "faixa" else TEXT_COLOR_FOR.get(s["cor"], s["cor"])
            pos = s.get("rotulo_pos", "inEnd") if s["papel"] == "faixa" else s.get("rotulo_pos", "t")
            _add_point_labels(ser, [{"idx": s["rotulo_idx"], "pos": pos, "text": s["rotulo"], "bold": s["papel"] != "faixa", "color": color}],
                              color, size_pt=10 if s["papel"] == "faixa" else LABEL_FONT_PT)

    # 4) eixos
    spec_x = spec.get("eixo_x") or {}
    grade = bool(spec.get("grade", False))
    plot.append(_axis_x(kind, AX["x1"], AX["y1"], spec_x, bool(spec_x.get("oculto")), cats))
    y_deleted = bool(arch.get("eixo_y_oculto") or spec_y.get("oculto"))
    first_prim = next((s for s in all_series if s["eixo"] == "primario"), all_series[0])
    cross_between = "midCat" if first_prim["tipo"] == "area" else "between"
    plot.append(_axis_y(AX["y1"], AX["x1"], spec_y, False, spec_y.get("cor_texto", "eixo_texto"), grade, y_deleted, cross_between))
    if has_secondary:
        sec = next(s for s in all_series if s["eixo"] == "secundario")
        plot.append(_axis_x(kind, AX["x2"], AX["y2"], spec_x, True, cats))
        plot.append(_axis_y(AX["y2"], AX["x2"], spec_y2, True, spec_y2.get("cor_texto", TEXT_COLOR_FOR.get(sec["cor"], sec["cor"])), False, False, "between"))
    plot.append(no_fill_sppr())

    if spec.get("horizontal"):                # barras deitadas: barDir=bar, categorias à esquerda, valores embaixo
        for bd in plot.iter("{%s}barDir" % NS["c"]):
            bd.set("val", "bar")
        for ax in plot.findall("c:catAx", NS) + plot.findall("c:dateAx", NS):
            ax.find("c:axPos", NS).set("val", "l")
        for ax in plot.findall("c:valAx", NS):
            ax.find("c:axPos", NS).set("val", "b")

    if spec.get("area_plotagem") and not (spec.get("anotacoes") and any(a["tipo"] == "colchete_queda" for a in spec["anotacoes"])):
        ap = spec["area_plotagem"]
        lay = plot.find("c:layout", NS)
        for old_ in list(lay):
            lay.remove(old_)
        ml = sub(lay, "c:manualLayout")
        sub(ml, "c:layoutTarget", {"val": "inner"})
        sub(ml, "c:xMode", {"val": "edge"})
        sub(ml, "c:yMode", {"val": "edge"})
        for k in ("x", "y", "w", "h"):
            sub(ml, f"c:{k}", {"val": ap[k]})

    # 5) legenda, título, fundo
    for old in cchart.findall("c:legend", NS):
        cchart.remove(old)
    legend_pos = spec.get("legenda", "cima" if len(series) > 1 else "nenhuma")
    if legend_pos and legend_pos != "nenhuma":
        hidden = [i for i, s in enumerate(all_series) if s.get("legenda") is False]
        lg = _legend(legend_pos, hidden)
        plot.addnext(lg)
    atd = cchart.find("c:autoTitleDeleted", NS)
    atd.set("val", "1")
    for old in cchart.findall("c:title", NS):
        cchart.remove(old)
    dba = cchart.find("c:dispBlanksAs", NS)
    if dba is not None:
        dba.set("val", "gap")
    # chartSpace: sem fundo, sem borda; fonte base 10 pt
    for old in cs.findall("c:spPr", NS):
        cs.remove(old)
    for old in cs.findall("c:txPr", NS):
        cs.remove(old)
    ext = cs.find("c:externalData", NS)
    sp = no_fill_sppr()
    ext.addprevious(sp)
    sp.addnext(txpr(AXIS_FONT_PT, "eixo_texto", rot=None))
    rc = cs.find("c:roundedCorners", NS)
    if rc is None:
        rc = el("c:roundedCorners", {"val": "0"})
        cs.find("c:date1904", NS).addnext(rc)

    # 6) anotações desenhadas (colchete de queda) precisam de área de plotagem fixa
    brackets = [a for a in spec.get("anotacoes") or [] if a["tipo"] == "colchete_queda"]
    if brackets:
        _draw_brackets(slide, gf, plot, cchart, brackets, all_series, cats, kind, spec_y, spec_x, legend_pos, x_in, y_in, w_in, h_in)
    return gf


# ---------------------------------------------------------------- colchete de queda (formas sobre o gráfico)

def _draw_brackets(slide, gf, plot, cchart, brackets, all_series, cats, kind, spec_y, spec_x, legend_pos, x_in, y_in, w_in, h_in):
    # área de plotagem interna fixa (frações do gráfico)
    top = 0.14 if legend_pos not in (None, "nenhuma") else 0.06
    lay = {"x": 0.09, "y": top, "w": 0.86, "h": 0.78 - (top - 0.06)}
    layout = plot.find("c:layout", NS)
    ml = sub(layout, "c:manualLayout")
    sub(ml, "c:layoutTarget", {"val": "inner"})
    sub(ml, "c:xMode", {"val": "edge"})
    sub(ml, "c:yMode", {"val": "edge"})
    for k in ("x", "y", "w", "h"):
        sub(ml, f"c:{k}", {"val": lay[k]})
    # eixo Y precisa de min/max fixos
    yax = next(ax for ax in plot.findall("c:valAx", NS) if ax.find("c:axPos", NS).get("val") == "l")
    sc = yax.find("c:scaling", NS)
    prim = [s for s in all_series if s["eixo"] == "primario" and s["papel"] == "dado"]
    vmax = max(v for s in prim for v in s["valores"] if v is not None)
    ymin = float(spec_y.get("min", 0))
    ymax = float(spec_y["max"]) if spec_y.get("max") is not None else _nice_max(vmax * 1.05)
    if sc.find("c:max", NS) is None:
        sub(sc, "c:max", {"val": ymax})
    if sc.find("c:min", NS) is None:
        sub(sc, "c:min", {"val": ymin})
    n = len(cats)

    def xy(i: int, v: float) -> tuple[float, float]:
        fx = (i + 0.5) / n                       # crossBetween=between: ponto no meio da célula
        fy = (v - ymin) / (ymax - ymin)
        px = x_in + w_in * (lay["x"] + lay["w"] * fx)
        py = y_in + h_in * (lay["y"] + lay["h"] * (1 - fy))
        return px, py

    for b in brackets:
        s = next(s for s in all_series if s["coluna"] == b["serie"])
        i0, i1 = _cat_pos(cats, kind, b["de"]), _cat_pos(cats, kind, b["ate"])
        v0, v1 = s["valores"][i0], s["valores"][i1]
        x0, y0 = xy(i0, v0)
        x1, y1 = xy(i1, v1)
        x0 += 0.06                              # começa um pouco à direita do pico, sem cobrir o marcador
        ytop = max(min(y0, y1) - 0.50, y_in + 0.32)   # acima do rótulo do pico, sem sair do gráfico
        color = b.get("cor", "accent1")
        queda = (v1 - v0) / v0
        text = b.get("rotulo") or f"{queda * 100:+.0f}%".replace("+", "")
        shapes = []
        for (ax_, ay_, bx_, by_) in ((x0, y0 - 0.36, x0, ytop), (x0, ytop, x1, ytop), (x1, ytop, x1, y1 - 0.30)):   # para acima do rótulo do vale
            cn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(ax_), Inches(ay_), Inches(bx_), Inches(by_))
            cn.line.width = Pt(0.75)
            _set_line_color(cn, color)
            shapes.append(cn)
        tb = slide.shapes.add_textbox(Inches((x0 + x1) / 2 - 0.3), Inches(ytop - 0.27), Inches(0.6), Inches(0.27))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = text
        r.font.size = Pt(10)
        tb.name = f"colchete {b['serie']} texto"
        for k, cn in enumerate(shapes):
            cn.name = f"colchete {b['serie']} {k}"


def _set_line_color(shape, token: str):
    kind, val, mods = COLORS.get(token, ("srgb", token.lstrip("#").upper(), None))
    from pptx.dml.color import RGBColor
    from pptx.enum.dml import MSO_THEME_COLOR
    if kind == "srgb":
        shape.line.color.rgb = RGBColor.from_string(val)
    else:
        shape.line.color.theme_color = getattr(MSO_THEME_COLOR, val.upper().replace("ACCENT", "ACCENT_"))


# ---------------------------------------------------------------- fatos do gráfico

def chart_facts(df: pd.DataFrame, spec: dict) -> list[dict]:
    """Números que o texto pode citar: variação total, múltiplo, pico e vale com datas, primeiro e último valor."""
    cats, cat_col, kind = _categories(df, spec)
    facts = []
    for s in spec["series"]:
        col = s["coluna"]
        vals = [(c, float(v)) for c, v in zip(cats, df[col].tolist()) if not pd.isna(v)]
        if not vals:
            continue
        (c0, v0), (c1, v1) = vals[0], vals[-1]
        cp, vp = max(vals, key=lambda t: t[1])
        cv, vv = min(vals, key=lambda t: t[1])
        f = {"serie": s.get("nome", col), "coluna": col,
             "primeiro": {"x": str(c0), "valor": v0}, "ultimo": {"x": str(c1), "valor": v1},
             "pico": {"x": str(cp), "valor": vp}, "vale": {"x": str(cv), "valor": vv},
             "variacao_total": (v1 / v0 - 1) if v0 else None, "multiplo": (v1 / v0) if v0 else None,
             "queda_do_pico": (v1 / vp - 1) if vp else None}
        facts.append(f)
    return facts


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    import yaml
    if not argv:
        argv = sys.argv[1:]
    if len(argv) < 3:
        print(__doc__)
        return 2
    spec = yaml.safe_load(open(argv[0], encoding="utf-8"))
    df = load_data(argv[1])
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chart(slide, spec, df, 1.0, 1.0, 6.0, 2.2)
    prs.save(argv[2])
    print("gravado", argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
