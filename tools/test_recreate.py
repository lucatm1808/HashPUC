"""test_recreate.py: aceite da Fase 2. Recria gráficos existentes com o chart_engine a partir dos dados
embutidos neles, em slides novos do deck original, e monta PNGs lado a lado (original × recriado).

Uso:
    python tools/test_recreate.py [--only chart2,chart6]

Saídas em deck/build/teste-fase2/: teste-fase2.pptx, slide-NN.png, compara-chartN.png, relatorio.txt
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.util import Inches

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from chart_engine import add_chart  # noqa: E402
from render import render  # noqa: E402

DATA = ROOT / "deck" / "build" / "charts-style" / "data"
OUT = ROOT / "deck" / "build" / "teste-fase2"
ORIG_PNG = ROOT / "deck" / "build" / "preview" / "Layout-Padrao-Hashathon"
DPI = 144  # 1920 px / 13.333 pol.

# (chart, slide original, posição x,y,w,h do original, spec, renomeações de colunas)
CASES = [
    dict(chart="chart2", slide=2, box=(7.28, 2.07, 5.87, 2.09), rename={"max_total_mcap_trilhoes_usd": "mcap"}, spec={
        "arquetipo": "linha_pontos",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
        "series": [{"coluna": "mcap", "nome": "Capitalização (US$ tri)", "cor": "accent1"}],
        "eixo_y": {"formato": "0.00", "min": 0, "max": 5, "passo": 0.5},
        "legenda": "nenhuma",
        "rotulos": [{"serie": "mcap", "pontos": [12, 24, 58, 105], "posicao": "t", "formato": "0.00"},
                    {"serie": "mcap", "pontos": [71, 114], "posicao": "b", "formato": "0.00"}],
        "anotacoes": [{"tipo": "colchete_queda", "serie": "mcap", "de": "2018-01-01", "ate": "2019-01-01"},
                      {"tipo": "colchete_queda", "serie": "mcap", "de": "2021-11-01", "ate": "2022-12-01"},
                      {"tipo": "colchete_queda", "serie": "mcap", "de": "2025-10-01", "ate": "2026-07-01"}],
    }),
    dict(chart="chart6", slide=3, box=(7.43, 4.93, 5.72, 2.17), rename={"Stablecoins (US$ bi)": "stable", "RWA total (US$ bi)": "rwa"}, spec={
        "arquetipo": "linha_dois_eixos",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
        "series": [{"coluna": "stable", "nome": "Stablecoins (US$ bi)", "cor": "accent1"},
                   {"coluna": "rwa", "nome": "RWA total (US$ bi)", "eixo": "secundario", "cor": "accent2"}],
        "eixo_y": {"formato": "#,##0", "min": 0, "max": 400, "passo": 100},
        "eixo_y2": {"formato": "#,##0", "min": 0, "max": 40, "passo": 10},
        "rotulos": [{"serie": "stable", "pontos": ["primeiro"], "posicao": "t", "formato": '"US$ "#,##0" bi"'},
                    {"serie": "stable", "pontos": ["ultimo"], "posicao": "l", "formato": '"US$ "#,##0" bi"'},
                    {"serie": "rwa", "pontos": ["primeiro", 20], "posicao": "t", "formato": '"US$ "0.0" bi"'},
                    {"serie": "rwa", "pontos": ["ultimo"], "posicao": "l", "formato": '"US$ "0.0" bi"'}],
    }),
    dict(chart="chart7", slide=3, box=(0.73, 1.98, 6.26, 2.24), rename={}, spec={
        "arquetipo": "linha_base100",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "days"},
        "series": [{"coluna": "BTC", "cor": "accent1"}, {"coluna": "Ouro", "cor": "accent2"}],
        "eixo_y": {"formato": "General", "log": 10, "min": 10},
        "rotulos": [{"serie": "BTC", "pontos": ["vale"], "posicao": "b", "formato": "0%", "fator": 0.01, "offset": -1},
                    {"serie": "BTC", "pontos": ["ultimo"], "posicao": "t", "formato": '0.0"x"', "fator": 0.01},
                    {"serie": "Ouro", "pontos": ["ultimo"], "posicao": "b", "formato": '0.0"x"', "fator": 0.01}],
    }),
    dict(chart="chart11", slide=4, box=(7.43, 5.07, 5.72, 1.94), rename={"serie_": "USDC", "serie__2": "Binance", "serie__3": "Terra/Luna", "serie__4": "FTX"}, spec={
        "arquetipo": "linha_evento",
        "eixo_x": {"tipo": "numero", "formato": '0"d"', "passo_rotulos": 2},
        "series": [{"coluna": "USDC", "cor": "accent1"}, {"coluna": "Binance", "cor": "accent2"},
                   {"coluna": "Terra/Luna", "cor": "accent5"}, {"coluna": "FTX", "cor": "accent3"}],
        "eixo_y": {"formato": "0", "min": 60, "max": 140, "passo": 20},
        "rotulos": [{"serie": c, "pontos": ["ultimo"], "posicao": pos, "formato": "0%", "fator": 0.01, "offset": -1, "sinal": True}
                    for c, pos in (("USDC", "r"), ("Binance", "t"), ("Terra/Luna", "r"), ("FTX", "b"))],
    }),
    dict(chart="chart1", slide=2, box=(0.83, 1.87, 5.94, 2.31), rename={"serie_": "Outros"}, spec={
        "arquetipo": "empilhado_100",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
        "series": [{"coluna": "BTC", "cor": "accent2"}, {"coluna": "ETH", "cor": "eth"},
                   {"coluna": "Stablecoins", "cor": "stable"}, {"coluna": "Outros", "cor": "outros"}],
        "eixo_y": {"formato": "0%", "min": 0, "max": 1, "passo": 0.2},
    }),
    dict(chart="chart8", slide=4, box=(0.90, 2.06, 6.01, 2.22), rename={}, spec={
        "arquetipo": "empilhado_100",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "days"},
        "series": [{"coluna": "Binance", "cor": "accent1", "tipo": "coluna"}, {"coluna": "DEXs", "cor": "accent2", "tipo": "coluna"}],
        "eixo_y": {"formato": "0%", "min": 0, "max": 1, "passo": 0.2},
        "rotulos": [{"serie": "Binance", "pontos": [3, 255], "posicao": "ctr", "formato": "0%", "modo": "participacao", "cor": "bg1"},
                    {"serie": "DEXs", "pontos": [3, 255], "posicao": "inEnd", "formato": "0%", "modo": "participacao", "cor": "bg1"}],
    }),
    dict(chart="chart4", slide=3, box=(1.05, 4.99, 6.00, 2.11), rename={"Último valor (mi)": "receita"}, spec={
        "arquetipo": "colunas_rotulo",
        "eixo_x": {"tipo": "texto"},
        "series": [{"coluna": "receita", "nome": "Receita 30d (US$ mi)", "cor": "accent1"}],
        "eixo_y": {"formato_rotulo": '"US$ "#,##0" mi"'},
    }),
    dict(chart="chart13", slide=6, box=(0.99, 2.31, 6.00, 1.86), rename={"serie_": "btc", "serie__2": "mnav"}, spec={
        "arquetipo": "area_linha",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
        "series": [{"coluna": "btc", "nome": "BTC acumulado (mi)", "tipo": "area", "eixo": "secundario", "cor": "accent2_claro"},
                   {"coluna": "mnav", "nome": "mNAV", "tipo": "linha", "cor": "accent1"}],
        "eixo_y": {"formato": '0"x"', "min": 0, "max": 4, "passo": 1},
        "eixo_y2": {"formato": "0.00,,", "min": 0, "max": 1000000, "passo": 250000},
        "rotulos": [{"serie": "mnav", "pontos": [2], "posicao": "t", "formato": '0.00"x"'},
                    {"serie": "mnav", "pontos": ["pico"], "posicao": "r", "formato": '0.00"x"'},
                    {"serie": "mnav", "pontos": ["ultimo"], "posicao": "b", "formato": '0.00"x"'},
                    {"serie": "btc", "pontos": ["ultimo"], "posicao": "t", "formato": '0," mil"'}],
    }),
    dict(chart="chart10", slide=4, box=(1.06, 5.07, 6.00, 1.94), rename={"USDT (US$ bi)": "usdt", "USDC (US$ bi)": "usdc", "serie_": "strategy"}, spec={
        "arquetipo": "coluna_linha",
        "eixo_x": {"tipo": "data", "formato": "yyyy", "unidade_base": "months"},
        "series": [{"coluna": "usdt", "nome": "USDT (US$ bi)", "cor": "stable", "empilhado": "normal"},
                   {"coluna": "usdc", "nome": "USDC (US$ bi)", "cor": "usdc", "empilhado": "normal"},
                   {"coluna": "strategy", "nome": "BTC da Strategy (% da oferta)", "tipo": "linha", "eixo": "secundario", "cor": "accent2"}],
        "eixo_y": {"formato": "#,##0", "min": 0, "max": 500, "passo": 100},
        "eixo_y2": {"formato": "0%", "min": 0, "max": 0.05, "passo": 0.01},
        "rotulos": [{"serie": "usdc", "pontos": [50], "posicao": "inEnd", "formato": '"US$ "#,##0" bi"', "modo": "acumulado"},
                    {"serie": "strategy", "pontos": ["primeiro", "ultimo"], "posicao": "t", "formato": "0.0%"}],
    }),
    dict(chart="chart14", slide=6, box=(7.43, 2.31, 5.72, 1.86), rename={"serie__2": "dex"}, spec={
        "arquetipo": "coluna_linha",
        "eixo_x": {"tipo": "numero", "formato": '\\+0"d";\\-0"d";0"d"', "passo_rotulos": 20},
        "series": [{"coluna": "dex", "nome": "DEXs", "tipo": "linha", "cor": "accent1", "espessura": 1.75}],
        "eixo_y": {"formato": '0"%"', "min": 0, "max": 25, "passo": 5},
        "legenda": "cima",
        "rotulos": [{"serie": "dex", "pontos": ["pico"], "posicao": "r", "formato": '0.0"%"'}],
        "anotacoes": [{"tipo": "evento", "x": 0, "rotulo": "Crash da FTX"},
                      {"tipo": "media", "serie": "dex", "de": -60, "ate": -1, "nome": "Média antes", "formato": '0.0"%"', "rotulo": None, "cor": "accent5"},
                      {"tipo": "media", "serie": "dex", "de": 1, "ate": 60, "nome": "Média depois", "formato": '0.0"%"', "rotulo": None, "cor": "accent2"}],
    }),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    a = ap.parse_args(argv)
    only = set(a.only.split(",")) if a.only else None
    OUT.mkdir(parents=True, exist_ok=True)
    prs = Presentation(str(ROOT / "deck" / "Layout-Padrao-Hashathon.pptx"))
    layout = next(l for l in prs.slide_layouts if l.name == "1_Quatro graficos")
    n0 = len(prs.slides)
    done = []
    report = []
    for case in CASES:
        if only and case["chart"] not in only:
            continue
        df = pd.read_csv(DATA / f"{case['chart']}.csv").rename(columns=case["rename"])
        slide = prs.slides.add_slide(layout)
        for ph in list(slide.placeholders):
            if ph.placeholder_format.idx == 100:
                ph.text = f"Teste {case['chart']} (original: slide {case['slide']})"
            elif ph.placeholder_format.idx != 100:
                ph._element.getparent().remove(ph._element)
        x, y, w, h = case["box"]
        try:
            add_chart(slide, case["spec"], df, x, y, w, h, name=f"novo_{case['chart']}")
            done.append((case, n0 + len(done) + 1))
            report.append(f"{case['chart']}: OK")
        except Exception as e:  # noqa: BLE001
            import traceback
            report.append(f"{case['chart']}: ERRO {e}\n{traceback.format_exc()}")
    out_pptx = OUT / "teste-fase2.pptx"
    prs.save(str(out_pptx))
    print("\n".join(report))
    (OUT / "relatorio.txt").write_text("\n".join(report), encoding="utf-8")
    if not done:
        return 1
    files = render(out_pptx, OUT, pdf=False, width=1920, slides=[n for _, n in done], quiet=True)
    # lado a lado
    for (case, n) in done:
        x, y, w, h = case["box"]
        box = (int(x * DPI) - 30, int(y * DPI) - 30, int((x + w) * DPI) + 30, int((y + h) * DPI) + 30)
        orig = Image.open(ORIG_PNG / f"slide-{case['slide']:02d}.png").crop(box)
        new = Image.open(OUT / f"slide-{n:02d}.png").crop(box)
        W, H = orig.size
        canvas = Image.new("RGB", (W * 2 + 30, H + 40), "white")
        canvas.paste(orig, (0, 40))
        canvas.paste(new, (W + 30, 40))
        d = ImageDraw.Draw(canvas)
        d.text((10, 10), f"ORIGINAL {case['chart']} (slide {case['slide']})", fill="black")
        d.text((W + 40, 10), f"RECRIADO pelo chart_engine ({case['spec']['arquetipo']})", fill="black")
        canvas.save(OUT / f"compara-{case['chart']}.png")
    print(f"{len(done)} gráficos recriados; comparações em {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
