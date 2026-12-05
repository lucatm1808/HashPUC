"""slide_etapas.py: linha do tempo em etapas (fluxograma horizontal com anos), para o caminho de adoção do BTC.

Spec: slide, apos_titulo (opcional), layout, titulo, subtitulo, rodape (opcional), fontes,
etapas [{ano, titulo, marcos [str], hoje, cor: cinza|azul_claro|azul_medio|azul|azul_escuro|laranja}],
rodape_quadro {hoje: str, proximo_titulo: str, proximo_texto: str}.

Uso:
    python tools/slide_etapas.py slides/xx/spec.yaml --deck deck/build/x.pptx [--render]
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import slide_builder  # noqa: E402
from risk_matrix import AZUL, AZUL_CLARO, AZUL_MEDIO, BRANCO, CINZA_TXT, FONTE, LARANJA, _gradiente, _rect  # noqa: E402
from text_fit import measure  # noqa: E402

LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)
CINZA_CLARO = RGBColor(0xF2, 0xF5, 0xF9)
CORES = {"cinza": (RGBColor(0x8C, 0x8C, 0x8C), RGBColor(0x6F, 0x6F, 0x6F)), "azul_claro": (AZUL_CLARO, AZUL_MEDIO),
         "azul_medio": (AZUL_MEDIO, AZUL), "azul": (AZUL, AZUL_MEDIO), "azul_escuro": (RGBColor(0x0F, 0x2B, 0x47), AZUL),
         "laranja": (LARANJA, LARANJA_ESC)}

X0, X1 = 1.05, 13.0
Y_ANO, Y_EIXO = 1.28, 1.86
Y_CX, Y_CX1, H_CAB = 2.12, 5.62, 0.62
GAP = 0.20
Y_Q0, Y_Q1 = 5.90, 6.95


def _tb(slide, x, y, w, h, ancora=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancora
    return tf


def _par(tf, runs, pt, cor, primeiro=False, alinh=PP_ALIGN.LEFT, depois=0, antes=0):
    p = tf.paragraphs[0] if primeiro else tf.add_paragraph()
    p.alignment = alinh
    p.space_after = Pt(depois)
    p.space_before = Pt(antes)
    for rd in runs:
        r = p.add_run()
        r.text = rd["t"]
        r.font.name, r.font.size = FONTE, Pt(rd.get("pt", pt))
        r.font.bold = bool(rd.get("b"))
        r.font.italic = bool(rd.get("i"))
        r.font.color.rgb = rd.get("cor", cor)
    return p


def _ri(texto, **kw):
    return [dict(t=r["t"], i=r.get("italico", False), **kw) for r in slide_builder._italic_runs(texto)]


def _seta(slide, x1, y1, x2, y2, cor, w=2.0):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = cor
    c.line.width = Pt(w)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def desenhar(slide, spec):
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx not in (100, 101, 119):
            ph._element.getparent().remove(ph._element)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (0.55, 4.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)
    avisos = []
    et = spec["etapas"]
    n = len(et)
    w = (X1 - X0 - GAP * (n - 1)) / n

    # eixo do tempo com setas
    _seta(slide, X0, Y_EIXO, X1 + 0.05, Y_EIXO, AZUL, 2.25)
    pt_marco = 10.5
    for k, e in enumerate(et):
        x = X0 + k * (w + GAP)
        c1, c2 = CORES[e.get("cor", "azul")]
        cx = x + w / 2
        # ano e ponto no eixo
        tf = _tb(slide, x, Y_ANO, w, 0.42, MSO_ANCHOR.BOTTOM)
        _par(tf, [{"t": str(e["ano"]), "b": True}], 20, c1 if e.get("cor") != "cinza" else CINZA_TXT, primeiro=True, alinh=PP_ALIGN.CENTER)
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - 0.09), Inches(Y_EIXO - 0.09), Inches(0.18), Inches(0.18))
        dot.fill.solid()
        dot.fill.fore_color.rgb = c1
        dot.line.color.rgb = BRANCO
        dot.line.width = Pt(1.5)
        c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(cx), Inches(Y_EIXO + 0.09), Inches(cx), Inches(Y_CX))
        c.line.color.rgb = c1
        c.line.width = Pt(1.25)
        # caixa: cabeçalho
        cab = _rect(slide, x, Y_CX, w, H_CAB, c1, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
        cab.adjustments[0] = 0.12
        _gradiente(cab, c1, c2, angulo=0)
        t = cab.text_frame
        t.word_wrap = True
        t.margin_left = t.margin_right = Inches(0.06)
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(t, [{"t": f"{k + 1}. ", "b": True}] + _ri(e["titulo"], b=True), 11.5, BRANCO, primeiro=True, alinh=PP_ALIGN.CENTER)
        # corpo: marcos
        y_hoje = Y_CX1 - 0.86
        corpo = _rect(slide, x, Y_CX + H_CAB - 0.06, w, Y_CX1 - Y_CX - H_CAB + 0.06, BRANCO, linha=c1)
        corpo.shadow.inherit = False
        tf = _tb(slide, x + 0.10, Y_CX + H_CAB + 0.06, w - 0.18, y_hoje - (Y_CX + H_CAB + 0.06) - 0.04)
        alt = 0
        for i, m in enumerate(e["marcos"]):
            _par(tf, [{"t": "• ", "b": True, "cor": c1}] + _ri(m), pt_marco, CINZA_TXT, primeiro=(i == 0), depois=4)
            alt += measure([{"t": "• " + m}], w - 0.18, pt_marco)["height_in"] + 4 / 72
        if alt > y_hoje - (Y_CX + H_CAB + 0.06) - 0.04:
            avisos.append(f"etapa {k + 1}: marcos com {alt:.2f}\" não cabem")
        # "hoje": número atual
        hj = _rect(slide, x + 0.06, y_hoje, w - 0.12, 0.80, CINZA_CLARO, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
        hj.adjustments[0] = 0.10
        t = hj.text_frame
        t.word_wrap = True
        t.margin_left = t.margin_right = Inches(0.06)
        t.margin_top = t.margin_bottom = Inches(0.02)
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(t, [{"t": "Hoje: ", "b": True, "cor": c1 if e.get("cor") != "cinza" else CINZA_TXT}] + _ri(e["hoje"]), 9.5, CINZA_TXT,
             primeiro=True, alinh=PP_ALIGN.CENTER)
        if measure([{"t": "Hoje: " + e["hoje"]}], w - 0.24, 9)["lines"] > 4:
            avisos.append(f"etapa {k + 1}: 'hoje' longo demais")
        # seta entre etapas
        if k < n - 1:
            _seta(slide, x + w + 0.02, Y_CX + H_CAB / 2, x + w + GAP - 0.02, Y_CX + H_CAB / 2, AZUL_MEDIO, 1.75)

    # quadro de baixo: onde estamos e próximo degrau
    q = spec["rodape_quadro"]
    wq = (X1 - X0) * 0.64
    a = _rect(slide, X0, Y_Q0, wq, Y_Q1 - Y_Q0, CINZA_CLARO, linha=AZUL, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    a.adjustments[0] = 0.10
    t = a.text_frame
    t.word_wrap = True
    t.margin_left = t.margin_right = Inches(0.14)
    t.vertical_anchor = MSO_ANCHOR.MIDDLE
    _par(t, [{"t": "Onde estamos: ", "b": True, "cor": AZUL}] + _ri(q["hoje"]), 11, CINZA_TXT, primeiro=True)
    _seta(slide, X0 + wq + 0.04, (Y_Q0 + Y_Q1) / 2, X0 + wq + 0.30, (Y_Q0 + Y_Q1) / 2, LARANJA, 2.0)
    b = _rect(slide, X0 + wq + 0.34, Y_Q0, X1 - X0 - wq - 0.34, Y_Q1 - Y_Q0, BRANCO, linha=LARANJA, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    b.adjustments[0] = 0.10
    b.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    b.line.width = Pt(1.75)
    t = b.text_frame
    t.word_wrap = True
    t.margin_left = t.margin_right = Inches(0.12)
    t.vertical_anchor = MSO_ANCHOR.MIDDLE
    _par(t, _ri(q["proximo_titulo"], b=True), 11.5, LARANJA_ESC, primeiro=True)
    _par(t, _ri(q["proximo_texto"]), 10, CINZA_TXT)
    return {"avisos": avisos}


def build(spec_path, deck, render_png=False):
    spec_path = Path(spec_path)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    prs = Presentation(str(deck))
    layout = next(l for l in prs.slide_layouts if l.name == spec.get("layout", "1_Quatro graficos"))
    titulos = [slide_builder._titulo(s).strip() for s in prs.slides]
    pos = titulos.index(spec["apos_titulo"]) + 1 if spec.get("apos_titulo") in titulos else spec["slide"] - 1
    slide = prs.slides.add_slide(layout)
    lst = prs.slides._sldIdLst
    novo = list(lst)[-1]
    lst.remove(novo)
    lst.insert(pos, novo)
    slide_builder._set_runs(slide_builder._ph(slide, 100), slide_builder._italic_runs(spec["titulo"]))
    if spec.get("subtitulo"):
        slide_builder._set_runs(slide_builder._ph(slide, 101), slide_builder._italic_runs(spec["subtitulo"]))
    ph = slide_builder._ph(slide, 119)
    if ph is not None and (spec.get("rodape") or spec.get("fontes")):
        datas = sorted({f["data_consulta"] for f in spec.get("fontes", []) if f.get("data_consulta")})
        d = dt.date.fromisoformat(datas[-1]).strftime("%d/%m/%Y") if datas else None
        texto = spec.get("rodape") or (f"Fontes: {', '.join(dict.fromkeys(f['nome'] for f in spec['fontes']))}" + (f" (consulta em {d})" if d else ""))
        slide_builder._set_runs(ph, [{"t": texto}])
    info = desenhar(slide, spec)
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = ROOT / "deck" / "build" / f"Layout-Padrao-Hashathon-{stamp}.pptx"
    prs.save(str(out))
    print(f"linha do tempo inserida na posição {pos + 1}; deck {out.relative_to(ROOT)} ({len(prs.slides)} slides); avisos: {info['avisos']}")
    if render_png:
        from render import render
        files = render(out, spec_path.parent / "preview", slides=[pos + 1], quiet=True)
        print("png:", files[0].relative_to(ROOT))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args(argv)
    build(a.spec, a.deck, a.render)
    return 0


if __name__ == "__main__":
    sys.exit(main())
