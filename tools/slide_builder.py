"""slide_builder.py: aplica um spec.yaml em um slide do deck (gráficos, títulos, textos, rodapé), com a altura
dinâmica da seção 5.6 do plano. Nunca grava sobre o deck de entrada: a saída vai para deck/build/<nome>-<data-hora>.pptx.

Uso:
    python tools/slide_builder.py slides/03-casos-de-uso/spec.yaml [--deck deck/x.pptx] [--substituir] [--render]

--substituir: refaz blocos que já têm gráfico ou texto (por padrão, bloco preenchido não é tocado).
--render:     gera o PNG do slide em <pasta do spec>/preview/.

Como biblioteca:
    from slide_builder import build
    out = build("slides/03-casos-de-uso/spec.yaml", substituir=True, render_png=True)
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from chart_engine import add_chart, load_data  # noqa: E402
from pptx_map import latest_deck  # noqa: E402
from text_fit import block_height, measure, runs_from_shape  # noqa: E402

BUILD = ROOT / "deck" / "build"

# Geometria dos blocos (plano, seções 1.2 e 5.6), em polegadas.
BLOCOS = {
    # posicao: (idx texto, idx título do gráfico, x texto, largura texto, x gráfico, largura gráfico, y0, y_limite)
    "cima_esquerda":  (104, 105, 1.05, 5.94, 1.05, 5.94, 1.21, 4.12),
    "cima_direita":   (108, 109, 7.44, 5.72, 7.43, 5.72, 1.21, 4.12),
    "baixo_esquerda": (112, 113, 1.05, 6.01, 1.05, 6.00, 4.22, 7.10),
    "baixo_direita":  (116, 117, 7.43, 5.72, 7.43, 5.72, 4.22, 7.10),
    "baixo_largo":    (112, 113, 1.03, 12.28, 0.83, 12.32, 4.22, 7.10),
}
TITULO_H = 0.18
RESPIRO = 0.04
MAX_LINHAS = 3


def _ph(slide, idx: int):
    for sh in slide.placeholders:
        if sh.placeholder_format.idx == idx:
            return sh
    return None


def _set_runs(shape, runs: list[dict], size_pt: float | None = None):
    """Escreve runs no placeholder: enfase = negrito sublinhado; italico = itálico."""
    tf = shape.text_frame
    # limpa parágrafos extras e runs
    p0 = tf.paragraphs[0]
    for r in list(p0.runs):
        r._r.getparent().remove(r._r)
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    for rd in runs:
        r = p0.add_run()
        r.text = rd["t"]
        if rd.get("enfase"):
            r.font.bold = True
            r.font.underline = True
        if rd.get("italico"):
            r.font.italic = True
        if size_pt:
            r.font.size = Pt(size_pt)
    return shape


def _italic_runs(text: str) -> list[dict]:
    """Título com _trechos_ em itálico (termos estrangeiros) -> runs."""
    import re as _re
    out = []
    for part in _re.split(r"(_[^_]+_)", text):
        if not part:
            continue
        if part.startswith("_") and part.endswith("_") and len(part) > 2:
            out.append({"t": part[1:-1], "italico": True})
        else:
            out.append({"t": part})
    return out


def _fit_runs(runs: list[dict]) -> list[dict]:
    return [{"t": r["t"], "b": bool(r.get("enfase")), "i": bool(r.get("italico"))} for r in runs]


def _block_filled(slide, idx_texto: int, rect) -> bool:
    ph = _ph(slide, idx_texto)
    if ph is not None and ph.text_frame.text.strip():
        return True
    return any(_overlaps(sh, rect) for sh in slide.shapes if getattr(sh, "has_chart", False) and sh.has_chart)


def _overlaps(sh, rect) -> bool:
    x, y, w, h = rect
    sx, sy, sw, sh_ = (v / 914400 for v in (sh.left, sh.top, sh.width, sh.height))
    return not (sx + sw <= x or sx >= x + w or sy + sh_ <= y or sy >= y + h)


def _clear_block(slide, rect):
    """Remove gráficos e formas soltas (anotações) dentro do retângulo do bloco."""
    for sh in list(slide.shapes):
        if sh.is_placeholder:
            continue
        if _overlaps(sh, rect):
            sh._element.getparent().remove(sh._element)


def _titulo(slide) -> str:
    return next((sh.text_frame.text for sh in slide.placeholders if sh.placeholder_format.idx == 100), "")


def _replace_with_layout(prs, index: int, layout):
    """Cria um slide novo com `layout`, coloca-o na posição `index` e remove o slide antigo."""
    new = prs.slides.add_slide(layout)
    lst = prs.slides._sldIdLst
    ids = list(lst)
    new_id, old_id = ids[-1], ids[index]
    lst.remove(new_id)
    lst.insert(index, new_id)
    rid = old_id.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    lst.remove(old_id)
    prs.part.drop_rel(rid)
    return prs.slides[index]


def build(spec_path: str | Path, deck: str | Path | None = None, substituir: bool = False, render_png: bool = False,
          out: str | Path | None = None) -> dict:
    spec_path = Path(spec_path)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    src = Path(deck) if deck else latest_deck()
    prs = Presentation(str(src))
    n = spec["slide"]
    report_layout = None
    # o slide de Fontes fica sempre no fim: slides novos entram antes dele (n conta só os slides de conteúdo)
    lst_ids = prs.slides._sldIdLst
    pos_fontes = next((i for i, sl in enumerate(prs.slides) if _titulo(sl).strip().lower() == "fontes"), None)
    n_conteudo = pos_fontes if pos_fontes is not None else len(prs.slides)
    if n <= n_conteudo:
        slide = prs.slides[n - 1]
        want = spec.get("layout")
        if want and slide.slide_layout.name != want:
            # o spec pede outro layout (ex. 3 blocos com o de baixo largo): troca o slide por um novo nesse layout,
            # na mesma posição. Só com --substituir, porque apaga o conteúdo do slide antigo.
            if not substituir:
                raise SystemExit(f"slide {n} está no layout '{slide.slide_layout.name}' e o spec pede '{want}': use --substituir")
            slide = _replace_with_layout(prs, n - 1, next(l for l in prs.slide_layouts if l.name == want))
            report_layout = want
    else:
        layout = next(l for l in prs.slide_layouts if l.name == spec.get("layout", "1_Quatro graficos"))
        while n_conteudo < n:
            prs.slides.add_slide(layout)
            if pos_fontes is not None:
                novo = list(lst_ids)[-1]
                lst_ids.remove(novo)
                lst_ids.insert(n_conteudo, novo)
            n_conteudo += 1
        slide = prs.slides[n - 1]
    report = {"slide": n, "blocos": [], "avisos": []}

    if spec.get("titulo"):
        _set_runs(_ph(slide, 100), _italic_runs(spec["titulo"]))
    if spec.get("subtitulo"):
        ph_sub = _ph(slide, 101)
        _set_runs(ph_sub, _italic_runs(spec["subtitulo"]))
        # o subtítulo usa a largura até a curva do canto (11,35"), como no slide 3 original
        # (definir só left/width cria um xfrm com top e altura zerados: informar os quatro valores)
        ph_sub.left, ph_sub.top, ph_sub.width, ph_sub.height = Inches(0.72), Inches(0.60), Inches(11.35), Inches(0.31)
        if measure(_fit_runs(_italic_runs(spec["subtitulo"])), 11.35, 17)["lines"] > 1:
            report_avisos_sub = True
        else:
            report_avisos_sub = False
    else:
        report_avisos_sub = False
    if report_avisos_sub:
        report["avisos"].append("subtítulo com mais de uma linha")

    for b in spec.get("blocos", []):
        pos = b["posicao"]
        if pos == "baixo_esquerda" and spec.get("layout") == "Quatro graficos":
            pos = "baixo_largo"
        idx_t, idx_g, xt, wt, xg, wg, y0, ylim = BLOCOS[pos]
        rect = (min(xt, xg), y0, max(wt, wg), ylim - y0)
        if _block_filled(slide, idx_t, rect) and not substituir:
            report["avisos"].append(f"bloco {b['id']} ({pos}) já preenchido; não tocado (use --substituir)")
            continue
        _clear_block(slide, rect)
        # texto: mede linhas e define a altura
        runs = (b.get("texto") or {}).get("runs") or []
        n_lines = 0
        if runs:
            m = measure(_fit_runs(runs), wt, 12)
            n_lines = m["lines"]
            max_b = int((b.get("texto") or {}).get("max_linhas", MAX_LINHAS))   # exceção aprovada pelo Rodrigo
            if n_lines > max_b:
                report["avisos"].append(f"bloco {b['id']}: texto com {n_lines} linhas (máximo {max_b})")
        h_text = block_height(max(n_lines, 1), 12)
        ph_t = _ph(slide, idx_t)
        if ph_t is not None:
            ph_t.left, ph_t.top, ph_t.width, ph_t.height = Inches(xt), Inches(y0), Inches(wt), Inches(h_text)
            if runs:
                _set_runs(ph_t, runs)
        # título do gráfico
        y_tit = y0 + h_text + RESPIRO
        ph_g = _ph(slide, idx_g)
        if ph_g is not None:
            ph_g.left, ph_g.top, ph_g.width, ph_g.height = Inches(xt), Inches(y_tit), Inches(wt), Inches(TITULO_H)
            if b.get("titulo_grafico"):
                _set_runs(ph_g, _italic_runs(b["titulo_grafico"]))
        # gráfico
        y_ch = y_tit + TITULO_H + RESPIRO
        h_ch = ylim - y_ch
        if b.get("arquetipo") and b.get("dados", {}).get("arquivo_limpo"):
            df = load_data(spec_path.parent / b["dados"]["arquivo_limpo"])
            add_chart(slide, b, df, xg, y_ch, wg, h_ch, name=f"grafico_{b['id']}")
        report["blocos"].append({"id": b["id"], "posicao": pos, "linhas": n_lines, "texto_h": h_text,
                                 "titulo_y": round(y_tit, 2), "grafico_y": round(y_ch, 2), "grafico_h": round(h_ch, 2)})

    # rodapé de fontes
    if spec.get("fontes"):
        nomes = ", ".join(f["nome"] for f in spec["fontes"])
        datas = sorted({f.get("data_consulta") for f in spec["fontes"] if f.get("data_consulta")})
        d = dt.date.fromisoformat(str(datas[-1])).strftime("%d/%m/%Y") if datas else ""
        ph = _ph(slide, 119)
        if ph is not None:
            texto = f"Fontes: {nomes}" + (f" (consulta em {d})" if d else "")
            _set_runs(ph, [{"t": texto}])
            # uma linha só: alarga o placeholder para a esquerda mantendo a borda direita (11,28")
            right = 7.50 + 3.78
            m = measure([{"t": texto}], 20.0, 8)
            largura_pt = sum(__import__("text_fit")._width_pt(ln, "Trebuchet MS", False, False, 8) for ln in m["line_texts"])
            w = min(max(3.78, largura_pt / 72 + 0.15), right - 0.73)
            ph.left, ph.top, ph.width, ph.height = Inches(right - w), Inches(7.29), Inches(w), Inches(0.15)
            if measure([{"t": texto}], w, 8)["lines"] > 1:
                report["avisos"].append("rodapé de fontes com mais de uma linha; encurte os nomes")

    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = Path(out) if out else BUILD / f"{src.stem.split('-20')[0]}-{stamp}.pptx"
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    report["arquivo"] = str(out)
    if render_png:
        from render import render
        prev = spec_path.parent / "preview"
        files = render(out, prev, slides=[n], quiet=True)
        report["png"] = str(files[0])
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--deck", default=None)
    ap.add_argument("--substituir", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    r = build(a.spec, a.deck, a.substituir, a.render, a.out)
    for b in r["blocos"]:
        print(f"bloco {b['id']} {b['posicao']}: {b['linhas']} linha(s), texto h={b['texto_h']}, título y={b['titulo_y']}, gráfico y={b['grafico_y']} h={b['grafico_h']}")
    for w in r["avisos"]:
        print("AVISO:", w)
    print("gravado:", r["arquivo"])
    if r.get("png"):
        print("png:", r["png"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
