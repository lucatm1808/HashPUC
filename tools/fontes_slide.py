"""fontes_slide.py: gera (ou refaz) o slide de fontes no fim do deck, a partir de fontes.yaml.

Para slides sem registro em fontes.yaml, usa o rodapé de fontes do próprio slide e marca "(sem data de consulta)"
quando ele não traz data. Grava uma versão nova em deck/build/.

Uso:
    python tools/fontes_slide.py [--deck deck/build/x.pptx] [--render]
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from pptx_map import latest_deck  # noqa: E402
from slide_builder import _ph, _replace_with_layout, _set_runs  # noqa: E402
from text_fit import measure  # noqa: E402

BUILD = ROOT / "deck" / "build"


def _br(d: str) -> str:
    try:
        return dt.date.fromisoformat(str(d)).strftime("%d/%m/%Y")
    except ValueError:
        return str(d)


def linhas_por_slide(prs, fontes: dict) -> list[tuple[str, list[str]]]:
    out = []
    for n, slide in enumerate(prs.slides, start=1):
        titulo = next((s.text_frame.text for s in slide.placeholders if s.placeholder_format.idx == 100), "").replace("\n", " ").strip()
        if titulo.lower() == "fontes" or "graficos" not in slide.slide_layout.name.lower():
            continue
        if not titulo:                      # vaga reservada ainda vazia (ex.: slide 8, a tese): não entra nas fontes
            continue
        reg = (fontes or {}).get(f"slide_{n:02d}")
        itens = []
        if reg:
            vistos = {}
            for f in reg.get("fontes", []):
                nome = f["nome"]
                data = _br(f.get("data_consulta", ""))
                vistos.setdefault(nome, data)
            itens = [f"{nome} (consulta em {data})" for nome, data in vistos.items()]
        else:
            rod = next((s.text_frame.text for s in slide.placeholders if s.placeholder_format.idx == 119), "").strip()
            rod = re.sub(r"^Fontes:\s*", "", rod).strip(" ,")
            if rod:
                m = re.search(r"\(consulta em ([0-9/]+)\)", rod)
                nomes = re.sub(r"\(consulta em [0-9/]+\)", "", rod).strip(" ,")
                data = m.group(1) if m else None
                itens = [f"{x.strip()} " + (f"(consulta em {data})" if data else "(sem data de consulta)")
                         for x in nomes.split(",") if x.strip()]
            else:
                itens = ["fontes a completar"]
        out.append((f"Slide {n} · {titulo}", itens))
    return out


# nomes da mesma fonte escritos de jeitos diferentes nos specs -> um nome só; "A e B" vira duas fontes
NOMES = {"DefiLlama (via LlamaAI)": ["LlamaAI (DefiLlama)"], "blockchain.com": ["Blockchain.com"],
         "FMI": ["FMI (WEO e IRFCL)"], "FMI (IRFCL)": ["FMI (WEO e IRFCL)"], "FMI (WEO)": ["FMI (WEO e IRFCL)"],
         "SEC (litigation releases)": ["SEC"], "Strategy": ["Strategy (8-K e 10-Q)"],
         "Citi e Standard Chartered": ["Citi", "Standard Chartered"], "ESMA (MiCA)": ["ESMA"],
         "McKinsey e Artemis": ["McKinsey (Global Payments Report 2025)", "Artemis"],
         "OCC e ESMA (via imprensa)": ["OCC (via imprensa)", "ESMA"]}


def _faixas(ns: list[int]) -> str:
    ns = sorted(set(ns))
    partes, i = [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        partes += [str(ns[i])] if j == i else ([str(ns[i]), str(ns[j])] if j == i + 1 else [f"{ns[i]} a {ns[j]}"])
        i = j + 1
    txt = ", ".join(partes[:-1]) + (" e " if len(partes) > 1 else "") + partes[-1]
    return ("slide " if len(ns) == 1 else "slides ") + txt


def linhas_por_fonte(prs, fontes: dict) -> list[tuple[str, str]]:
    """Agrupa por fonte: [(nome, 'slides 3 a 14 · consulta de 08/11 a 18/11/2026')], fontes mais usadas primeiro."""
    reg = {}
    for cab, itens in linhas_por_slide(prs, fontes):
        n = int(re.match(r"Slide (\d+)", cab).group(1))
        for it in itens:
            m = re.match(r"(.*?) \((?:consulta em ([0-9/]+)|sem data de consulta)\)$", it)
            nome, data = (m.group(1), m.group(2)) if m else (it, None)
            for nm in NOMES.get(nome.strip(), [nome.strip()]):
                r = reg.setdefault(nm, {"slides": set(), "datas": set()})
                r["slides"].add(n)
                if data:
                    r["datas"].add(dt.datetime.strptime(data, "%d/%m/%Y").date())
    out = []
    for nome, r in sorted(reg.items(), key=lambda kv: (-len(kv[1]["slides"]), min(kv[1]["slides"]), kv[0].lower())):
        ds = sorted(r["datas"])
        if not ds:
            data = "sem data de consulta"
        elif ds[0] == ds[-1]:
            data = "consulta em " + ds[0].strftime("%d/%m/%Y")
        else:
            data = f"consulta de {ds[0].strftime('%d/%m')} a {ds[-1].strftime('%d/%m/%Y')}"
        out.append((nome, f"{_faixas(r['slides'])} · {data}"))
    return out


def build(deck: Path | None = None, render_png: bool = False) -> Path:
    src = Path(deck) if deck else latest_deck()
    prs = Presentation(str(src))
    fontes = yaml.safe_load((ROOT / "fontes.yaml").read_text(encoding="utf-8")) if (ROOT / "fontes.yaml").exists() else {}
    entradas = linhas_por_fonte(prs, fontes)
    grupos = linhas_por_slide(prs, fontes)
    # remove um slide de fontes anterior
    lst = prs.slides._sldIdLst
    for i, slide in reversed(list(enumerate(prs.slides))):
        t = next((s.text_frame.text for s in slide.placeholders if s.placeholder_format.idx == 100), "")
        if t.strip().lower() == "fontes":
            sid = list(lst)[i]
            rid = sid.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            lst.remove(sid)
            prs.part.drop_rel(rid)
    layout = next(l for l in prs.slide_layouts if l.name == "1_Quatro graficos")
    slide = prs.slides.add_slide(layout)
    _set_runs(_ph(slide, 100), [{"t": "Fontes"}])
    sub = _ph(slide, 101)
    _set_runs(sub, [{"t": "Todos os dados do deck, por fonte, com os slides e a data de consulta"}])
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx not in (100, 101):
            ph._element.getparent().remove(ph._element)
    # duas colunas equilibradas (os quadradinhos de cima do layout marcam o topo de cada coluna), 10 pt;
    # cai para 9 ou 8 pt se não couber
    col_w, top, alt_max = 5.85, 1.25, 5.75
    for tam in (10, 9, 8):
        lh = 1.2 * tam / 72
        blocos = [(nome, det, (measure([{"t": nome, "b": True}, {"t": " · " + det}], col_w, tam)["lines"] + 0.25) * lh)
                  for nome, det in entradas]
        total = sum(b[2] for b in blocos)
        cols, usado = [[], []], 0.0
        for b in blocos:
            k = 0 if (usado + b[2] / 2 <= total / 2 or not cols[0]) else 1
            cols[k].append(b)
            if k == 0:
                usado += b[2]
        if max(sum(b[2] for b in c) for c in cols) <= alt_max:
            break
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.dml.color import RGBColor
    for x, y in ((0.67, 4.18), (7.06, 4.18)):
        r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.32), Inches(0.30))
        r.fill.solid()
        r.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        r.line.fill.background()
        r.shadow.inherit = False
        r.name = "cobre marcador do layout"
    for k, col in enumerate(cols):
        if not col:
            continue
        tb = slide.shapes.add_textbox(Inches(1.05 + k * 6.39), Inches(top), Inches(col_w), Inches(alt_max))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, (nome, det, _) in enumerate(col):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_before = Pt(0 if i == 0 else tam * 0.25)
            r = p.add_run()
            r.text = nome
            r.font.size, r.font.bold = Pt(tam), True
            r2 = p.add_run()
            r2.text = " · " + det
            r2.font.size = Pt(tam)
        tb.name = f"Fontes coluna {k + 1}"
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = BUILD / f"Layout-Padrao-Hashathon-{stamp}.pptx"
    prs.save(str(out))
    print(f"slide de fontes: {len(entradas)} fontes de {len(grupos)} slides, {tam} pt; deck {out.relative_to(ROOT)} ({len(prs.slides)} slides)")
    if render_png:
        from render import render
        files = render(out, BUILD / "preview" / out.stem, slides=[len(prs.slides)], quiet=True)
        print("png:", files[0].relative_to(ROOT))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--deck", default=None)
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args(argv)
    build(a.deck, a.render)
    return 0


if __name__ == "__main__":
    sys.exit(main())
