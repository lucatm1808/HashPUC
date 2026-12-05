"""slide_tese.py: slide da tese (frase em destaque, colunas por pilar e tabela nativa de sinais).

Usa o slide_builder para título, subtítulo, rodapé de fontes e posição; depois desenha:
- tese: runs da frase da tese (caixa larga no topo, faixa laranja à esquerda);
- colunas: [{titulo, cor: laranja|azul|azul_medio, itens: [{rotulo, runs}]}] (2 ou 3 colunas lado a lado);
- sinais: {cabecalho: [...], linhas: [[...], ...]} (tabela nativa embaixo).

Uso:
    python tools/slide_tese.py slides/08-tese/spec.yaml [--deck deck/build/x.pptx] [--render]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import slide_builder  # noqa: E402
from risk_matrix import AZUL, AZUL_MEDIO, BRANCO, CINZA_TXT, FONTE, LARANJA, _gradiente, _rect  # noqa: E402
from text_fit import measure  # noqa: E402

LARANJA_ESC = RGBColor(0xC4, 0x6E, 0x05)
CINZA_LINHA = RGBColor(0xF2, 0xF5, 0xF9)
CORES = {"laranja": (LARANJA, LARANJA_ESC), "azul": (AZUL, AZUL_MEDIO), "azul_medio": (AZUL_MEDIO, RGBColor(0x4A, 0x7A, 0xA8))}

X0, X1 = 1.05, 13.0
TESE_Y, TESE_H = 1.22, 1.02
COL_Y, COL_H, COL_GAP, COL_CAB = 2.42, 2.12, 0.18, 0.34
TAB_Y, TAB_CAB, TAB_LIN = 4.74, 0.32, 0.43


def _runs(p, runs, pt, cor, negrito=False):
    for rd in runs:
        r = p.add_run()
        r.text = rd["t"]
        r.font.name, r.font.size = FONTE, Pt(pt)
        r.font.bold = negrito or bool(rd.get("enfase") or rd.get("negrito"))
        r.font.italic = bool(rd.get("italico"))
        r.font.color.rgb = rd.get("cor", cor)


def _texto_runs(texto):
    """Aceita runs (lista de dicts) ou string com _itálico_."""
    return texto if isinstance(texto, list) else slide_builder._italic_runs(texto)


def desenhar(slide, spec):
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx in (104, 105, 108, 109, 112, 113, 116, 117, 118):
            ph._element.getparent().remove(ph._element)
    for x, y in ((0.55, 1.08), (6.95, 1.08), (0.55, 4.08), (6.95, 4.08)):
        _rect(slide, x, y, 0.55, 0.50, BRANCO)
    largura = X1 - X0
    avisos = []

    # ---- tese
    _rect(slide, X0, TESE_Y, largura, TESE_H, CINZA_LINHA)
    _rect(slide, X0, TESE_Y, 0.10, TESE_H, LARANJA)
    tb = slide.shapes.add_textbox(Inches(X0 + 0.28), Inches(TESE_Y), Inches(largura - 0.45), Inches(TESE_H))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    runs = [dict(r) for r in _texto_runs(spec["tese"])]
    _runs(tf.paragraphs[0], [dict(r, cor=LARANJA_ESC) if r.get("enfase") else r for r in runs], spec.get("tese_pt", 15), AZUL)
    m = measure([{"t": r["t"], "b": bool(r.get("enfase")), "i": bool(r.get("italico"))} for r in runs], largura - 0.45, spec.get("tese_pt", 15))
    if m["height_in"] > TESE_H:
        avisos.append(f"tese com {m['lines']} linhas não cabe na caixa")

    # ---- colunas
    cols = spec["colunas"]
    cw = (largura - COL_GAP * (len(cols) - 1)) / len(cols)
    for k, c in enumerate(cols):
        x = X0 + k * (cw + COL_GAP)
        c1, c2 = CORES[c.get("cor", "azul")]
        _rect(slide, x, COL_Y, cw, COL_H, BRANCO, linha=c1)
        cab = _rect(slide, x, COL_Y, cw, COL_CAB, c1)
        _gradiente(cab, c1, c2, angulo=0)
        t = cab.text_frame
        t.margin_left = Inches(0.12)
        t.vertical_anchor = MSO_ANCHOR.MIDDLE
        t.paragraphs[0].alignment = PP_ALIGN.LEFT
        _runs(t.paragraphs[0], _texto_runs(c["titulo"]), 12, BRANCO, negrito=True)
        tb = slide.shapes.add_textbox(Inches(x + 0.12), Inches(COL_Y + COL_CAB + 0.07), Inches(cw - 0.24), Inches(COL_H - COL_CAB - 0.1))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        altura = 0.0
        for i, it in enumerate(c["itens"]):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(4)
            rr = [{"t": it["rotulo"] + ": ", "enfase": True, "cor": c1 if c.get("cor") != "laranja" else LARANJA_ESC}] + list(_texto_runs(it["runs"]))
            _runs(p, rr, 10.5, CINZA_TXT)
            altura += measure([{"t": r["t"], "b": bool(r.get("enfase") or r.get("negrito")), "i": bool(r.get("italico"))} for r in rr],
                              cw - 0.24, 10.5)["height_in"] + 4 / 72
        if altura > COL_H - COL_CAB - 0.1:
            avisos.append(f"coluna {k + 1}: texto de {altura:.2f}\" não cabe em {COL_H - COL_CAB - 0.1:.2f}\"")

    # ---- tabela de sinais
    s = spec["sinais"]
    linhas = [s["cabecalho"]] + s["linhas"]
    larg = s.get("larguras") or [largura / len(s["cabecalho"])] * len(s["cabecalho"])
    shp = slide.shapes.add_table(len(linhas), len(s["cabecalho"]), Inches(X0), Inches(TAB_Y), Inches(largura),
                                 Inches(TAB_CAB + TAB_LIN * (len(linhas) - 1)))
    tbl = shp.table
    for attr in ("bandRow", "firstRow"):
        tbl._tbl.tblPr.set(attr, "0")
    for j, lw in enumerate(larg):
        tbl.columns[j].width = Inches(lw)
    for i, linha in enumerate(linhas):
        tbl.rows[i].height = Inches(TAB_CAB if i == 0 else TAB_LIN)
        for j, txt in enumerate(linha):
            cel = tbl.cell(i, j)
            cel.margin_left = cel.margin_right = Inches(0.08)
            cel.margin_top = cel.margin_bottom = Inches(0.02)
            cel.vertical_anchor = MSO_ANCHOR.MIDDLE
            cel.fill.solid()
            cel.fill.fore_color.rgb = AZUL if i == 0 else (CINZA_LINHA if i % 2 == 0 else BRANCO)
            p = cel.text_frame.paragraphs[0]
            cel.text_frame.word_wrap = True
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            if i == 0:
                _runs(p, _texto_runs(txt), 11, BRANCO, negrito=True)
            elif j == 0:
                _runs(p, _texto_runs(txt), 10, AZUL, negrito=True)
            else:
                cor = LARANJA_ESC if (j == 1) else CINZA_TXT
                _runs(p, _texto_runs(txt), 10, cor, negrito=(j == 1))
    return {"avisos": avisos}


def _ja_desenhado(slide) -> bool:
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
    print(f"slide da tese {spec['slide']}: {len(spec['colunas'])} colunas, {len(spec['sinais']['linhas'])} sinais; "
          f"deck {out.relative_to(ROOT)}; avisos: {info['avisos'] + list(rep.get('avisos') or [])}")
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
