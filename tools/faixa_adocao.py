"""faixa_adocao.py: faixa compacta (metade de um slide) com o caminho da adoção do BTC em etapas, cada uma com o ano em que
começou e o status: aberta (porta aberta), parcial ou ainda não. Sem datas futuras.

desenhar_faixa(slide, spec, y0, y1) desenha entre y0 e y1 (polegadas), na largura útil do slide (X0 a X1), e pode ser usada em
qualquer slide. O build cria um slide de prévia com a faixa na metade de cima.

Spec: faixa {titulo (opcional), etapas [{ano, titulo, texto, status: aberta|parcial|nao, sub (opcional) [{t, status}]}], legenda (bool)}.

Uso:
    python tools/faixa_adocao.py slides/xx/spec.yaml --deck deck/build/x.pptx [--render]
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
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import slide_builder  # noqa: E402
from risk_matrix import AZUL, AZUL_MEDIO, BRANCO, CINZA_TXT, FONTE, LARANJA, _gradiente, _rect  # noqa: E402
from text_fit import measure  # noqa: E402

LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)
VERDE = RGBColor(0x2E, 0x7D, 0x32)
CINZA = RGBColor(0x9A, 0x9A, 0x9A)
X0, X1 = 1.05, 13.0
STATUS = {"aberta": ("✔ porta aberta", VERDE), "parcial": ("◐ em parte", LARANJA_ESC), "nao": ("○ ainda não", CINZA)}


def _tb(slide, x, y, w, h, ancora=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancora
    return tf


def _par(tf, runs, pt, cor, primeiro=False, alinh=PP_ALIGN.CENTER, depois=0):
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


def desenhar_faixa(slide, spec, y0, y1):
    f = spec["faixa"]
    et = f["etapas"]
    n = len(et)
    avisos = []
    y = y0
    if f.get("titulo"):
        tf = _tb(slide, X0, y, X1 - X0, 0.28, MSO_ANCHOR.MIDDLE)
        _par(tf, _ri(f["titulo"], b=True), 12, AZUL, primeiro=True, alinh=PP_ALIGN.LEFT)
        y += 0.34
    w = (X1 - X0) / n
    h_ano, h_chev = 0.30, 0.56
    y_chev = y + h_ano
    y_txt = y_chev + h_chev + 0.08
    y_st = y1 - 0.30
    for k, e in enumerate(et):
        x = X0 + k * w
        st = e.get("status", "aberta")
        # ano em que começou
        tf = _tb(slide, x, y, w, h_ano, MSO_ANCHOR.BOTTOM)
        cor_ano = {"aberta": AZUL, "parcial": LARANJA_ESC, "nao": CINZA}[st]
        _par(tf, [{"t": str(e["ano"]), "b": True}], 15, cor_ano, primeiro=True)
        # chevron da etapa
        forma = MSO_SHAPE.PENTAGON if k == 0 else MSO_SHAPE.CHEVRON
        ch = slide.shapes.add_shape(forma, Inches(x), Inches(y_chev), Inches(w + (0.10 if k < n - 1 else -0.02)), Inches(h_chev))
        ch.shadow.inherit = False
        if st == "aberta":
            ch.fill.solid()
            _gradiente(ch, AZUL_MEDIO if k < n - 2 else AZUL, AZUL, angulo=0)
            ch.line.fill.background()
            cor_txt = BRANCO
        else:   # parcial: contorno tracejado laranja, fundo claro
            ch.fill.solid()
            ch.fill.fore_color.rgb = RGBColor(0xFF, 0xF4, 0xE6)
            ch.line.color.rgb = LARANJA
            ch.line.width = Pt(1.75)
            ch.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            cor_txt = LARANJA_ESC
        t = ch.text_frame
        t.word_wrap = True
        t.margin_left = Inches(0.22 if k else 0.08)
        t.margin_right = Inches(0.12)
        t.margin_top = t.margin_bottom = 0
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(t, _ri(e["titulo"], b=True), 11, cor_txt, primeiro=True)
        # texto curto da etapa
        tf = _tb(slide, x + 0.10, y_txt, w - 0.20, y_st - y_txt - 0.04)
        _par(tf, _ri(e["texto"]), 9.5, CINZA_TXT, primeiro=True, depois=2)
        for s in e.get("sub") or []:
            rot, cor = STATUS[s["status"]]
            _par(tf, [{"t": rot.split(" ")[0] + " ", "b": True, "cor": cor}] + _ri(s["t"]), 9.5, CINZA_TXT, depois=1)
        alt = measure([{"t": e["texto"]}], w - 0.20, 9.5)["height_in"] + sum(
            measure([{"t": "✔ " + s["t"]}], w - 0.20, 9.5)["height_in"] for s in e.get("sub") or [])
        if alt > y_st - y_txt - 0.04:
            avisos.append(f"etapa {k + 1}: texto com {alt:.2f}\" não cabe em {y_st - y_txt - 0.04:.2f}\"")
        # status
        rot, cor = STATUS[st]
        tf = _tb(slide, x, y_st, w, 0.28, MSO_ANCHOR.MIDDLE)
        _par(tf, [{"t": rot, "b": True}], 10, cor, primeiro=True)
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
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx not in (100, 101, 119):
            ph._element.getparent().remove(ph._element)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (0.55, 4.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)
    slide_builder._set_runs(slide_builder._ph(slide, 100), slide_builder._italic_runs(spec.get("titulo", "Prévia: faixa da adoção")))
    if spec.get("subtitulo"):
        slide_builder._set_runs(slide_builder._ph(slide, 101), slide_builder._italic_runs(spec["subtitulo"]))
    ph = slide_builder._ph(slide, 119)
    if ph is not None and spec.get("rodape"):
        slide_builder._set_runs(ph, [{"t": spec["rodape"]}])
    info = desenhar_faixa(slide, spec, spec.get("y0", 1.25), spec.get("y1", 4.0))
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = ROOT / "deck" / "build" / f"Layout-Padrao-Hashathon-{stamp}.pptx"
    prs.save(str(out))
    print(f"faixa da adoção na posição {pos + 1}; deck {out.relative_to(ROOT)} ({len(prs.slides)} slides); avisos: {info['avisos']}")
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
