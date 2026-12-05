"""Coletor dos dados abertos de criptoativos da Receita Federal (PDF mensal em gov.br).

Relatório nº 1: valor mensal das operações declaradas, em milhões de R$, por canal:
  com uso de exchanges no exterior (PF, PJ, subtotal) · sem o uso de exchanges (PF, PJ, subtotal) ·
  exchanges no Brasil · total geral.

Saída (R$ bi, mês rotulado pelo último dia): data, exterior_bi, sem_exchange_bi, brasil_bi, total_bi, fora_pct
(fora_pct = (exterior + sem exchange) / total), com cabeçalho de proveniência.

Uso:
    python tools/fetchers/receita.py --url <pdf> --out slides/05-regulacao/data/g3_clean.csv [--inicio 2020-10]
O PDF baixado fica em data/receita_<data>.pdf ao lado da saída (é dado, não código).
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import USER_AGENT, write_csv_prov  # noqa: E402

URL_PADRAO = ("https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/declaracoes-e-demonstrativos/"
              "criptoativos/arquivos/criptoativos_dados_abertos_20260826.pdf")
FONTE = "Receita Federal do Brasil, dados abertos de criptoativos (Relatório nº 1)"
NUM = r"-?\d{1,3}(?:\.\d{3})*,\d{2}"
LINHA = re.compile(rf"^\s*(\d{{2}})/(\d{{4}})\s+((?:{NUM}\s+){{7}}{NUM})\s*$")


def br(x: str) -> float:
    return float(x.replace(".", "").replace(",", "."))


def baixar(url: str, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        destino.write_bytes(r.read())
    return destino


def relatorio1(pdf: Path) -> pd.DataFrame:
    import pypdf
    r = pypdf.PdfReader(str(pdf))
    rows, dentro = [], False
    for page in r.pages:
        t = page.extract_text() or ""
        if "Relatório nº 1" in t:
            dentro = True
        if "Relatório nº 2" in t:
            break
        if not dentro:
            continue
        for line in t.splitlines():
            m = LINHA.match(line)
            if not m:
                continue
            mes, ano, nums = m.group(1), m.group(2), [br(x) for x in m.group(3).split()]
            ext_pf, ext_pj, ext, sem_pf, sem_pj, sem, bra, tot = nums
            rows.append({"mes": f"{ano}-{mes}", "ext_pf": ext_pf, "ext_pj": ext_pj, "exterior": ext,
                         "sem_pf": sem_pf, "sem_pj": sem_pj, "sem_exchange": sem, "brasil": bra, "total": tot})
    if not rows:
        raise RuntimeError("Relatório nº 1 não encontrado no PDF")
    return pd.DataFrame(rows).drop_duplicates("mes").sort_values("mes").reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=URL_PADRAO)
    ap.add_argument("--pdf", default=None, help="usar um PDF já baixado")
    ap.add_argument("--inicio", default=None, help="primeiro mês (AAAA-MM)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    pdf = Path(a.pdf) if a.pdf else baixar(a.url, out.parent / ("receita_" + Path(a.url).stem.split("_")[-1] + ".pdf"))
    df = relatorio1(pdf)
    if a.inicio:
        df = df[df["mes"] >= a.inicio]
    res = pd.DataFrame({
        "data": (pd.PeriodIndex(df["mes"], freq="M").to_timestamp(how="end").normalize()).strftime("%Y-%m-%d"),
        "brasil_bi": df["brasil"] / 1000, "exterior_bi": df["exterior"] / 1000,
        "sem_exchange_bi": df["sem_exchange"] / 1000, "total_bi": df["total"] / 1000,
    })
    res["fora_pct"] = (res["exterior_bi"] + res["sem_exchange_bi"]) / res["total_bi"]
    write_csv_prov(res, out, {
        "fonte": FONTE, "url": a.url, "arquivo": pdf.name,
        "transformacao": "milhões de R$ -> R$ bi; mês rotulado no último dia; fora_pct = (exterior + sem exchange) / total",
        "coleta": "propria (fonte primária oficial)",
        "ressalva": "PF só declara operações fora de exchange brasileira acima de R$ 30 mil/mês; o canal exterior subestima o uso por pessoas físicas",
    })
    print(f"{out}: {len(res)} meses, {res['data'].iloc[0]} a {res['data'].iloc[-1]}; último total R$ {res['total_bi'].iloc[-1]:.1f} bi, "
          f"fora das exchanges brasileiras {res['fora_pct'].iloc[-1]:.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
