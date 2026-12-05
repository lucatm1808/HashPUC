"""fluxo_valor.py: cria um slide novo (depois de um slide de referência) com um fluxograma horizontal na metade de cima:
motores → centro → ramos (cada ramo com título, texto e indicador). A metade de baixo fica livre para tools/metade_inferior.py.

Spec: apos_titulo, titulo, subtitulo, rodape, fluxo {motores {titulo, itens []}, centro {titulo, texto},
ramos [{titulo, texto, indicador, cor: laranja|azul|cinza, status (opcional)}]}, y0, y1.

Uso:
    python tools/fluxo_valor.py slides/xx/spec_fluxo.yaml --deck deck/build/x.pptx
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import slide_builder  # noqa: E402
from risk_matrix import AZUL, AZUL_MEDIO, BRANCO, CINZA_TXT, FONTE, LARANJA, _gradiente, _rect  # noqa: E402

LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)
CINZA = RGBColor(0x6F, 0x6F, 0x6F)
CORES = {"laranja": (LARANJA, LARANJA_ESC), "azul": (AZUL, AZUL_MEDIO), "cinza": (CINZA, RGBColor(0x8C, 0x8C, 0x8C))}
X0, X1 = 1.05, 13.0


def _par(tf, runs, pt, cor, primeiro=False, alinh=PP_ALIGN.LEFT, depois=0):
    p = tf.paragraphs[0] if primeiro else tf.add_paragraph()
    p.alignment = alinh
    p.space_after = Pt(depois)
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


def _seta(slide, x1, y1, x2, y2, cor=AZUL):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = cor
    c.line.width = Pt(1.75)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def _caixa(slide, x, y, w, h, c1, c2):
    cx = _rect(slide, x, y, w, h, c1, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    cx.adjustments[0] = 0.10
    _gradiente(cx, c1, c2, angulo=0)
    t = cx.text_frame
    t.word_wrap = True
    t.margin_left = t.margin_right = Inches(0.10)
    t.margin_top = t.margin_bottom = Inches(0.04)
    t.vertical_anchor = MSO_ANCHOR.MIDDLE
    return t


def desenhar(slide, spec):
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx not in (100, 101, 119):
            ph._element.getparent().remove(ph._element)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (0.55, 4.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)
    f = spec["fluxo"]
    y0, y1 = spec.get("y0", 1.25), spec.get("y1", 3.55)
    hm = y1 - y0
    # motores
    wm = 2.25
    t = _caixa(slide, X0, y0, wm, hm, AZUL_MEDIO, AZUL)
    _par(t, _ri(f["motores"]["titulo"], b=True), 11.5, BRANCO, primeiro=True, alinh=PP_ALIGN.CENTER, depois=4)
    for it in f["motores"]["itens"]:
        _par(t, _ri("• " + it), 10, BRANCO, depois=2)
    # centro
    xc, wc = X0 + wm + 0.35, 2.55
    _seta(slide, X0 + wm + 0.03, y0 + hm / 2, xc - 0.03, y0 + hm / 2)
    t = _caixa(slide, xc, y0 + 0.25, wc, hm - 0.5, AZUL, AZUL_MEDIO)
    _par(t, _ri(f["centro"]["titulo"], b=True), 12.5, BRANCO, primeiro=True, alinh=PP_ALIGN.CENTER, depois=4)
    _par(t, _ri(f["centro"]["texto"]), 10, BRANCO, alinh=PP_ALIGN.CENTER)
    # ramos
    xr = xc + wc + 0.45
    wr = X1 - xr
    n = len(f["ramos"])
    gap = 0.10
    hr = (hm - gap * (n - 1)) / n
    for k, r in enumerate(f["ramos"]):
        yr = y0 + k * (hr + gap)
        c1, c2 = CORES[r.get("cor", "azul")]
        _seta(slide, xc + wc + 0.03, y0 + hm / 2, xr - 0.03, yr + hr / 2, c1)
        caixa = _rect(slide, xr, yr, wr, hr, RGBColor(0xF6, 0xF8, 0xFB), linha=c1, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
        caixa.adjustments[0] = 0.12
        faixa = _rect(slide, xr, yr, 0.09, hr, c1)
        tb = slide.shapes.add_textbox(Inches(xr + 0.20), Inches(yr + 0.03), Inches(wr - 0.30), Inches(hr - 0.06))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(tf, _ri(r["titulo"], b=True, cor=c2 if r.get("cor") == "laranja" else c1) + [{"t": "  "}] + _ri(r["texto"]), 10, CINZA_TXT,
             primeiro=True, depois=1)
        _par(tf, [{"t": "Indicador: ", "b": True, "cor": c1}] + _ri(r["indicador"], b=True), 10, CINZA_TXT)
    return {}


def build(spec_path, deck):
    spec_path = Path(spec_path)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    prs = Presentation(str(deck))
    layout = next(l for l in prs.slide_layouts if l.name == spec.get("layout", "1_Quatro graficos"))
    titulos = [slide_builder._titulo(s).strip() for s in prs.slides]
    pos = titulos.index(spec["apos_titulo"]) + 1
    slide = prs.slides.add_slide(layout)
    lst = prs.slides._sldIdLst
    novo = list(lst)[-1]
    lst.remove(novo)
    lst.insert(pos, novo)
    slide_builder._set_runs(slide_builder._ph(slide, 100), slide_builder._italic_runs(spec["titulo"]))
    slide_builder._set_runs(slide_builder._ph(slide, 101), slide_builder._italic_runs(spec["subtitulo"]))
    if spec.get("rodape"):
        slide_builder._set_runs(slide_builder._ph(slide, 119), [{"t": spec["rodape"]}])
    desenhar(slide, spec)
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = ROOT / "deck" / "build" / f"Layout-Padrao-Hashathon-{stamp}.pptx"
    prs.save(str(out))
    print(f"fluxograma inserido na posição {pos + 1}; deck {out.relative_to(ROOT)}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--deck", required=True)
    a = ap.parse_args(argv)
    build(a.spec, a.deck)
    return 0


if __name__ == "__main__":
    sys.exit(main())
