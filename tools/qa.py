"""qa.py: conferência automática do deck (plano, seção 6). Usado pelo comando /qa.

Uso:
    python tools/qa.py [deck.pptx] [--slides 2,5] [--sem-render]

Sem deck, usa o .pptx mais recente de deck/build/. Grava deck/build/qa/qa-<data-hora>.md (+ .json) e os PNGs.

Checagens por slide:
  A  abre no PowerPoint sem pedido de reparo (alertas desligados: um reparo faria a abertura falhar)
  B  texto dos blocos (12 pt) em até 3 linhas, medido pelo PowerPoint; subtítulo em 1 linha
  C  nenhuma caixa sobreposta: área real do texto (PowerPoint) contra gráficos e outros textos
  D  gráficos com planilha embutida, sem vínculo externo
  E  eixo X com datas como eixo de data (não categoria de texto)
  F  mesma fonte e tamanho nos gráficos (eixos e legenda em 10 pt; sem título interno)
  G  nenhum placeholder vazio em slide com spec "montado" ou "aprovado" (o rodapé esquerdo 118 é ignorado)
  H  rodapé de fontes (placeholder 119) com "Fontes:" e data dd/mm/aaaa nos slides com gráfico; slide no fontes.yaml
  I  todo número dos textos presente nos fatos do gráfico ou na pesquisa do slide (slides com spec)
  J  ortografia: palavras sem acento conhecidas, "U$" no lugar de "US$", termos estrangeiros sem itálico
  K  total de slides até 15, mais o slide de fontes
Severidade: FALHA (precisa corrigir) ou AVISO (conferir).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import zipfile
from pathlib import Path

import yaml
from lxml import etree
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from pptx_map import latest_deck  # noqa: E402

NS = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
BODY_IDX = {104, 108, 112, 116}
TITLE_CHART_IDX = {105, 109, 113, 117}
MAX_SLIDES = 15

# palavras que aparecem sem acento em textos digitados às pressas (lista conservadora, sem falso positivo comum)
SEM_ACENTO = {
    "eh": "é", "nao": "não", "sao": "são", "estao": "estão", "tambem": "também", "ja": "já", "ate": "até",
    "dolar": "dólar", "ultimos": "últimos", "ultimo": "último", "ciclica": "cíclica", "especulacao": "especulação",
    "capitalizacao": "capitalização", "regulacao": "regulação", "transacoes": "transações", "diarias": "diárias",
    "diarios": "diários", "liquida": "líquida", "espaco": "espaço", "acoes": "ações", "dominancia": "dominância",
    "variacao": "variação", "preco": "preço", "apos": "após", "continuara": "continuará", "analise": "análise",
    "negociacao": "negociação", "participacao": "participação", "custodia": "custódia", "volatil": "volátil",
    "mercadologica": "mercadológica", "politica": "política", "economica": "econômica", "historico": "histórico",
}
ESTRANGEIROS = ["stablecoins", "stablecoin", "halving", "perps", "inflows", "outflows", "market cap", "spot",
                "treasury companies", "memecoins", "wash trading", "enforcement"]


def _lower_words(t: str) -> list[str]:
    return re.findall(r"[A-Za-zÀ-ÿ$]+", t)


def com_pass(path: Path, slides: list[int] | None) -> dict:
    """Abre no PowerPoint e coleta, por slide, as caixas de texto (linhas e área real) e os gráficos."""
    import win32com.client
    app = win32com.client.Dispatch("PowerPoint.Application")
    app.DisplayAlerts = 1  # ppAlertsNone
    out = {"abriu": False, "erro": None, "slides": {}}
    try:
        pres = app.Presentations.Open(str(path.resolve()), ReadOnly=-1, Untitled=0, WithWindow=0)
    except Exception as e:  # noqa: BLE001
        out["erro"] = str(e)
        return out
    out["abriu"] = True
    try:
        for i in range(1, pres.Slides.Count + 1):
            if slides and i not in slides:
                continue
            items = []
            for sh in pres.Slides(i).Shapes:
                d = {"nome": sh.Name, "x": sh.Left / 72, "y": sh.Top / 72, "w": sh.Width / 72, "h": sh.Height / 72,
                     "grafico": sh.HasChart == -1, "placeholder": sh.Type == 14, "idx": None}
                if d["placeholder"]:
                    try:
                        d["tipo_ph"] = int(sh.PlaceholderFormat.Type)
                    except Exception:  # noqa: BLE001
                        pass
                if sh.HasTextFrame == -1:
                    tr = sh.TextFrame.TextRange
                    d["texto"] = tr.Text
                    if tr.Text.strip():
                        d["linhas"] = tr.Lines().Count
                        d["fonte_pt"] = tr.Font.Size
                        d["bx"], d["by"] = tr.BoundLeft / 72, tr.BoundTop / 72
                        d["bw"], d["bh"] = tr.BoundWidth / 72, tr.BoundHeight / 72
                items.append(d)
            out["slides"][i] = items
    finally:
        pres.Close()
        try:
            if app.Presentations.Count == 0:
                app.Quit()
        except Exception:  # noqa: BLE001
            pass
    return out


def chart_checks(z: zipfile.ZipFile, chart_part: str) -> list[tuple[str, str, str]]:
    """(severidade, checagem, detalhe) para um gráfico."""
    res = []
    x = etree.fromstring(z.read(chart_part.lstrip("/")))
    rels_name = chart_part.lstrip("/").replace("charts/", "charts/_rels/") + ".rels"
    if rels_name in z.namelist():
        rels = z.read(rels_name).decode("utf8")
        if 'TargetMode="External"' in rels:
            res.append(("FALHA", "D vínculo externo", "planilha aponta para arquivo externo, não embutida"))
    if x.find(".//c:externalData", NS) is None:
        res.append(("FALHA", "D planilha", "sem planilha (externalData)"))
    # eixo de categorias com datas em texto
    for ser in x.iter("{%s}ser" % NS["c"]):
        cat = ser.find("c:cat", NS)
        if cat is None:
            continue
        sc = cat.find(".//c:strCache", NS)
        if sc is not None:
            vals = [p.findtext("c:v", namespaces=NS) or "" for p in sc.findall("c:pt", NS)][:20]
            if vals and sum(bool(re.match(r"^\d{1,4}[-/]\d{1,2}([-/]\d{1,4})?$", v)) for v in vals) >= len(vals) * 0.8:
                res.append(("FALHA", "E eixo de data", "categorias são datas em texto (eixo de categoria em vez de data)"))
        break
    if x.find(".//c:catAx", NS) is not None:
        fc = x.findtext(".//c:cat//c:numCache/c:formatCode", namespaces=NS) or ""
        fc_sem_literais = re.sub(r'"[^"]*"|\\.', "", fc)     # 0"d" é número com sufixo, não data
        if re.search(r"[ymd]", fc_sem_literais.lower()) and "General" not in fc:
            res.append(("FALHA", "E eixo de data", f"datas numéricas em eixo de categoria (catAx, formato {fc})"))
    # fontes dos eixos e legenda
    tamanhos = set()
    for tag in ("c:catAx", "c:dateAx", "c:valAx", "c:legend"):
        for ax in x.iter("{%s}%s" % (NS["c"], tag.split(":")[1])):
            if ax.find("c:delete", NS) is not None and ax.find("c:delete", NS).get("val") == "1":
                continue
            d = ax.find("c:txPr//a:defRPr", NS)
            if d is not None and d.get("sz"):
                tamanhos.add(int(d.get("sz")) / 100)
    if tamanhos and tamanhos != {10.0}:
        res.append(("AVISO", "F tamanho de fonte", f"eixos/legenda em {sorted(tamanhos)} pt (padrão: 10 pt)"))
    atd = x.find(".//c:autoTitleDeleted", NS)
    if x.find("c:chart/c:title", NS) is not None and not (atd is not None and atd.get("val") == "1"):
        res.append(("FALHA", "F título interno", "gráfico com título interno (o título vai no placeholder)"))
    return res


def overlap(a, b, tol=0.02) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    w = min(ax + aw, bx + bw) - max(ax, bx)
    h = min(ay + ah, by + bh) - max(ay, by)
    return w * h if (w > tol and h > tol) else 0.0


def load_specs() -> dict[int, dict]:
    specs = {}
    for p in (ROOT / "slides").glob("[0-9][0-9]-*/spec.yaml"):
        s = yaml.safe_load(p.read_text(encoding="utf-8"))
        s["_dir"] = p.parent
        specs[int(s["slide"])] = s
    return specs


def run(deck: Path, slides: list[int] | None, render_png: bool) -> dict:
    prs = Presentation(str(deck))
    z = zipfile.ZipFile(deck)
    specs = load_specs()
    fontes_yaml = yaml.safe_load((ROOT / "fontes.yaml").read_text(encoding="utf-8")) if (ROOT / "fontes.yaml").exists() else {}
    com = com_pass(deck, slides)
    achados: list[dict] = []

    def add(n, sev, chk, det):
        achados.append({"slide": n, "severidade": sev, "checagem": chk, "detalhe": det})

    if not com["abriu"]:
        add(0, "FALHA", "A abertura", f"o PowerPoint não abriu o arquivo sem reparo: {com['erro']}")
    titulos = []
    for n, slide in enumerate(prs.slides, start=1):
        titulo = next((s.text_frame.text for s in slide.placeholders if s.placeholder_format.idx == 100), "")
        titulos.append(titulo)
        if slides and n not in slides:
            continue
        layout = slide.slide_layout.name
        is_conteudo = "graficos" in layout.lower()
        is_fontes = titulo.strip().lower() == "fontes"
        spec = specs.get(n)
        # D, E, F: gráficos
        charts = [s for s in slide.shapes if getattr(s, "has_chart", False) and s.has_chart]
        for ch in charts:
            for sev, chk, det in chart_checks(z, str(ch.chart.part.partname)):
                add(n, sev, chk, f"{ch.name}: {det}")
        # B, C: texto real (PowerPoint)
        items = com["slides"].get(n, [])
        by_name = {}
        for s in slide.shapes:
            by_name.setdefault(s.name, []).append(s)
        textos, graficos = [], []
        for d in items:
            shp = (by_name.get(d["nome"]) or [None]).pop(0) if by_name.get(d["nome"]) else None
            idx = shp.placeholder_format.idx if (shp is not None and shp.is_placeholder) else None
            d["idx"] = idx
            if d["grafico"]:
                graficos.append(d)
            elif d.get("linhas"):
                textos.append(d)
                limite = 3
                for b in (spec or {}).get("blocos", []):    # exceção aprovada pelo Rodrigo: texto.max_linhas no spec
                    t_b = "".join(r["t"] for r in (b.get("texto") or {}).get("runs", []))
                    if t_b and d["texto"].strip().startswith(t_b[:40]):
                        limite = int((b.get("texto") or {}).get("max_linhas", 3))
                if idx in BODY_IDX and d["linhas"] > limite:
                    add(n, "FALHA", f"B texto > {limite} linhas", f"placeholder {idx}: {d['linhas']} linhas: {d['texto'][:60]!r}…")
                elif idx in BODY_IDX and d["linhas"] > 3:
                    add(n, "AVISO", "B exceção de linhas", f"placeholder {idx}: {d['linhas']} linhas (exceção aprovada no spec)")
                if idx == 101 and d["linhas"] > 1 and is_conteudo:
                    add(n, "AVISO", "B subtítulo", f"subtítulo em {d['linhas']} linhas")
                if idx in TITLE_CHART_IDX and d["linhas"] > 1:
                    add(n, "AVISO", "B título do gráfico", f"placeholder {idx} em {d['linhas']} linhas")
        for t in textos:
            alt = t["linhas"] * 1.2 * (t.get("fonte_pt") or 12) / 72
            if t["bh"] > alt:   # a BoundHeight inclui espaçamento de parágrafo abaixo do texto: usa a altura das linhas
                t["bh"] = alt
        for i, t in enumerate(textos):
            rt = (t["bx"], t["by"], t["bw"], t["bh"])
            for g in graficos:
                if t["idx"] is None:
                    continue  # anotações desenhadas sobre o gráfico (colchetes, rótulos) são intencionais
                a = overlap(rt, (g["x"], g["y"], g["w"], g["h"]))
                if a > 0.01:
                    add(n, "FALHA", "C sobreposição", f"texto do placeholder {t['idx']} invade o gráfico {g['nome']!r} ({a:.2f} pol²)")
            for u in textos[i + 1:]:
                if t["idx"] is None or u["idx"] is None:
                    continue
                a = overlap(rt, (u["bx"], u["by"], u["bw"], u["bh"]))
                if a > 0.02:
                    add(n, "FALHA", "C sobreposição", f"textos dos placeholders {t['idx']} e {u['idx']} se sobrepõem ({a:.2f} pol²)")
        # G: placeholders vazios em slide montado
        if spec and spec.get("status") in ("montado", "aprovado"):
            vazios = [s.placeholder_format.idx for s in slide.placeholders
                      if s.has_text_frame and not s.text_frame.text.strip() and s.placeholder_format.idx not in (118,)]
            for v in vazios:
                add(n, "FALHA", "G placeholder vazio", f"placeholder {v} vazio em slide {spec['status']}")
        elif is_conteudo and not is_fontes:
            vazios = [s.placeholder_format.idx for s in slide.placeholders
                      if s.has_text_frame and not s.text_frame.text.strip() and s.placeholder_format.idx in BODY_IDX | {101}]
            if vazios:
                add(n, "AVISO", "G placeholder vazio", f"slide sem spec com placeholders vazios: {vazios}")
        # H: rodapé de fontes
        if charts:
            rod = next((s.text_frame.text for s in slide.placeholders if s.placeholder_format.idx == 119), "")
            if not rod.strip().startswith("Fontes:"):
                add(n, "FALHA", "H fontes", "rodapé de fontes vazio")
            elif not re.search(r"\d{2}/\d{2}/\d{4}", rod):
                add(n, "FALHA", "H fontes", f"rodapé sem data de consulta: {rod!r}")
            if f"slide_{n:02d}" not in (fontes_yaml or {}):
                add(n, "AVISO", "H fontes.yaml", "slide sem fontes registradas em fontes.yaml (slide de fontes ficará incompleto)")
        # I: números do texto
        if spec:
            pesquisa = ""
            for f in ("research.md",):
                fp = spec["_dir"] / f
                if fp.exists():
                    pesquisa += fp.read_text(encoding="utf-8")
            for b in spec.get("blocos", []):
                txt = "".join(r["t"] for r in (b.get("texto") or {}).get("runs", []))
                if not b.get("fatos_do_grafico") and not pesquisa:
                    if re.search(r"\d", txt):
                        add(n, "AVISO", "I fatos não calculados", f"bloco {b['id']}: spec sem fatos nem pesquisa; rodar spec_tool facts")
                    continue
                fatos = yaml.safe_dump(b.get("fatos_do_grafico", []), allow_unicode=True)
                for num in re.findall(r"\d+(?:,\d+)?", txt):
                    if num not in fatos and num not in pesquisa:
                        add(n, "FALHA", "I número sem origem", f"bloco {b['id']}: {num} não está nos fatos nem na pesquisa")
        # J: ortografia e itálico
        for s in slide.shapes:
            if not s.has_text_frame:
                continue
            texto = s.text_frame.text
            for i_w, w in enumerate(_lower_words(texto)):
                if w.lower() == "custodia" and re.search(r"\b(?:Coinbase|que|ela|ele|[A-Z]\w+)\s+custodia\b", texto):
                    continue                    # verbo custodiar ("a Coinbase custodia"): sem acento
                if w.lower() in SEM_ACENTO:
                    add(n, "FALHA", "J acentuação", f"{w!r} → {SEM_ACENTO[w.lower()]!r} em {s.name!r}")
            if re.search(r"(?<!S)U\$", texto):
                add(n, "FALHA", "J moeda", f"'U$' em vez de 'US$' em {s.name!r}")
            for p in s.text_frame.paragraphs:
                for r in p.runs:
                    for termo in ESTRANGEIROS:
                        if re.search(rf"\b{termo}\b", r.text, re.I) and not r.font.italic:
                            add(n, "AVISO", "J itálico", f"{termo!r} sem itálico em {s.name!r}")
    # K: total de slides
    n_fontes = sum(1 for t in titulos if t.strip().lower() == "fontes")
    total = len(titulos) - n_fontes
    if total > MAX_SLIDES:
        add(0, "FALHA", "K total de slides", f"{total} slides além do de fontes (máximo {MAX_SLIDES})")
    if n_fontes == 0:
        add(0, "AVISO", "K slide de fontes", "o deck ainda não tem slide de fontes (tools/fontes_slide.py)")
    rep = {"deck": str(deck.relative_to(ROOT) if deck.is_relative_to(ROOT) else deck), "quando": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "slides": len(titulos), "titulos": titulos, "achados": achados,
           "falhas": sum(a["severidade"] == "FALHA" for a in achados),
           "avisos": sum(a["severidade"] == "AVISO" for a in achados)}
    if render_png:
        from render import render
        out = ROOT / "deck" / "build" / "qa" / Path(deck).stem
        render(deck, out, slides=slides, quiet=True)
        rep["png"] = str(out.relative_to(ROOT))
    return rep


def write_report(rep: dict) -> Path:
    out = ROOT / "deck" / "build" / "qa"
    out.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    md = out / f"qa-{stamp}.md"
    L = [f"# Conferência do deck ({rep['quando']})", "", f"- Deck: `{rep['deck']}`", f"- Slides: {rep['slides']}",
         f"- **Falhas: {rep['falhas']} · Avisos: {rep['avisos']}**"]
    if rep.get("png"):
        L.append(f"- PNGs: `{rep['png']}`")
    L += ["", "| Slide | Título | Falhas | Avisos |", "|---|---|---|---|"]
    for i, t in enumerate(rep["titulos"], start=1):
        f = sum(a["slide"] == i and a["severidade"] == "FALHA" for a in rep["achados"])
        w = sum(a["slide"] == i and a["severidade"] == "AVISO" for a in rep["achados"])
        L.append(f"| {i} | {t.replace(chr(10), ' ').strip() or '(sem título)'} | {f} | {w} |")
    L += ["", "## Achados", "", "| Slide | Severidade | Checagem | Detalhe |", "|---|---|---|---|"]
    for a in sorted(rep["achados"], key=lambda a: (a["slide"], a["severidade"] != "FALHA", a["checagem"])):
        L.append(f"| {a['slide'] or 'deck'} | {a['severidade']} | {a['checagem']} | {a['detalhe'].replace('|', '/')} |")
    md.write_text("\n".join(L) + "\n", encoding="utf-8")
    md.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return md


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", nargs="?", default=None)
    ap.add_argument("--slides", default=None)
    ap.add_argument("--sem-render", action="store_true")
    a = ap.parse_args(argv)
    deck = Path(a.deck).resolve() if a.deck else latest_deck()
    slides = [int(x) for x in a.slides.split(",")] if a.slides else None
    rep = run(deck, slides, not a.sem_render)
    md = write_report(rep)
    print(f"{rep['deck']}: {rep['falhas']} falha(s), {rep['avisos']} aviso(s) → {md.relative_to(ROOT)}")
    for i, t in enumerate(rep["titulos"], start=1):
        f = [a for a in rep["achados"] if a["slide"] == i]
        if f:
            print(f"  slide {i} ({t.strip()[:30]}): " + "; ".join(f"{x['severidade'][0]} {x['checagem']}" for x in f[:8])
                  + (" …" if len(f) > 8 else ""))
    for x in [a for a in rep["achados"] if a["slide"] == 0]:
        print(f"  deck: {x['severidade']} {x['checagem']}: {x['detalhe']}")
    return 1 if rep["falhas"] else 0


if __name__ == "__main__":
    sys.exit(main())
