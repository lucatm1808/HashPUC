"""slide_consenso.py: slide conceitual em fluxograma de ideias (pergunta no topo, três colunas de teorias com cartões de autores,
veredito de cada coluna, quadro de síntese e um espaço reservado para o texto do Rodrigo à direita).

Spec: slide (posição em que o slide NOVO é inserido), apos_titulo (opcional: insere logo depois do slide com esse título),
titulo, subtitulo, fontes, pergunta, colunas [{titulo, definicao, cor: laranja|azul|cinza, cartoes [{autor, quote, explicacao,
lado: favor|contra|neutro}], veredito}], sintese {titulo, itens [{t, ok: sim|nao|parcial}]}, espaco_trio {titulo, dica}.

Uso:
    python tools/slide_consenso.py slides/xx/spec.yaml --deck deck/build/base.pptx [--render]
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
from risk_matrix import AZUL, AZUL_MEDIO, BRANCO, CINZA_TXT, FONTE, LARANJA, _gradiente, _rect  # noqa: E402
from text_fit import measure  # noqa: E402

LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)
CINZA = RGBColor(0x8C, 0x8C, 0x8C)
CINZA_CLARO = RGBColor(0xF2, 0xF5, 0xF9)
VERDE = RGBColor(0x2E, 0x7D, 0x32)
VERMELHO = RGBColor(0xB0, 0x30, 0x30)
COR_LADO = {"favor": LARANJA, "contra": AZUL, "neutro": CINZA}
COR_COL = {"laranja": (LARANJA, LARANJA_ESC), "azul": (AZUL, AZUL_MEDIO), "cinza": (RGBColor(0x59, 0x59, 0x59), CINZA)}

X0, XCOL1, XR0, XR1 = 1.05, 10.20, 10.38, 13.0     # colunas de X0 a XCOL1; painel da direita de XR0 a XR1
Y_PERG, H_PERG = 1.22, 0.40
Y_CAB, H_CAB = 1.84, 0.52
Y_CARD0, Y_VERED, H_VERED = 2.44, 6.42, 0.54
GAP_COL, GAP_CARD = 0.14, 0.07
PT_CARD = 9.5


def _tb(slide, x, y, w, h, ancora=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancora
    return tb, tf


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


def _seta(slide, x1, y1, x2, y2, cor=AZUL):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = cor
    c.line.width = Pt(1.5)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def _runs_italico(texto):
    return [dict(t=r["t"], i=r.get("italico", False)) for r in slide_builder._italic_runs(texto)]


def _altura_card(c, w, pt):
    lh = []
    lh.append(measure([{"t": c["autor"], "b": True}], w, pt)["height_in"])
    lh.append(measure([{"t": f"“{c['quote']}”", "i": True, "b": True}], w, pt)["height_in"])
    lh.append(measure([{"t": r["t"], "i": r.get("italico", False)} for r in slide_builder._italic_runs(c["explicacao"])], w, pt)["height_in"])
    return sum(lh) + 2 * 2 / 72 + 0.18      # espaço entre parágrafos + margens (folga para a renderização)


def desenhar(slide, spec):
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx not in (100, 101, 119):
            ph._element.getparent().remove(ph._element)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (0.55, 4.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)
    avisos = []

    # ---- pergunta
    larg = XCOL1 - X0
    q = _rect(slide, X0 + larg * 0.18, Y_PERG, larg * 0.64, H_PERG, AZUL, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    _gradiente(q, AZUL, AZUL_MEDIO, angulo=0)
    tf = q.text_frame
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    _par(tf, _runs_italico(spec["pergunta"]), 13, BRANCO, primeiro=True, alinh=PP_ALIGN.CENTER)
    for r in tf.paragraphs[0].runs:
        r.font.bold = True

    cols = spec["colunas"]
    cw = (larg - GAP_COL * (len(cols) - 1)) / len(cols)
    disp = Y_VERED - 0.08 - Y_CARD0
    # a mesma fonte em todas as colunas: a maior em que todas cabem
    for pt in (PT_CARD, 9.0, 8.5, 8.0):
        if all(sum(_altura_card(c, cw - 0.30, pt) for c in col["cartoes"]) + GAP_CARD * (len(col["cartoes"]) - 1) <= disp
               for col in cols):
            break
    for k, col in enumerate(cols):
        x = X0 + k * (cw + GAP_COL)
        c1, c2 = COR_COL[col.get("cor", "azul")]
        _seta(slide, X0 + larg / 2, Y_PERG + H_PERG, x + cw / 2, Y_CAB - 0.02, c1)
        cab = _rect(slide, x, Y_CAB, cw, H_CAB, c1, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
        cab.adjustments[0] = 0.12
        _gradiente(cab, c1, c2, angulo=0)
        t = cab.text_frame
        t.word_wrap = True
        t.margin_left = t.margin_right = Inches(0.08)
        t.margin_top = t.margin_bottom = Inches(0.03)
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(t, [{"t": col["titulo"], "b": True}], 12, BRANCO, primeiro=True, alinh=PP_ALIGN.CENTER)
        _par(t, _runs_italico(col["definicao"]), 9, BRANCO, alinh=PP_ALIGN.CENTER)

        # cartões: mede e encaixa entre Y_CARD0 e o veredito
        alts = [_altura_card(c, cw - 0.30, pt) for c in col["cartoes"]]
        total = sum(alts) + GAP_CARD * (len(alts) - 1)
        if total > disp:
            avisos.append(f"coluna {k + 1}: cartões com {total:.2f}\" não cabem em {disp:.2f}\"")
        extra = (disp - total) / len(alts) if total < disp else 0
        y = Y_CARD0
        for c, a in zip(col["cartoes"], alts):
            h = a + extra
            box = _rect(slide, x, y, cw, h, BRANCO, linha=RGBColor(0xC8, 0xD3, 0xE0), forma=MSO_SHAPE.ROUNDED_RECTANGLE)
            box.adjustments[0] = 0.06
            _rect(slide, x, y + 0.06, 0.07, h - 0.12, COR_LADO[c.get("lado", "neutro")])
            _, tf = _tb(slide, x + 0.17, y + 0.05, cw - 0.27, h - 0.08, MSO_ANCHOR.MIDDLE)
            _par(tf, [{"t": c["autor"], "b": True}], pt, AZUL, primeiro=True, depois=2)
            cq = LARANJA_ESC if c.get("lado") == "favor" else (AZUL_MEDIO if c.get("lado") == "contra" else CINZA_TXT)
            _par(tf, [{"t": f"“{c['quote']}”", "i": True, "b": True}], pt, cq, depois=2)
            _par(tf, [dict(t=r["t"], i=r.get("italico", False)) for r in slide_builder._italic_runs(c["explicacao"])], pt, CINZA_TXT)
            y += h + GAP_CARD

        # veredito da coluna
        v = _rect(slide, x, Y_VERED, cw, H_VERED, CINZA_CLARO, linha=c1, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
        v.adjustments[0] = 0.12
        t = v.text_frame
        t.word_wrap = True
        t.margin_left = t.margin_right = Inches(0.08)
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        _par(t, [{"t": "Para o BTC: ", "b": True, "cor": c1}] + [dict(t=r["t"], i=r.get("italico", False))
                                                                  for r in slide_builder._italic_runs(col["veredito"])],
             9.5, CINZA_TXT, primeiro=True, alinh=PP_ALIGN.CENTER)

    # ---- painel da direita: síntese (requisitos) e espaço do trio
    s = spec["sintese"]
    ys0, ys1 = Y_PERG, 4.55
    cab = _rect(slide, XR0, ys0, XR1 - XR0, 0.40, AZUL)
    _gradiente(cab, LARANJA, LARANJA_ESC, angulo=0)
    t = cab.text_frame
    t.margin_left = Inches(0.10)
    t.vertical_anchor = MSO_ANCHOR.MIDDLE
    _par(t, _runs_italico(s["titulo"]), 11.5, BRANCO, primeiro=True)
    for r in t.paragraphs[0].runs:
        r.font.bold = True
    corpo = _rect(slide, XR0, ys0 + 0.40, XR1 - XR0, ys1 - ys0 - 0.40, BRANCO, linha=LARANJA)
    _, tf = _tb(slide, XR0 + 0.10, ys0 + 0.47, XR1 - XR0 - 0.18, ys1 - ys0 - 0.52)
    if s.get("intro"):
        _par(tf, _runs_italico(s["intro"]), 9, CINZA_TXT, primeiro=True, depois=3)
    marca = {"sim": ("✔ ", VERDE), "nao": ("✘ ", VERMELHO), "parcial": ("◐ ", LARANJA_ESC)}
    for i, it in enumerate(s["itens"]):
        m, cor = marca[it["ok"]]
        _par(tf, [{"t": m, "b": True, "cor": cor}] + [dict(t=r["t"], i=r.get("italico", False))
                                                      for r in slide_builder._italic_runs(it["t"])],
             9, CINZA_TXT, primeiro=(i == 0 and not s.get("intro")), depois=2)
    if s.get("conclusao"):
        _par(tf, [dict(t=r["t"], i=r.get("italico", False), b=True) for r in slide_builder._italic_runs(s["conclusao"])],
             9, AZUL, depois=0)
    alt = sum(measure([{"t": x["t"]}], XR1 - XR0 - 0.18, 9)["height_in"] + 2 / 72 for x in s["itens"])
    if alt > ys1 - ys0 - 0.6:
        avisos.append(f"síntese com {alt:.2f}\" pode não caber")

    e = spec["espaco_trio"]
    ye0, ye1 = ys1 + 0.15, Y_VERED + H_VERED
    box = _rect(slide, XR0, ye0, XR1 - XR0, ye1 - ye0, BRANCO, linha=LARANJA)
    box.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    box.line.width = Pt(1.5)
    _, tf = _tb(slide, XR0 + 0.12, ye0 + 0.08, XR1 - XR0 - 0.24, ye1 - ye0 - 0.16)
    _par(tf, [{"t": e["titulo"], "b": True}], 11, LARANJA_ESC, primeiro=True, depois=4)
    _par(tf, [{"t": e.get("dica", ""), "i": True}], 9, CINZA)   # o Rodrigo substitui o texto da dica
    return {"avisos": avisos}


def build(spec_path, deck, render_png=False):
    spec_path = Path(spec_path)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    prs = Presentation(str(deck))
    layout = next(l for l in prs.slide_layouts if l.name == spec.get("layout", "1_Quatro graficos"))
    titulos = [slide_builder._titulo(s).strip() for s in prs.slides]
    if spec.get("apos_titulo") and spec["apos_titulo"] in titulos:
        pos = titulos.index(spec["apos_titulo"]) + 1
    else:
        pos = spec["slide"] - 1
    slide = prs.slides.add_slide(layout)
    lst = prs.slides._sldIdLst
    novo = list(lst)[-1]
    lst.remove(novo)
    lst.insert(pos, novo)
    slide_builder._set_runs(slide_builder._ph(slide, 100), slide_builder._italic_runs(spec["titulo"]))
    if spec.get("subtitulo"):
        slide_builder._set_runs(slide_builder._ph(slide, 101), slide_builder._italic_runs(spec["subtitulo"]))
    if spec.get("fontes"):
        datas = sorted({f["data_consulta"] for f in spec["fontes"] if f.get("data_consulta")})
        d = dt.date.fromisoformat(datas[-1]).strftime("%d/%m/%Y") if datas else None
        nomes = ", ".join(dict.fromkeys(f["nome"] for f in spec["fontes"]))
        ph = slide_builder._ph(slide, 119)
        if ph is not None:
            texto = spec.get("rodape") or (f"Fontes: {nomes}" + (f" (consulta em {d})" if d else ""))
            slide_builder._set_runs(ph, [{"t": texto}], spec.get("rodape_pt"))
    info = desenhar(slide, spec)
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = ROOT / "deck" / "build" / f"Layout-Padrao-Hashathon-{stamp}.pptx"
    prs.save(str(out))
    print(f"slide de consenso inserido na posição {pos + 1}; deck {out.relative_to(ROOT)} ({len(prs.slides)} slides); avisos: {info['avisos']}")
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
