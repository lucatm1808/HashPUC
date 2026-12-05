"""text_fit.py: mede quantas linhas um texto ocupa em uma caixa, com a fonte real (Trebuchet MS).

Dois motores:
  * "pil"  (padrão): quebra de linha calculada com as métricas do TTF do Windows. Rápido, sem PowerPoint.
  * "com": pergunta ao PowerPoint (COM) quantas linhas cada caixa tem. É a verdade de referência,
           usada para calibrar o motor "pil" (`--calibrate`).

Uso:
    python tools/text_fit.py --text "..." --width 5.94 [--size 12] [--bold-from 120]
    python tools/text_fit.py --calibrate deck/Layout-Padrao-Hashathon.pptx    # compara pil × PowerPoint
    python tools/text_fit.py --com deck/x.pptx                                 # só a leitura pelo PowerPoint

Como biblioteca:
    from text_fit import measure, measure_shape, block_height, com_lines
    r = measure([{"t": "texto ", "b": False, "i": False}, {"t": "conclusão", "b": True}], width_in=5.94, size_pt=12)
    r["lines"], r["line_texts"], r["height_in"]

Regras observadas no deck (calibradas em 2026-11-15, PowerPoint 365 no Windows):
  * placeholders de texto têm insets 0 e sem marcador (o quadrado azul é uma forma do layout);
  * altura de linha = 1,2 × tamanho da fonte × espaçamento (12 pt → 0,20 pol.);
  * a quebra ocorre em espaços; o espaço no fim da linha não conta na largura.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

FONT_DIR = Path(r"C:\Windows\Fonts")
FONT_FILES = {
    # (bold, italic) -> arquivo
    "Trebuchet MS": {(False, False): "trebuc.ttf", (True, False): "trebucbd.ttf",
                     (False, True): "trebucit.ttf", (True, True): "trebucbi.ttf"},
}
LINE_HEIGHT_FACTOR = 1.2     # altura de linha / tamanho da fonte, observado no PowerPoint
SCALE = 64                   # tamanho em pixels = pt × SCALE, para precisão sub-pixel
DEFAULT_SIZE_PT = 12.0
# Fator sobre a largura útil. O PowerPoint aceita linhas até ~0,35% mais largas que a caixa segundo as
# métricas do TTF (arredondamento interno dele) e quebra a partir de ~0,57%. Calibrado em 2026-11-15
# com --calibrate no deck original: linhas mantidas até 1,0035; linhas quebradas a partir de 1,0057.
WIDTH_TOLERANCE = 1.0045

# Larguras padrão dos blocos (plano, seção 1.2), em polegadas.
BLOCK_WIDTH = {"meia": 5.72, "meia_esq": 5.94, "larga": 12.28}


@lru_cache(maxsize=None)
def _font(family: str, bold: bool, italic: bool, size_pt: float) -> ImageFont.FreeTypeFont:
    files = FONT_FILES.get(family) or FONT_FILES["Trebuchet MS"]
    path = FONT_DIR / files[(bold, italic)]
    return ImageFont.truetype(str(path), int(round(size_pt * SCALE)))


def _width_pt(text: str, family: str, bold: bool, italic: bool, size_pt: float) -> float:
    if not text:
        return 0.0
    return _font(family, bold, italic, size_pt).getlength(text) / SCALE


# ---------- quebra de linha ----------

_TOKEN = re.compile(r"\S+\s*|\s+")   # palavra + espaços seguintes (ou espaços soltos no início)


def _tokens(runs: list[dict]) -> list[tuple[list[tuple[str, dict]], bool]]:
    """Divide o texto em pedaços (palavra + espaços seguintes) preservando o estilo por trecho.

    Devolve [(pecas, é_quebra_de_paragrafo)], onde pecas = [(texto, estilo), ...]. Os runs são
    concatenados antes da tokenização, para que um espaço na fronteira entre dois runs conte.
    """
    chars: list[tuple[str, dict]] = []
    for r in runs:
        style = {"b": bool(r.get("b")), "i": bool(r.get("i"))}
        for ch in r.get("t", ""):
            chars.append((ch, style))
    text = "".join(c for c, _ in chars)
    out = []
    pos = 0
    for para_i, para in enumerate(text.split("\n")):
        if para_i:
            out.append(([], True))
            pos += 1
        for m in _TOKEN.finditer(para):
            a, b = pos + m.start(), pos + m.end()
            pieces: list[tuple[str, dict]] = []
            for ch, st in chars[a:b]:
                if pieces and pieces[-1][1] == st:
                    pieces[-1] = (pieces[-1][0] + ch, st)
                else:
                    pieces.append((ch, st))
            out.append((pieces, False))
        pos += len(para)
    return out


def measure(runs: list[dict], width_in: float, size_pt: float = DEFAULT_SIZE_PT,
            family: str = "Trebuchet MS", line_spacing: float = 1.0,
            inset_l_in: float = 0.0, inset_r_in: float = 0.0) -> dict:
    """Quebra o texto na largura da caixa e devolve linhas, textos por linha e altura.

    runs: [{"t": str, "b": bool, "i": bool}, ...]; "\\n" dentro de t é quebra de parágrafo.
    """
    avail_pt = (width_in - inset_l_in - inset_r_in) * 72.0
    lines: list[str] = []
    cur_parts: list[tuple[str, dict]] = []   # pedaços da linha atual

    def cur_width(parts, strip_trailing=True) -> float:
        # soma por run contíguo para respeitar kerning dentro do mesmo estilo
        w = 0.0
        merged: list[tuple[str, dict]] = []
        for t, st in parts:
            if merged and merged[-1][1] == st:
                merged[-1] = (merged[-1][0] + t, st)
            else:
                merged.append((t, st))
        if strip_trailing and merged:
            t, st = merged[-1]
            merged[-1] = (t.rstrip(), st)
        for t, st in merged:
            w += _width_pt(t, family, st["b"], st["i"], size_pt)
        return w

    def flush():
        lines.append("".join(t for t, _ in cur_parts).rstrip())
        cur_parts.clear()

    for pieces, is_break in _tokens(runs):
        if is_break:
            flush()
            continue
        if not cur_parts and not "".join(t for t, _ in pieces).strip():
            continue   # espaços soltos no início da linha não entram
        trial = cur_parts + pieces
        if cur_parts and cur_width(trial) > avail_pt * WIDTH_TOLERANCE:
            flush()
            trial = list(pieces)
        # palavra maior que a caixa: quebra por caractere
        while cur_width(trial) > avail_pt * WIDTH_TOLERANCE and len("".join(t for t, _ in trial).rstrip()) > 1:
            full = "".join(t for t, _ in trial)
            st = trial[-1][1]
            cut = len(full.rstrip()) - 1
            while cut > 0 and _width_pt(full[:cut], family, st["b"], st["i"], size_pt) > avail_pt * WIDTH_TOLERANCE:
                cut -= 1
            cut = max(cut, 1)
            cur_parts[:] = [(full[:cut], st)]
            flush()
            trial = [(full[cut:], st)]
        cur_parts[:] = trial
    if cur_parts or not lines:
        flush()
    line_h_in = LINE_HEIGHT_FACTOR * size_pt * line_spacing / 72.0
    return {
        "lines": len(lines),
        "line_texts": lines,
        "line_height_in": round(line_h_in, 4),
        "height_in": round(line_h_in * len(lines), 4),
        "width_in": width_in, "size_pt": size_pt,
    }


def block_height(n_lines: int, size_pt: float = DEFAULT_SIZE_PT, line_spacing: float = 1.0,
                 margin_in: float = 0.07) -> float:
    """Altura da caixa de texto do bloco (plano, seção 5.6): 0,20 × n + 0,07 para 12 pt."""
    return round(LINE_HEIGHT_FACTOR * size_pt * line_spacing / 72.0 * n_lines + margin_in, 3)


# ---------- integração com python-pptx ----------

def runs_from_shape(shape) -> list[dict]:
    out = []
    paras = shape.text_frame.paragraphs
    for p_i, p in enumerate(paras):
        for r in p.runs:
            out.append({"t": r.text, "b": bool(r.font.bold), "i": bool(r.font.italic)})
        if p_i < len(paras) - 1:
            out.append({"t": "\n"})
    return out


def _layout_size(shape) -> float | None:
    """Tamanho definido no lstStyle do placeholder correspondente no layout."""
    try:
        idx = shape.placeholder_format.idx
        lay = shape.part.slide.slide_layout
        for ph in lay.placeholders:
            if ph.placeholder_format.idx == idx:
                lst = ph._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}lstStyle/"
                                       "{http://schemas.openxmlformats.org/drawingml/2006/main}lvl1pPr/"
                                       "{http://schemas.openxmlformats.org/drawingml/2006/main}defRPr")
                if lst is not None and lst.get("sz"):
                    return int(lst.get("sz")) / 100
    except Exception:
        pass
    return None


def shape_size_pt(shape) -> float:
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if r.font.size:
                return r.font.size.pt
    return _layout_size(shape) or DEFAULT_SIZE_PT


def shape_line_spacing(shape) -> float:
    for p in shape.text_frame.paragraphs:
        ls = p.line_spacing
        if isinstance(ls, float):
            return ls
    return 1.0


def measure_shape(shape) -> dict:
    """Mede um shape de texto do python-pptx (placeholder ou caixa). Insets 0 nos placeholders do deck."""
    from pptx.util import Emu
    bp = shape.text_frame._txBody.find("{http://schemas.openxmlformats.org/drawingml/2006/main}bodyPr")
    l = int(bp.get("lIns")) if bp is not None and bp.get("lIns") else 0
    r = int(bp.get("rIns")) if bp is not None and bp.get("rIns") else 0
    if not shape.is_placeholder and bp is not None and bp.get("lIns") is None:
        l = r = 91440   # padrão do PowerPoint em caixas de texto comuns: 0,1 pol.
    return measure(runs_from_shape(shape), Emu(shape.width).inches, shape_size_pt(shape),
                   line_spacing=shape_line_spacing(shape),
                   inset_l_in=Emu(l).inches, inset_r_in=Emu(r).inches)


# ---------- verdade de referência: PowerPoint via COM ----------

def com_lines(pptx_path: str | Path) -> list[dict]:
    """Abre o deck no PowerPoint (só leitura) e devolve, por caixa de texto, o número de linhas e o texto de cada linha."""
    import win32com.client
    src = str(Path(pptx_path).resolve())
    app = win32com.client.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(src, ReadOnly=-1, Untitled=0, WithWindow=0)
    rows = []
    try:
        for i in range(1, pres.Slides.Count + 1):
            for sh in pres.Slides(i).Shapes:
                if sh.HasTextFrame != -1:
                    continue
                tr = sh.TextFrame.TextRange
                if not tr.Text.strip():
                    continue
                n = tr.Lines().Count
                rows.append({
                    "slide": i, "name": sh.Name,
                    "w": round(sh.Width / 72, 3), "h": round(sh.Height / 72, 3),
                    "lines": n, "bound_h": round(tr.BoundHeight / 72, 3),
                    "size": tr.Font.Size, "font": tr.Font.Name,
                    "spc_within": round(tr.ParagraphFormat.SpaceWithin, 3),
                    "text": tr.Text,
                    "line_texts": [tr.Lines(k, 1).Text.replace("\r", "").rstrip() for k in range(1, n + 1)],
                })
    finally:
        pres.Close()
        try:
            if app.Presentations.Count == 0:
                app.Quit()
        except Exception:
            pass
    return rows


def _line_width_ratio(shape, line_text: str, m: dict) -> float:
    """Largura de uma linha (como o PowerPoint a quebrou) medida pelo pil, dividida pela largura útil."""
    runs = runs_from_shape(shape)
    full = "".join(r["t"] for r in runs).replace("\n", " ")
    pos = full.find(line_text.strip())
    if pos < 0:
        return float("nan")
    # reconstrói os estilos do trecho
    chars = []
    for r in runs:
        st = {"b": bool(r.get("b")), "i": bool(r.get("i"))}
        chars += [(c, st) for c in r["t"].replace("\n", " ")]
    seg = chars[pos:pos + len(line_text.strip())]
    w = 0.0
    cur, cst = "", None
    for c, st in seg + [("", None)]:
        if st != cst and cur:
            w += _width_pt(cur, "Trebuchet MS", cst["b"], cst["i"], m["size_pt"])
            cur = ""
        cur += c
        cst = st
    return w / (m["width_in"] * 72.0)


def calibrate(pptx_path: str | Path, verbose: bool = True) -> dict:
    """Compara o motor pil com o PowerPoint em todas as caixas de texto do deck."""
    from pptx import Presentation
    truth: dict = {}
    for r in com_lines(pptx_path):
        key = (r["slide"], r["name"])
        truth.setdefault(key, []).append(r)
    prs = Presentation(str(pptx_path))
    results = []
    for i, slide in enumerate(prs.slides, start=1):
        for sh in slide.shapes:
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                continue
            cands = truth.get((i, sh.name)) or []
            if not cands:
                continue
            t = cands.pop(0)   # mesma ordem de leitura (spTree) nos dois lados
            m = measure_shape(sh)
            # diagnóstico: largura (pil) de cada linha do PowerPoint em relação à largura útil
            ratios = []
            for ln in t["line_texts"]:
                ratios.append(_line_width_ratio(sh, ln, m))
            same_breaks = [x.strip() for x in m["line_texts"]] == [x.strip() for x in t["line_texts"]]
            results.append({
                "slide": i, "name": sh.name, "size": m["size_pt"], "width": round(m["width_in"], 2),
                "pil": m["lines"], "ppt": t["lines"], "ok": m["lines"] == t["lines"],
                "same_breaks": same_breaks, "max_ratio": round(max(ratios), 4) if ratios else None, "pil_lines": m["line_texts"], "ppt_lines": t["line_texts"],
                "text": t["text"],
            })
    n_ok = sum(r["ok"] for r in results)
    n_br = sum(r["same_breaks"] for r in results)
    if verbose:
        print(f"{'slide':>5} {'caixa':<22} {'pt':>4} {'larg':>5} {'pil':>3} {'ppt':>3}  quebras larg.max  texto")
        for r in results:
            flag = "OK " if r["ok"] else "ERR"
            br = "iguais" if r["same_breaks"] else "difer."
            print(f"{r['slide']:>5} {r['name']:<22} {r['size']:>4g} {r['width']:>5.2f} {r['pil']:>3} {r['ppt']:>3}  {flag} {br} {r['max_ratio']:.3f}  {r['text'][:45]!r}")
            if not r["same_breaks"]:
                for a, b in zip(r["pil_lines"], r["ppt_lines"]):
                    if a.strip() != b.strip():
                        print(f"         pil: {a!r}\n         ppt: {b!r}")
        print(f"\nContagem de linhas: {n_ok}/{len(results)} caixas iguais ao PowerPoint; "
              f"quebras idênticas em {n_br}/{len(results)}.")
    return {"results": results, "n": len(results), "n_ok": n_ok, "n_same_breaks": n_br}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", help="texto a medir; use ** ** para negrito e _ _ para itálico")
    ap.add_argument("--width", type=float, default=BLOCK_WIDTH["meia"], help="largura da caixa em pol.")
    ap.add_argument("--size", type=float, default=DEFAULT_SIZE_PT)
    ap.add_argument("--calibrate", metavar="PPTX", help="compara o motor pil com o PowerPoint")
    ap.add_argument("--com", metavar="PPTX", help="lista as linhas de cada caixa segundo o PowerPoint")
    ap.add_argument("--json", help="grava o resultado em JSON")
    a = ap.parse_args(argv)
    if a.calibrate:
        res = calibrate(a.calibrate)
        if a.json:
            Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0 if res["n_ok"] == res["n"] else 1
    if a.com:
        rows = com_lines(a.com)
        for r in rows:
            print(f"s{r['slide']} {r['name']!r:28} {r['size']:g}pt larg {r['w']:.2f} linhas={r['lines']} :: {r['text'][:50]!r}")
        if a.json:
            Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    if a.text:
        # marcação simples: **negrito**, _itálico_
        runs = []
        for part in re.split(r"(\*\*.+?\*\*|_.+?_)", a.text):
            if not part:
                continue
            if part.startswith("**"):
                runs.append({"t": part[2:-2], "b": True})
            elif part.startswith("_") and part.endswith("_") and len(part) > 2:
                runs.append({"t": part[1:-1], "i": True})
            else:
                runs.append({"t": part})
        r = measure(runs, a.width, a.size)
        print(f"{r['lines']} linha(s), altura {r['height_in']:.2f} pol. (caixa sugerida {block_height(r['lines'], a.size):.2f} pol.)")
        for ln in r["line_texts"]:
            print("  |", ln)
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
