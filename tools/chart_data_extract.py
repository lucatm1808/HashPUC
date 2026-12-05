"""chart_data_extract.py: recupera os dados embutidos nos caches dos gráficos de um .pptx.

Uso:
    python tools/chart_data_extract.py [deck.pptx] [--out deck/build/charts-style/data]

Para cada chartN.xml grava chartN.csv (uma coluna de categoria/x + uma por série) e chartN.meta.json
(formato das categorias, nomes das séries, tipo de cada grupo). Datas vêm como serial do Excel e são
convertidas para ISO quando o formatCode indica data.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd
from lxml import etree

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
NS = {"c": C}
ROOT = Path(__file__).resolve().parents[1]
EXCEL_EPOCH = dt.date(1899, 12, 30)


def _cache_points(cache) -> dict[int, str]:
    return {int(pt.get("idx")): pt.findtext("c:v", namespaces=NS) for pt in cache.findall("c:pt", NS)}


def _is_date_fmt(fmt: str | None) -> bool:
    return bool(fmt) and bool(re.search(r"[ymd]", fmt.lower())) and "General" not in fmt


def serial_to_date(v: float) -> dt.date:
    return EXCEL_EPOCH + dt.timedelta(days=int(float(v)))


def extract(xml: bytes) -> tuple[pd.DataFrame, dict]:
    root = etree.fromstring(xml)
    meta = {"groups": [], "series": [], "cat_format": None, "cat_kind": None}
    columns: dict[str, dict[int, float | str]] = {}
    cats: dict[int, str] = {}
    n_max = 0
    for g in root.find(".//c:plotArea", NS):
        tag = etree.QName(g).localname
        if not tag.endswith("Chart"):
            continue
        meta["groups"].append(tag)
        for ser in g.findall("c:ser", NS):
            tx = ser.find("c:tx", NS)
            name = ("".join(t.text or "" for t in tx.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t")) if tx is not None else "") \
                or ser.findtext("c:tx/c:strRef/c:strCache/c:pt/c:v", namespaces=NS) \
                or f"serie_{ser.findtext('c:idx', namespaces=NS)}"
            name = name.strip() or f"serie_{ser.findtext('c:idx', namespaces=NS)}"
            base = name
            k = 2
            while name in columns:
                name = f"{base}_{k}"
                k += 1
            # categorias
            cat = ser.find("c:cat", NS)
            if cat is None:
                cat = ser.find("c:xVal", NS)
            if cat is not None:
                nc = cat.find(".//c:numCache", NS)
                sc = cat.find(".//c:strCache", NS)
                if nc is not None:
                    fmt = nc.findtext("c:formatCode", namespaces=NS)
                    pts = _cache_points(nc)
                    if _is_date_fmt(fmt):
                        pts = {i: serial_to_date(v).isoformat() for i, v in pts.items()}
                        meta["cat_kind"] = meta["cat_kind"] or "date"
                    else:
                        meta["cat_kind"] = meta["cat_kind"] or "number"
                    meta["cat_format"] = meta["cat_format"] or fmt
                elif sc is not None:
                    pts = _cache_points(sc)
                    meta["cat_kind"] = meta["cat_kind"] or "text"
                else:
                    pts = {}
                if len(pts) > len(cats):
                    cats = pts
            val = ser.find("c:val", NS)
            if val is None:
                val = ser.find("c:yVal", NS)
            vals = {}
            if val is not None:
                nc = val.find(".//c:numCache", NS)
                if nc is not None:
                    vals = {i: float(v) for i, v in _cache_points(nc).items() if v not in (None, "") and not str(v).startswith("#")}
                    pc = nc.find("c:ptCount", NS)
                    n_max = max(n_max, int(pc.get("val")) if pc is not None else 0)
            columns[name] = vals
            meta["series"].append({"name": name, "group": tag, "n": len(vals)})
    n = max([n_max] + [max(c.keys(), default=-1) + 1 for c in columns.values()] + [max(cats.keys(), default=-1) + 1])
    idx = list(range(n))
    data = {"categoria": [cats.get(i) for i in idx]}
    for name, vals in columns.items():
        data[name] = [vals.get(i) for i in idx]
    df = pd.DataFrame(data)
    return df, meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pptx", nargs="?", default=str(ROOT / "deck" / "Layout-Padrao-Hashathon.pptx"))
    ap.add_argument("--out", default=str(ROOT / "deck" / "build" / "charts-style" / "data"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(a.pptx)
    names = sorted([n for n in z.namelist() if re.match(r"ppt/charts/chart\d+\.xml$", n)], key=lambda s: int(re.findall(r"\d+", s)[0]))
    for n in names:
        stem = Path(n).stem
        df, meta = extract(z.read(n))
        df.to_csv(out / f"{stem}.csv", index=False, encoding="utf-8")
        (out / f"{stem}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{stem}: {len(df)} linhas, colunas={list(df.columns)}, cat={meta['cat_kind']}/{meta['cat_format']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
