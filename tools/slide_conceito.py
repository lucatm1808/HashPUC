"""slide_conceito.py: slide conceitual com fluxograma (em cima, à esquerda), um gráfico com texto (embaixo, à esquerda)
e uma tabela comparativa nativa (metade direita).

Usa o slide_builder para título, subtítulo, rodapé de fontes, o bloco de gráfico (posição baixo_esquerda) e a posição
antes do slide de Fontes; depois desenha o fluxograma e a tabela a partir do spec.

Spec: fluxo {origem {titulo, texto}, causa, ramos [{titulo, texto, cor: laranja|azul}]};
tabela {cabecalho [3], linhas [[atributo, col1, col2], ...]}; blocos [um bloco em baixo_esquerda].

Uso:
    python tools/slide_conceito.py slides/10-.../spec.yaml [--deck deck/build/x.pptx] [--render]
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
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import slide_builder  # noqa: E402
from risk_matrix import AZUL, AZUL_MEDIO, BRANCO, CINZA_TXT, FONTE, LARANJA, _gradiente, _rect, _texto  # noqa: E402

CINZA_LINHA = RGBColor(0xF2, 0xF5, 0xF9)
LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)


def _seta(slide, x1, y1, x2, y2, cor=AZUL):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = cor
    c.line.width = Pt(2)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def _caixa(slide, x, y, w, h, titulo, texto, c1, c2):
    cx = _rect(slide, x, y, w, h, c1, forma=MSO_SHAPE.ROUNDED_RECTANGLE)
    cx.adjustments[0] = 0.12
    _gradiente(cx, c1, c2, angulo=0)
    tf = cx.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.10)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = titulo
    r.font.size, r.font.bold, r.font.name = Pt(13), True, FONTE
    r.font.color.rgb = BRANCO
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    for parte in slide_builder._italic_runs(texto):   # _termo_ estrangeiro em itálico
        r2 = p2.add_run()
        r2.text = parte["t"]
        r2.font.size, r2.font.name = Pt(10.5), FONTE
        r2.font.italic = bool(parte.get("italico"))
        r2.font.color.rgb = BRANCO
    return cx


def desenhar(slide, spec):
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx in (104, 105, 108, 109, 116, 117, 118):
            ph._element.getparent().remove(ph._element)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)

    # ---- fluxograma (em cima, à esquerda)
    f = spec["fluxo"]
    ox, oy, ow, oh = 1.05, 1.62, 2.05, 1.05
    _caixa(slide, ox, oy, ow, oh, f["origem"]["titulo"], f["origem"]["texto"], AZUL, AZUL_MEDIO)
    _texto(slide, ox, oy + oh + 0.10, ow, 0.45, [{"t": f["causa"]}], 10, CINZA_TXT, alinh=PP_ALIGN.CENTER)
    rx, rw, rh = 3.85, 2.95, 1.0
    ys = (1.18, 2.48)
    for (ramo, ry) in zip(f["ramos"], ys):
        c1, c2 = (LARANJA, LARANJA_ESC) if ramo.get("cor") == "laranja" else (AZUL_MEDIO, AZUL)
        _caixa(slide, rx, ry, rw, rh, ramo["titulo"], ramo["texto"], c1, c2)
        _seta(slide, ox + ow + 0.05, oy + oh / 2, rx - 0.05, ry + rh / 2, AZUL)

    # ---- tabela (metade direita)
    t = spec["tabela"]
    linhas = [t["cabecalho"]] + t["linhas"]
    x, y, w = 7.15, 1.18, 5.85
    larg = (1.45, 2.20, 2.20)
    shp = slide.shapes.add_table(len(linhas), 3, Inches(x), Inches(y), Inches(w), Inches(5.85))
    tbl = shp.table
    tblpr = tbl._tbl.tblPr
    for attr in ("bandRow", "firstRow"):
        tblpr.set(attr, "0")
    for j, lw in enumerate(larg):
        tbl.columns[j].width = Inches(lw)
    for i, linha in enumerate(linhas):
        tbl.rows[i].height = Inches(0.36 if i == 0 else (5.30 / (len(linhas) - 1)))
        for j, txt in enumerate(linha):
            cel = tbl.cell(i, j)
            cel.margin_left = cel.margin_right = Inches(0.06)
            cel.margin_top = cel.margin_bottom = Inches(0.03)
            cel.vertical_anchor = MSO_ANCHOR.MIDDLE
            cab = t["cabecalho"]
            if i == 0:
                cor = BRANCO if j == 0 else (LARANJA if cab[j].lower().startswith("bitcoin") else AZUL)
            else:
                cor = CINZA_LINHA if i % 2 == 0 else BRANCO
            cel.fill.solid()
            cel.fill.fore_color.rgb = cor
            tf = cel.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            # célula com nota: [nota, justificativa] -> "Nota" em negrito colorido + quebra + justificativa
            partes = txt if isinstance(txt, list) else [None, txt]
            nota, corpo = partes[0], partes[1]
            if i > 0 and j > 0 and nota:
                rn = p.add_run()
                rn.text = nota
                rn.font.name, rn.font.size, rn.font.bold = FONTE, Pt(11), True
                rn.font.color.rgb = LARANJA_ESC if cab[j].lower().startswith("bitcoin") else AZUL
                p = tf.add_paragraph()
                p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = corpo
            r.font.name = FONTE
            if i == 0:
                r.font.size, r.font.bold = Pt(13), True
                r.font.color.rgb = BRANCO
            elif j == 0:
                r.font.size, r.font.bold = Pt(10), True
                r.font.color.rgb = AZUL
            else:
                r.font.size = Pt(9)
                r.font.color.rgb = CINZA_TXT
    return {"linhas_tabela": len(linhas)}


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
    print(f"slide conceitual {spec['slide']}: fluxograma, tabela ({info['linhas_tabela']} linhas) e {len(spec['blocos'])} gráfico; "
          f"deck {out.relative_to(ROOT)}; avisos: {rep.get('avisos')}")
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
