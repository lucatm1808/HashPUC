"""risk_matrix.py: monta um slide de matriz de risco (probabilidade x impacto) a partir do spec.

Metade esquerda: grade 5x5 com os códigos dos riscos; metade direita: caixas por categoria com o texto de cada risco.
Usa o slide_builder para título, subtítulo, rodapé de fontes e posição (antes do slide de Fontes) e desenha o resto.

Spec (campos usados): slide, layout, titulo, subtitulo, fontes, categorias [{cod, nome}],
riscos [{cod, cat, prob 1-5, impacto 1-5, texto: runs}].

Uso:
    python tools/risk_matrix.py slides/10-.../spec.yaml [--deck deck/build/x.pptx] [--render]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import slide_builder  # noqa: E402
from text_fit import measure  # noqa: E402

AZUL = RGBColor(0x16, 0x3E, 0x64)
AZUL_MEDIO = RGBColor(0x2E, 0x5F, 0x8F)
AZUL_CLARO = RGBColor(0x6F, 0x95, 0xBD)
LARANJA = RGBColor(0xF7, 0x93, 0x1A)
CINZA_CEL = RGBColor(0xEE, 0xF2, 0xF7)
CINZA_TXT = RGBColor(0x59, 0x59, 0x59)
BRANCO = RGBColor(0xFF, 0xFF, 0xFF)
FONTE = "Trebuchet MS"

# geometria (polegadas)
GRADE_X, GRADE_Y, CEL, GAP = 1.30, 1.30, 0.93, 0.11
CAIXA_X, CAIXA_W, CAIXA_Y0, CAIXA_Y1 = 7.15, 5.85, 1.22, 7.05
TXT_PT, CAB_PT, CAB_H = 10.5, 12, 0.30


def _rect(slide, x, y, w, h, cor, linha=None, forma=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(forma, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = cor
    if linha is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = linha
        s.line.width = Pt(1)
    s.shadow.inherit = False
    return s


def _gradiente(shape, c1: RGBColor, c2: RGBColor, angulo=315):
    shape.fill.gradient()
    shape.fill.gradient_angle = angulo
    st = shape.fill.gradient_stops
    st[0].color.rgb, st[0].position = c1, 0.0
    st[1].color.rgb, st[1].position = c2, 1.0


def _texto(slide, x, y, w, h, runs, pt, cor=CINZA_TXT, negrito=False, alinh=PP_ALIGN.LEFT, ancora=MSO_ANCHOR.TOP, rot=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancora
    p = tf.paragraphs[0]
    p.alignment = alinh
    for rd in runs:
        r = p.add_run()
        r.text = rd["t"]
        r.font.size, r.font.name = Pt(pt), FONTE
        r.font.color.rgb = rd.get("cor", cor)
        r.font.bold = negrito or rd.get("enfase", False) or rd.get("negrito", False)
        if rd.get("italico"):
            r.font.italic = True
    if rot is not None:
        tb.rotation = rot
    return tb


def _linha(slide, x1, y1, x2, y2, cor=AZUL, seta=True):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = cor
    c.line.width = Pt(1.5)
    if seta:
        ln = c.line._get_or_add_ln()
        tail = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
        ln.append(tail)
    return c


def _cor_risco(prob, imp):
    s = prob * imp
    if s >= 12:
        return LARANJA, RGBColor(0xC4, 0x6E, 0x05)
    if s >= 8:
        return AZUL_MEDIO, AZUL
    return AZUL_CLARO, AZUL_MEDIO


def desenhar(slide, spec):
    # remove os placeholders de bloco (texto e título de gráfico) e o rodapé 118, que aqui não se usam
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx in (104, 105, 108, 109, 112, 113, 116, 117, 118):
            ph._element.getparent().remove(ph._element)
    # cobre os quadradinhos decorativos do layout (topo de cada bloco)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (0.55, 4.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)

    # ---- matriz (esquerda)
    lado = 5 * CEL + 4 * GAP
    ocupadas = {}
    for r in spec["riscos"]:
        ocupadas.setdefault((r["prob"], r["impacto"]), []).append(r)
    for linha in range(5):          # linha 0 = probabilidade 5 (topo)
        prob = 5 - linha
        for col in range(5):        # col 0 = impacto 1
            imp = col + 1
            x, y = GRADE_X + col * (CEL + GAP), GRADE_Y + linha * (CEL + GAP)
            rs = ocupadas.get((prob, imp))
            cel = _rect(slide, x, y, CEL, CEL, CINZA_CEL)
            if not rs:
                _gradiente(cel, RGBColor(0xF6, 0xF8, 0xFB), RGBColor(0xDD, 0xE6, 0xF1))
                continue
            c1, c2 = _cor_risco(prob, imp)
            _gradiente(cel, c1, c2)
            rot = "\n".join(r["cod"] for r in rs)
            pt = 20 if len(rs) == 1 else 16
            tf = cel.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            for k, cod in enumerate(rot.split("\n")):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.CENTER
                run = p.add_run()
                run.text = cod
                run.font.size, run.font.bold, run.font.name = Pt(pt), True, FONTE
                run.font.color.rgb = BRANCO
    # eixos
    ex, ey = GRADE_X - 0.14, GRADE_Y + lado + 0.12
    _linha(slide, ex, ey, ex, GRADE_Y - 0.12)
    _linha(slide, ex, ey, GRADE_X + lado + 0.12, ey)
    _texto(slide, ex - 0.32, GRADE_Y - 0.36, 0.7, 0.2, [{"t": "Alta"}], 11, AZUL)
    _texto(slide, ex - 0.55, ey + 0.04, 0.7, 0.2, [{"t": "Baixa"}], 11, AZUL)
    _texto(slide, GRADE_X + lado - 0.45, ey + 0.04, 0.6, 0.2, [{"t": "Alto"}], 11, AZUL, alinh=PP_ALIGN.RIGHT)
    _texto(slide, GRADE_X, ey + 0.06, lado, 0.22, [{"t": "Impacto"}], 12, AZUL, negrito=True, alinh=PP_ALIGN.CENTER)
    # rótulo vertical: caixa larga girada 270° centrada no eixo
    cy = GRADE_Y + lado / 2
    _texto(slide, ex - 0.32 - 1.0, cy - 0.11, 2.0, 0.22, [{"t": "Probabilidade"}], 12, AZUL, negrito=True,
           alinh=PP_ALIGN.CENTER, rot=270)

    # ---- caixas por categoria (direita)
    blocos = []
    for cat in spec["categorias"]:
        rs = [r for r in spec["riscos"] if r["cat"] == cat["cod"]]
        if not rs:
            continue
        alturas = []
        for r in rs:
            m = measure([{"t": x["t"], "b": bool(x.get("enfase") or x.get("negrito")), "i": bool(x.get("italico"))} for x in r["texto"]],
                        CAIXA_W - 0.30, TXT_PT)
            alturas.append(m["height_in"])
        blocos.append((cat, rs, alturas))
    gap_cx, pad, gap_r = 0.09, 0.07, 0.06
    total = sum(CAB_H + 2 * pad + sum(a) + gap_r * (len(a) - 1) for _, _, a in blocos) + gap_cx * (len(blocos) - 1)
    y = CAIXA_Y0 + max(0.0, (CAIXA_Y1 - CAIXA_Y0 - total) / 2)
    for cat, rs, alts in blocos:
        corpo = 2 * pad + sum(alts) + gap_r * (len(alts) - 1)
        caixa = _rect(slide, CAIXA_X, y, CAIXA_W, CAB_H + corpo, BRANCO, linha=AZUL)
        cab = _rect(slide, CAIXA_X, y, CAIXA_W, CAB_H, AZUL)
        _gradiente(cab, AZUL, AZUL_MEDIO, angulo=0)
        _texto(slide, CAIXA_X + 0.15, y, CAIXA_W - 0.3, CAB_H, [{"t": cat["nome"]}], CAB_PT, BRANCO, negrito=True,
               ancora=MSO_ANCHOR.MIDDLE)
        yy = y + CAB_H + pad
        for r, a in zip(rs, alts):
            runs = [dict(x, cor=AZUL) if x.get("enfase") else x for x in r["texto"]]
            _texto(slide, CAIXA_X + 0.15, yy, CAIXA_W - 0.30, a + 0.02, runs, TXT_PT)
            yy += a + gap_r
        y += CAB_H + corpo + gap_cx
    return {"altura_caixas": round(total, 2), "cabe": total <= CAIXA_Y1 - CAIXA_Y0}


def _ja_desenhado(slide) -> bool:
    """True se o slide já tem formas além dos placeholders (tabela, caixas, conectores): remontar duplicaria tudo."""
    return any(not sh.is_placeholder and not getattr(sh, "has_chart", False) for sh in slide.shapes)


def build(spec_path, deck=None, render_png=False):
    spec_path = Path(spec_path)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    rep = slide_builder.build(spec_path, deck)
    out = Path(rep["arquivo"])
    prs = Presentation(str(out))
    slide = prs.slides[spec["slide"] - 1]
    if _ja_desenhado(slide):
        out.unlink()
        raise SystemExit(f"slide {spec['slide']} já está desenhado neste deck; monte a partir de um deck com a vaga vazia (--deck)")
    info = desenhar(slide, spec)
    prs.save(str(out))
    print(f"matriz de risco: slide {spec['slide']}, {len(spec['riscos'])} riscos; caixas {info['altura_caixas']}\" "
          f"({'cabe' if info['cabe'] else 'NÃO CABE'}); deck {out.relative_to(ROOT)}")
    if render_png:
        from render import render
        files = render(out, spec_path.parent / "preview", slides=[spec["slide"]], quiet=True)
        print("png:", files[0].relative_to(ROOT))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--deck", default=None)
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args(argv)
    build(a.spec, a.deck, a.render)
    return 0


if __name__ == "__main__":
    sys.exit(main())
