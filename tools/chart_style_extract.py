"""chart_style_extract.py: lê os XML dos gráficos de um .pptx e extrai os tokens de estilo.

Uso:
    python tools/chart_style_extract.py [deck.pptx] [--out deck/build/charts-style]

Gera em --out:
  * chartN.skel.xml : o XML de cada gráfico sem os caches de dados (para leitura humana);
  * tokens.json     : estilo estruturado por gráfico (séries, eixos, legenda, rótulos, fontes, cores);
  * resumo.md       : tabela por gráfico e contagem dos tokens.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

from lxml import etree

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"c": C, "a": A, "r": R}

ROOT = Path(__file__).resolve().parents[1]


def q(tag: str) -> str:
    p, t = tag.split(":")
    return f"{{{NS[p]}}}{t}"


# ---------- helpers de cor/linha/fonte ----------

def color_of(el) -> str | None:
    """Cor de um solidFill/ln/etc. como 'srgb:F7931A' ou 'scheme:accent1(+lumMod 60%)'."""
    if el is None:
        return None
    sf = el.find("a:solidFill", NS)
    if sf is None:
        if el.find("a:noFill", NS) is not None:
            return "none"
        return None
    srgb = sf.find("a:srgbClr", NS)
    if srgb is not None:
        mods = "".join(f" {etree.QName(m).localname}={int(m.get('val'))/1000:g}%" for m in srgb)
        return f"srgb:{srgb.get('val')}{mods}"
    sch = sf.find("a:schemeClr", NS)
    if sch is not None:
        mods = "".join(f" {etree.QName(m).localname}={int(m.get('val'))/1000:g}%" for m in sch)
        return f"scheme:{sch.get('val')}{mods}"
    return "other"


def line_of(sppr) -> dict | None:
    if sppr is None:
        return None
    ln = sppr.find("a:ln", NS)
    if ln is None:
        return None
    d = {}
    if ln.get("w"):
        d["w_pt"] = round(int(ln.get("w")) / 12700, 2)
    d["color"] = color_of(ln)
    dash = ln.find("a:prstDash", NS)
    if dash is not None:
        d["dash"] = dash.get("val")
    if ln.find("a:round", NS) is not None:
        d["join"] = "round"
    cap = ln.get("cap")
    if cap:
        d["cap"] = cap
    return d


def fill_of(sppr) -> str | None:
    if sppr is None:
        return None
    return color_of(sppr)


def font_of(txpr) -> dict | None:
    """Fonte de um txPr: tamanho, negrito, cor, typeface."""
    if txpr is None:
        return None
    d = {}
    rpr = txpr.find(".//a:defRPr", NS)
    if rpr is None:
        rpr = txpr.find(".//a:rPr", NS)
    if rpr is None:
        return d or None
    if rpr.get("sz"):
        d["sz_pt"] = int(rpr.get("sz")) / 100
    if rpr.get("b") is not None:
        d["b"] = rpr.get("b") == "1"
    if rpr.get("i") == "1":
        d["i"] = True
    col = color_of(rpr)
    if col:
        d["color"] = col
    lat = rpr.find("a:latin", NS)
    if lat is not None:
        d["face"] = lat.get("typeface")
    bp = txpr.find("a:bodyPr", NS)
    if bp is not None and bp.get("rot"):
        d["rot"] = int(bp.get("rot")) / 60000
    return d


def rich_text(el) -> str | None:
    if el is None:
        return None
    return "".join(t.text or "" for t in el.iter(q("a:t"))) or None


def val(el, tag, default=None):
    x = el.find(tag, NS) if el is not None else None
    return x.get("val") if x is not None else default


# ---------- extração ----------

def series_info(ser, chart_type: str) -> dict:
    d = {"name": rich_text(ser.find("c:tx", NS)) or (ser.findtext("c:tx/c:strRef/c:strCache/c:pt/c:v", namespaces=NS)),
         "idx": ser.findtext("c:idx", namespaces=NS), "order": ser.findtext("c:order", namespaces=NS)}
    sppr = ser.find("c:spPr", NS)
    d["fill"] = fill_of(sppr)
    d["line"] = line_of(sppr)
    mk = ser.find("c:marker", NS)
    if mk is not None:
        sym = val(mk, "c:symbol")
        d["marker"] = {"symbol": sym}
        if val(mk, "c:size"):
            d["marker"]["size"] = int(val(mk, "c:size"))
        msp = mk.find("c:spPr", NS)
        if msp is not None:
            d["marker"]["fill"] = fill_of(msp)
            d["marker"]["line"] = line_of(msp)
    if ser.find("c:smooth", NS) is not None:
        d["smooth"] = val(ser, "c:smooth") == "1"
    # pontos com formatação individual
    dpts = ser.findall("c:dPt", NS)
    if dpts:
        d["dPt"] = []
        for dp in dpts:
            e = {"idx": val(dp, "c:idx")}
            m = dp.find("c:marker", NS)
            if m is not None:
                e["marker"] = {"symbol": val(m, "c:symbol"), "size": val(m, "c:size"),
                               "fill": fill_of(m.find("c:spPr", NS)), "line": line_of(m.find("c:spPr", NS))}
            sp = dp.find("c:spPr", NS)
            if sp is not None:
                e["fill"] = fill_of(sp)
                e["line"] = line_of(sp)
            d["dPt"].append(e)
    # rótulos de dados
    dl = ser.find("c:dLbls", NS)
    if dl is not None:
        lbl = {"series_default_show": val(dl, "c:showVal") == "1"}
        lbl["font"] = font_of(dl.find("c:txPr", NS))
        lbl["pos"] = val(dl, "c:dLblPos")
        lbl["numFmt"] = dl.find("c:numFmt", NS).get("formatCode") if dl.find("c:numFmt", NS) is not None else None
        pts = []
        for x in dl.findall("c:dLbl", NS):
            p = {"idx": val(x, "c:idx"), "pos": val(x, "c:dLblPos"), "showVal": val(x, "c:showVal"),
                 "font": font_of(x.find("c:txPr", NS)), "text": rich_text(x.find("c:tx", NS)),
                 "deleted": x.find("c:delete", NS) is not None,
                 "numFmt": x.find("c:numFmt", NS).get("formatCode") if x.find("c:numFmt", NS) is not None else None}
            lay = x.find("c:layout/c:manualLayout", NS)
            if lay is not None:
                p["manual_offset"] = {"x": lay.findtext("c:x", namespaces=NS), "y": lay.findtext("c:y", namespaces=NS)}
            pts.append(p)
        lbl["points"] = pts
        d["dLbls"] = lbl
    # dados: referências e tamanho
    cat = ser.find("c:cat", NS)
    if cat is not None:
        ref = cat.find(".//c:f", NS)
        d["cat_ref"] = ref.text if ref is not None else None
        d["cat_kind"] = "num" if cat.find("c:numRef", NS) is not None else "str"
        fmt = cat.find(".//c:formatCode", NS)
        d["cat_fmt"] = fmt.text if fmt is not None else None
    for tag in ("c:val", "c:yVal"):
        v = ser.find(tag, NS)
        if v is not None:
            d["n_points"] = val(v, ".//c:ptCount")
            ref = v.find(".//c:f", NS)
            d["val_ref"] = ref.text if ref is not None else None
            fmt = v.find(".//c:formatCode", NS)
            d["val_fmt"] = fmt.text if fmt is not None else None
    xv = ser.find("c:xVal", NS)
    if xv is not None:
        d["cat_kind"] = "scatter_x"
        d["n_points"] = val(xv, ".//c:ptCount")
    return d


def axis_info(ax) -> dict:
    tag = etree.QName(ax).localname
    d = {"type": tag, "id": ax.findtext("c:axId", namespaces=NS), "cross": ax.findtext("c:crossAx", namespaces=NS)}
    d["deleted"] = val(ax, "c:delete") == "1"
    d["pos"] = val(ax, "c:axPos")
    nf = ax.find("c:numFmt", NS)
    if nf is not None:
        d["numFmt"] = nf.get("formatCode")
        d["sourceLinked"] = nf.get("sourceLinked")
    d["majorGridlines"] = line_of(ax.find("c:majorGridlines/c:spPr", NS)) if ax.find("c:majorGridlines", NS) is not None else None
    d["minorGridlines"] = ax.find("c:minorGridlines", NS) is not None
    d["majorTickMark"] = val(ax, "c:majorTickMark")
    d["minorTickMark"] = val(ax, "c:minorTickMark")
    d["tickLblPos"] = val(ax, "c:tickLblPos")
    d["line"] = line_of(ax.find("c:spPr", NS))
    d["font"] = font_of(ax.find("c:txPr", NS))
    d["title"] = rich_text(ax.find("c:title", NS))
    if ax.find("c:title", NS) is not None:
        d["title_font"] = font_of(ax.find("c:title/c:txPr", NS)) or font_of(ax.find("c:title/c:tx/c:rich", NS))
    sc = ax.find("c:scaling", NS)
    if sc is not None:
        d["scaling"] = {k: val(sc, f"c:{k}") for k in ("orientation", "logBase", "min", "max") if val(sc, f"c:{k}")}
    d["crosses"] = val(ax, "c:crosses") or val(ax, "c:crossesAt")
    for k in ("majorUnit", "minorUnit", "baseTimeUnit", "majorTimeUnit", "lblOffset", "tickLblSkip", "noMultiLvlLbl", "auto"):
        if val(ax, f"c:{k}") is not None:
            d[k] = val(ax, f"c:{k}")
    if tag == "valAx":
        d["crossBetween"] = val(ax, "c:crossBetween")
    return d


def chart_info(xml: bytes, name: str) -> dict:
    root = etree.fromstring(xml)
    ch = root.find("c:chart", NS)
    d = {"part": name}
    d["roundedCorners"] = val(root, "c:roundedCorners")
    d["style"] = val(root, "c:style") or val(root, ".//c:style")
    d["autoTitleDeleted"] = val(ch, "c:autoTitleDeleted")
    t = ch.find("c:title", NS)
    d["title"] = {"text": rich_text(t), "overlay": val(t, "c:overlay"), "font": font_of(t.find("c:txPr", NS)) or font_of(t.find("c:tx/c:rich", NS))} if t is not None else None
    d["dispBlanksAs"] = val(ch, "c:dispBlanksAs")
    d["plotVisOnly"] = val(ch, "c:plotVisOnly")
    pa = ch.find("c:plotArea", NS)
    lay = pa.find("c:layout/c:manualLayout", NS)
    d["plotArea_manualLayout"] = {k: lay.findtext(f"c:{k}", namespaces=NS) for k in ("layoutTarget", "xMode", "yMode", "x", "y", "w", "h")} if lay is not None else None
    d["plotArea_fill"] = fill_of(pa.find("c:spPr", NS))
    d["plotArea_line"] = line_of(pa.find("c:spPr", NS))
    d["groups"] = []
    for g in pa:
        tag = etree.QName(g).localname
        if not tag.endswith("Chart"):
            continue
        gi = {"type": tag, "axIds": [x.get("val") for x in g.findall("c:axId", NS)]}
        for k in ("grouping", "barDir", "overlap", "gapWidth", "varyColors", "marker", "scatterStyle", "smooth"):
            if val(g, f"c:{k}") is not None:
                gi[k] = val(g, f"c:{k}")
        if g.find("c:dLbls", NS) is not None:
            gi["group_dLbls"] = {k: val(g, f"c:dLbls/c:{k}") for k in ("showVal", "showLegendKey", "showCatName", "showSerName", "showPercent", "showBubbleSize")}
        gi["series"] = [series_info(s, tag) for s in g.findall("c:ser", NS)]
        d["groups"].append(gi)
    d["axes"] = [axis_info(ax) for ax in pa if etree.QName(ax).localname in ("valAx", "catAx", "dateAx", "serAx")]
    lg = ch.find("c:legend", NS)
    if lg is not None:
        d["legend"] = {"pos": val(lg, "c:legendPos"), "overlay": val(lg, "c:overlay"), "font": font_of(lg.find("c:txPr", NS)),
                       "fill": fill_of(lg.find("c:spPr", NS)), "line": line_of(lg.find("c:spPr", NS)),
                       "deleted_entries": [val(e, "c:idx") for e in lg.findall("c:legendEntry", NS) if e.find("c:delete", NS) is not None]}
        ml = lg.find("c:layout/c:manualLayout", NS)
        if ml is not None:
            d["legend"]["manualLayout"] = {k: ml.findtext(f"c:{k}", namespaces=NS) for k in ("x", "y", "w", "h")}
    else:
        d["legend"] = None
    d["chartSpace_fill"] = fill_of(root.find("c:spPr", NS))
    d["chartSpace_line"] = line_of(root.find("c:spPr", NS))
    d["chartSpace_font"] = font_of(root.find("c:txPr", NS))
    ext = root.find("c:externalData", NS)
    d["externalData"] = ext.get(f"{{{R}}}id") if ext is not None else None
    d["autoUpdate"] = val(ext, "c:autoUpdate") if ext is not None else None
    # formas de usuário (anotações desenhadas sobre o gráfico) ficam em userShapes
    us = root.find("c:userShapes", NS)
    d["userShapes"] = us.get(f"{{{R}}}id") if us is not None else None
    return d


def skeleton(xml: bytes) -> bytes:
    """XML sem caches de dados, para leitura."""
    root = etree.fromstring(xml)
    for tag in ("c:numCache", "c:strCache"):
        for el in list(root.iter(q(tag))):
            n = el.find("c:ptCount", NS)
            keep = etree.SubElement(el.getparent(), q(tag))
            keep.text = f"[{n.get('val') if n is not None else '?'} pontos]"
            el.getparent().replace(el, keep)
    for el in list(root.iter(q("c:extLst"))):
        el.getparent().remove(el)
    return etree.tostring(root, pretty_print=True, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pptx", nargs="?", default=str(ROOT / "deck" / "Layout-Padrao-Hashathon.pptx"))
    ap.add_argument("--out", default=str(ROOT / "deck" / "build" / "charts-style"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(a.pptx)
    names = sorted([n for n in z.namelist() if re.match(r"ppt/charts/chart\d+\.xml$", n)], key=lambda s: int(re.findall(r"\d+", s)[0]))
    # slide de cada gráfico
    slide_of = {}
    for n in z.namelist():
        m = re.match(r"ppt/slides/_rels/slide(\d+)\.xml\.rels$", n)
        if m:
            for c in re.findall(r'charts/(chart\d+)\.xml', z.read(n).decode("utf8")):
                slide_of[c] = int(m.group(1))
    # nome do gráfico no slide (graphicFrame)
    gname = {}
    for n in z.namelist():
        m = re.match(r"ppt/slides/slide(\d+)\.xml$", n)
        if m:
            root = etree.fromstring(z.read(n))
            P = "http://schemas.openxmlformats.org/presentationml/2006/main"
            for gf in root.iter(f"{{{P}}}graphicFrame"):
                cref = gf.find(".//c:chart", NS)
                if cref is None:
                    continue
                rid = cref.get(f"{{{R}}}id")
                rels = etree.fromstring(z.read(f"ppt/slides/_rels/slide{m.group(1)}.xml.rels"))
                for rel in rels:
                    if rel.get("Id") == rid:
                        gname[Path(rel.get("Target")).stem] = gf.find(f".//{{{P}}}cNvPr").get("name")
    tokens = []
    for n in names:
        xml = z.read(n)
        stem = Path(n).stem
        (out / f"{stem}.skel.xml").write_bytes(skeleton(xml))
        info = chart_info(xml, n)
        info["slide"] = slide_of.get(stem)
        info["shape_name"] = gname.get(stem)
        # rels: userShapes / externalData targets
        rels_name = f"ppt/charts/_rels/{stem}.xml.rels"
        if rels_name in z.namelist():
            rels = etree.fromstring(z.read(rels_name))
            info["rels"] = [{"id": r.get("Id"), "type": r.get("Type").split("/")[-1], "target": r.get("Target"), "mode": r.get("TargetMode")} for r in rels]
        tokens.append(info)
    (out / "tokens.json").write_text(json.dumps(tokens, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(tokens)} gráficos; esqueletos e tokens.json em {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
