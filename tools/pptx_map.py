"""pptx_map.py: lê o deck e devolve o mapa de layouts, placeholders e gráficos.

Uso:
    python tools/pptx_map.py [deck.pptx] [--json saida.json] [--slide N] [--layouts]

Sem argumento, usa o .pptx mais recente em deck/build/ ou, se não houver, deck/Layout-Padrao-Hashathon.pptx.
Posições em polegadas, arredondadas em 2 casas. Placeholders sem xfrm próprio herdam a posição do layout.

Como biblioteca:
    from pptx_map import load_deck, deck_map, latest_deck
    m = deck_map(load_deck())           # dict serializável
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.util import Emu

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "deck" / "Layout-Padrao-Hashathon.pptx"
BUILD = ROOT / "deck" / "build"

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}

# Papel de cada idx nos layouts de conteúdo (plano, seção 1.2).
ROLE_BY_IDX = {
    100: "titulo_slide", 101: "subtitulo",
    104: "texto_bloco_1", 105: "titulo_grafico_1",
    108: "texto_bloco_2", 109: "titulo_grafico_2",
    112: "texto_bloco_3", 113: "titulo_grafico_3",
    116: "texto_bloco_4", 117: "titulo_grafico_4",
    118: "rodape_esquerdo", 119: "fontes",
}


def inch(v: int | None) -> float | None:
    return None if v is None else round(Emu(v).inches, 2)


def latest_deck() -> Path:
    """O .pptx mais recente em deck/build/, senão o original."""
    cands = sorted(BUILD.glob("*.pptx"), key=lambda p: p.stat().st_mtime) if BUILD.exists() else []
    return cands[-1] if cands else ORIGINAL


def load_deck(path: str | Path | None = None):
    return Presentation(str(path or latest_deck()))


# ---------- texto ----------

def _runs(shape) -> list[dict]:
    """Runs de texto com ênfase (negrito+sublinhado), itálico e tamanho."""
    out = []
    if not shape.has_text_frame:
        return out
    for p_i, p in enumerate(shape.text_frame.paragraphs):
        for r in p.runs:
            f = r.font
            out.append({
                "p": p_i, "t": r.text,
                "b": bool(f.bold), "i": bool(f.italic),
                "u": f.underline is not None and f.underline is not False,
                "size_pt": f.size.pt if f.size else None,
            })
    return out


def _font_info(shape) -> dict:
    """Tamanho e fonte efetivos do primeiro run (ou do endParaRPr), quando declarados no slide."""
    info = {"size_pt": None, "font": None}
    if not shape.has_text_frame:
        return info
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if r.font.size:
                info["size_pt"] = r.font.size.pt
            if r.font.name:
                info["font"] = r.font.name
            if info["size_pt"]:
                return info
    return info


def _body_pr(shape) -> dict:
    """Insets, autofit e wrap do bodyPr (do próprio shape; None se herdado)."""
    if not shape.has_text_frame:
        return {}
    bp = shape.text_frame._txBody.find("a:bodyPr", NS)
    if bp is None:
        return {}
    d = {}
    for k in ("lIns", "tIns", "rIns", "bIns"):
        if bp.get(k) is not None:
            d[k] = inch(int(bp.get(k)))
    if bp.get("wrap"):
        d["wrap"] = bp.get("wrap")
    if bp.get("anchor"):
        d["anchor"] = bp.get("anchor")
    for tag in ("normAutofit", "spAutoFit", "noAutofit"):
        el = bp.find(f"a:{tag}", NS)
        if el is not None:
            d["autofit"] = tag
            if el.get("fontScale"):
                d["fontScale"] = int(el.get("fontScale")) / 1000
            if el.get("lnSpcReduction"):
                d["lnSpcReduction"] = int(el.get("lnSpcReduction")) / 1000
    return d


# ---------- gráficos ----------

def _chart_info(shape, prs) -> dict:
    gf = shape._element
    cref = gf.find(".//c:chart", NS)
    rid = cref.get(f"{{{NS['r']}}}id") if cref is not None else None
    part = shape.part.related_part(rid) if rid else None
    d = {"part": part.partname if part else None, "types": [], "n_series": 0,
         "external_data": None, "embedded_workbook": None, "has_title": None, "axes": []}
    if part is None:
        return d
    root = etree.fromstring(part.blob)
    plot = root.find(".//c:plotArea", NS)
    if plot is not None:
        for child in plot:
            tag = etree.QName(child).localname
            if tag.endswith("Chart"):
                n = len(child.findall("c:ser", NS))
                d["types"].append({"type": tag, "series": n})
                d["n_series"] += n
            elif tag in ("valAx", "catAx", "dateAx", "serAx"):
                ax = {"type": tag, "id": child.findtext("c:axId", namespaces=NS)}
                pos = child.find("c:axPos", NS)
                ax["pos"] = pos.get("val") if pos is not None else None
                nf = child.find("c:numFmt", NS)
                ax["numFmt"] = nf.get("formatCode") if nf is not None else None
                dele = child.find("c:delete", NS)
                ax["deleted"] = dele is not None and dele.get("val") == "1"
                d["axes"].append(ax)
    ext = root.find(".//c:externalData", NS)
    if ext is not None:
        ext_rid = ext.get(f"{{{NS['r']}}}id")
        try:
            rel = part.rels[ext_rid]
            d["external_data"] = rel.target_ref if rel.is_external else str(rel.target_part.partname)
            d["embedded_workbook"] = not rel.is_external
        except KeyError:
            d["external_data"] = ext_rid
    title = root.find("c:chart/c:title", NS)
    autodel = root.find("c:chart/c:autoTitleDeleted", NS)
    d["has_title"] = title is not None and not (autodel is not None and autodel.get("val") == "1" and title is None)
    return d


# ---------- shapes ----------

def _shape_entry(shape, prs, with_runs: bool) -> dict:
    e = {
        "name": shape.name, "shape_id": shape.shape_id,
        "x": inch(shape.left), "y": inch(shape.top), "w": inch(shape.width), "h": inch(shape.height),
    }
    if shape.is_placeholder:
        pf = shape.placeholder_format
        e["kind"] = "placeholder"
        e["idx"] = pf.idx
        e["ph_type"] = str(pf.type).split(".")[-1].split(" ")[0] if pf.type is not None else None
        e["role"] = ROLE_BY_IDX.get(pf.idx)
        # posição própria no slide ou herdada do layout?
        e["own_xfrm"] = shape._element.find(".//a:xfrm", NS) is not None
    elif shape.has_chart if hasattr(shape, "has_chart") else False:
        e["kind"] = "chart"
    elif shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        e["kind"] = "group"
        e["children"] = [_shape_entry(s, prs, with_runs) for s in shape.shapes]
    elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        e["kind"] = "picture"
    else:
        e["kind"] = "shape"

    if shape.has_text_frame:
        text = shape.text_frame.text
        e["text"] = text
        e["filled"] = bool(text.strip())
        e["n_paragraphs"] = len(shape.text_frame.paragraphs)
        e.update({k: v for k, v in _font_info(shape).items() if v is not None})
        bp = _body_pr(shape)
        if bp:
            e["bodyPr"] = bp
        if with_runs:
            e["runs"] = _runs(shape)
    if e.get("kind") == "chart":
        e["chart"] = _chart_info(shape, prs)
    return e


def layout_map(prs) -> list[dict]:
    out = []
    for lay in prs.slide_layouts:
        entry = {"name": lay.name, "part": str(lay.part.partname), "placeholders": []}
        for ph in lay.placeholders:
            pf = ph.placeholder_format
            d = {
                "idx": pf.idx, "name": ph.name,
                "ph_type": str(pf.type).split(".")[-1].split(" ")[0] if pf.type is not None else None,
                "role": ROLE_BY_IDX.get(pf.idx),
                "x": inch(ph.left), "y": inch(ph.top), "w": inch(ph.width), "h": inch(ph.height),
            }
            # fonte definida no lstStyle do layout (lvl1pPr/defRPr)
            lst = ph._element.find(".//a:lstStyle/a:lvl1pPr", NS)
            if lst is not None:
                drp = lst.find("a:defRPr", NS)
                if drp is not None and drp.get("sz"):
                    d["size_pt"] = int(drp.get("sz")) / 100
                    d["bold"] = drp.get("b") == "1"
                if lst.get("marL") is not None:
                    d["marL"] = inch(int(lst.get("marL")))
                if lst.get("indent") is not None:
                    d["indent"] = inch(int(lst.get("indent")))
                if lst.find("a:buChar", NS) is not None:
                    d["bullet"] = lst.find("a:buChar", NS).get("char")
            bp = _body_pr(ph)
            if bp:
                d["bodyPr"] = bp
            entry["placeholders"].append(d)
        entry["placeholders"].sort(key=lambda p: p["idx"])
        out.append(entry)
    return out


def slide_map(slide, prs, number: int, with_runs: bool = False) -> dict:
    shapes = [_shape_entry(s, prs, with_runs) for s in slide.shapes]
    phs = [s for s in shapes if s.get("kind") == "placeholder"]
    charts = [s for s in shapes if s.get("kind") == "chart"]
    others = [s for s in shapes if s.get("kind") not in ("placeholder", "chart")]
    return {
        "slide": number,
        "slide_id": slide.slide_id,
        "layout": slide.slide_layout.name,
        "title": next((p["text"] for p in phs if p.get("idx") == 100 or p.get("ph_type") in ("TITLE", "CENTER_TITLE")), None),
        "placeholders": sorted(phs, key=lambda p: p["idx"]),
        "empty_placeholders": sorted(p["idx"] for p in phs if not p.get("filled")),
        "charts": charts,
        "other_shapes": others,
    }


def deck_map(prs, path: str | Path | None = None, with_runs: bool = False) -> dict:
    return {
        "file": str(path) if path else None,
        "slide_size_in": [inch(prs.slide_width), inch(prs.slide_height)],
        "layouts": layout_map(prs),
        "slides": [slide_map(s, prs, i + 1, with_runs) for i, s in enumerate(prs.slides)],
    }


# ---------- impressão ----------

def _fmt_box(e: dict) -> str:
    return f"({e['x']:.2f}; {e['y']:.2f}; {e['w']:.2f} × {e['h']:.2f})"


def print_layouts(m: dict) -> None:
    for lay in m["layouts"]:
        print(f"\nLayout '{lay['name']}'  [{lay['part']}]")
        print(f"  {'idx':>4} {'função':<18} {'x':>6} {'y':>6} {'larg':>6} {'alt':>6}  fonte")
        for p in lay["placeholders"]:
            font = ""
            if p.get("size_pt"):
                font = f"{p['size_pt']:g} pt" + (" negrito" if p.get("bold") else "")
            print(f"  {p['idx']:>4} {(p.get('role') or p['ph_type'] or ''):<18} {p['x']:>6.2f} {p['y']:>6.2f} {p['w']:>6.2f} {p['h']:>6.2f}  {font}")


def print_slides(m: dict) -> None:
    for s in m["slides"]:
        print(f"\nSlide {s['slide']}  layout='{s['layout']}'  título={s['title']!r}")
        for p in s["placeholders"]:
            st = "cheio" if p.get("filled") else "VAZIO"
            herd = "" if p.get("own_xfrm") else " [pos. do layout]"
            txt = (p.get("text") or "").replace("\n", " / ")
            if len(txt) > 70:
                txt = txt[:67] + "..."
            print(f"   ph {p['idx']:>3} {(p.get('role') or p.get('ph_type') or ''):<18} {_fmt_box(p)} {st}{herd}  {txt!r}")
        for c in s["charts"]:
            ci = c["chart"]
            types = "+".join(f"{t['type']}×{t['series']}" for t in ci["types"])
            emb = "planilha embutida" if ci.get("embedded_workbook") else f"EXTERNO: {ci.get('external_data')}"
            print(f"   chart {c['name']!r} {_fmt_box(c)} {types}  [{ci['part']}]  {emb}")
        for o in s["other_shapes"]:
            print(f"   {o['kind']} {o['name']!r} {_fmt_box(o)}")
        if s["empty_placeholders"]:
            print(f"   placeholders vazios: {s['empty_placeholders']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pptx", nargs="?", default=None)
    ap.add_argument("--json", default=None, help="grava o mapa completo em JSON")
    ap.add_argument("--slide", type=int, default=None, help="mostra só este slide")
    ap.add_argument("--layouts", action="store_true", help="mostra só os layouts")
    ap.add_argument("--runs", action="store_true", help="inclui os runs de texto no JSON")
    a = ap.parse_args(argv)
    path = Path(a.pptx) if a.pptx else latest_deck()
    prs = load_deck(path)
    m = deck_map(prs, path, with_runs=a.runs)
    print(f"Deck: {path}  ({m['slide_size_in'][0]} × {m['slide_size_in'][1]} pol., {len(m['slides'])} slides)")
    if a.layouts or a.slide is None:
        print_layouts(m)
    if not a.layouts:
        if a.slide:
            m2 = {"slides": [s for s in m["slides"] if s["slide"] == a.slide]}
            print_slides(m2)
        else:
            print_slides(m)
    if a.json:
        Path(a.json).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON gravado em {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
