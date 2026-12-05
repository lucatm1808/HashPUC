"""metade_inferior.py: desenha a metade de baixo de um slide existente em três seções:
duas com gráfico nativo (texto + título do gráfico + gráfico, a partir de blocos de um spec já aprovado) e uma com citação
(foto opcional + frase + atribuição) e um espaço tracejado reservado para o texto do Rodrigo.

Spec: deck_titulo (título do slide a alterar), y0, y1, secoes [{tipo: grafico, spec, bloco, texto, titulo_grafico} |
{tipo: citacao, foto (caminho ou vazio), quote, autor, fonte, espaco_titulo, espaco_dica}], rodape (opcional).

Uso:
    python tools/metade_inferior.py slides/xx/spec_baixo.yaml --deck deck/build/base.pptx [--render]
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
from chart_engine import add_chart, load_data  # noqa: E402
from risk_matrix import AZUL, BRANCO, CINZA_TXT, FONTE, LARANJA, _rect  # noqa: E402
from text_fit import measure  # noqa: E402

LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)
CINZA = RGBColor(0x8C, 0x8C, 0x8C)
CINZA_CLARO = RGBColor(0xF2, 0xF5, 0xF9)
X0, X1, GAP = 1.05, 13.0, 0.22


def _tb(slide, x, y, w, h, ancora=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancora
    return tf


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


def _marcador(slide, x, y):
    """Copia o quadradinho azul do layout (a imagem 'Image 0' do layout do slide) para a posição (x, y)."""
    from io import BytesIO
    img = next((sh for sh in slide.slide_layout.shapes if sh.shape_type == 13), None)   # 13 = PICTURE
    if img is None:
        return 0.0
    slide.shapes.add_picture(BytesIO(img.image.blob), Inches(x), Inches(y), img.width, img.height)
    return img.width / 914400


def _secao_grafico(slide, s, x, y0, w, y1, avisos):
    pt = s.get("pt", 10)
    recuo = 0.0
    if s.get("marcador", True):
        recuo = _marcador(slide, x, y0 + 0.01) + 0.09   # quadradinho ao lado do texto, como nos outros slides
    wt = w - recuo
    m = measure([{"t": s["texto"]}], wt, pt)
    tf = _tb(slide, x + recuo, y0, wt, m["height_in"] + 0.05)
    _par(tf, _ri(s["texto"]), pt, CINZA_TXT, primeiro=True)
    y = y0 + m["height_in"] + 0.10
    tf = _tb(slide, x, y, w, 0.22)
    _par(tf, _ri(s["titulo_grafico"]), 9, CINZA, primeiro=True)
    y += measure([{"t": s["titulo_grafico"]}], w, 9)["height_in"] + 0.04
    spec = yaml.safe_load((ROOT / s["spec"]).read_text(encoding="utf-8"))
    bloco = next(b for b in spec["blocos"] if b["id"] == s["bloco"])
    bloco = {**bloco, **(s.get("ajustes") or {})}   # ajustes para o tamanho menor (rótulos, legenda)
    df = load_data((ROOT / s["spec"]).parent / bloco["dados"]["arquivo_limpo"])
    h = y1 - y
    if h < 1.5:
        avisos.append(f"gráfico {s['bloco']} com só {h:.2f}\" de altura")
    add_chart(slide, bloco, df, x, y, w, h, name=f"grafico_extra_{s['bloco']}")
    if m["lines"] > s.get("max_linhas", 5):
        avisos.append(f"texto do {s['bloco']} com {m['lines']} linhas")


def _secao_citacao(slide, s, x, y0, w, y1):
    h_q = s.get("altura_citacao", 1.55)
    caixa = _rect(slide, x, y0, w, h_q, CINZA_CLARO, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    caixa.adjustments[0] = 0.08
    _rect(slide, x, y0 + 0.08, 0.07, h_q - 0.16, AZUL)
    d = 0.82
    fx, fy = x + 0.18, y0 + 0.14
    foto = s.get("foto")
    if foto and (ROOT / foto).exists():
        pic = slide.shapes.add_picture(str(ROOT / foto), Inches(fx), Inches(fy), Inches(d), Inches(d))
        # recorte em círculo
        sp = pic._element.spPr
        geom = sp.find("{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom")
        if geom is not None:
            geom.set("prst", "ellipse")
    else:
        ph = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(fx), Inches(fy), Inches(d), Inches(d))
        ph.fill.solid()
        ph.fill.fore_color.rgb = RGBColor(0xDD, 0xE6, 0xF1)
        ph.line.color.rgb = AZUL
        t = ph.text_frame
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(t, [{"t": "foto"}], 8, AZUL, primeiro=True, alinh=PP_ALIGN.CENTER)
    tf = _tb(slide, fx + d + 0.12, y0 + 0.10, w - (d + 0.42), h_q - 0.18, MSO_ANCHOR.MIDDLE)
    _par(tf, [{"t": f"“{s['quote']}”", "i": True, "b": True}], s.get("pt", 9.5), AZUL, primeiro=True, depois=3)
    _par(tf, [{"t": "— " + s["autor"]}], 8.5, CINZA_TXT)
    # espaço do Rodrigo
    ye = y0 + h_q + 0.12
    box = _rect(slide, x, ye, w, y1 - ye, BRANCO, linha=LARANJA, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    box.adjustments[0] = 0.06
    box.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    box.line.width = Pt(1.5)
    tf = _tb(slide, x + 0.12, ye + 0.08, w - 0.24, y1 - ye - 0.16)
    _par(tf, [{"t": s["espaco_titulo"], "b": True}], 10.5, LARANJA_ESC, primeiro=True, depois=3)
    _par(tf, [{"t": s["espaco_dica"], "i": True}], 9, CINZA)


def _secao_caixa(slide, s, x, y0, w, y1):
    """Caixa simples com título e texto (ex.: adendo), fundo claro e borda laranja."""
    box = _rect(slide, x, y0, w, y1 - y0, CINZA_CLARO, linha=LARANJA, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    box.adjustments[0] = 0.06
    tf = _tb(slide, x + 0.15, y0 + 0.12, w - 0.30, y1 - y0 - 0.24, MSO_ANCHOR.MIDDLE)
    _par(tf, _ri(s["titulo"], b=True), 11.5, LARANJA_ESC, primeiro=True, depois=6)
    for i, par in enumerate(s["paragrafos"]):
        _par(tf, _ri(par), s.get("pt", 10.5), CINZA_TXT, depois=5)


def build(spec_path, deck, render_png=False):
    spec_path = Path(spec_path)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    prs = Presentation(str(deck))
    idx = next(i for i, s in enumerate(prs.slides) if slide_builder._titulo(s).strip() == spec["deck_titulo"])
    slide = prs.slides[idx]
    if any(sh.name.startswith("grafico_extra_") for sh in slide.shapes):
        raise SystemExit("a metade de baixo já foi desenhada neste slide; monte a partir de um deck sem ela")
    y0, y1 = spec.get("y0", 4.12), spec.get("y1", 7.02)
    secs = spec["secoes"]
    larg = [s.get("largura", 1) for s in secs]
    total_w = X1 - X0 - GAP * (len(secs) - 1)
    avisos = []
    x = X0
    for s, lw in zip(secs, larg):
        w = total_w * lw / sum(larg)
        if s["tipo"] == "grafico":
            _secao_grafico(slide, s, x, y0, w, y1, avisos)
        elif s["tipo"] == "caixa":
            _secao_caixa(slide, s, x, y0, w, y1)
        else:
            _secao_citacao(slide, s, x, y0, w, y1)
        x += w + GAP
    if spec.get("rodape"):
        ph = slide_builder._ph(slide, 119)
        if ph is not None:
            slide_builder._set_runs(ph, [{"t": spec["rodape"]}])
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = ROOT / "deck" / "build" / f"Layout-Padrao-Hashathon-{stamp}.pptx"
    prs.save(str(out))
    print(f"metade de baixo desenhada no slide {idx + 1}; deck {out.relative_to(ROOT)}; avisos: {avisos}")
    if render_png:
        from render import render
        files = render(out, spec_path.parent / "preview", slides=[idx + 1], quiet=True)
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
