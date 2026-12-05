"""data_validate.py: laudo de confiabilidade de um CSV limpo (plano, seção 4).

Camada A: integridade do arquivo (automática).
Camada B: coerência com a API pública do DefiLlama, 5 a 10 datas, tolerância 2%.
Camada C: fonte independente (CoinGecko automático quando a API gratuita cobre; âncoras manuais no config).
Veredito por coluna e geral: confiavel | ressalva | nao_confiavel. Grava gX_validacao.md (e .json).

Uso:
    python tools/data_validate.py validacao.yaml [--grafico t1] [--hoje 2026-11-16]

Config (YAML), um item por gráfico:
    t1:
      limpo: slides/_teste-llamaai/data/t1_clean.csv
      raw: slides/_teste-llamaai/data/t1_raw_llama.csv          # opcional: para casar nomes citados nas ressalvas
      resposta: slides/_teste-llamaai/data/t1_resposta_llama.md # opcional: lida para achar "proxy", "substitute"...
      frequencia: M          # D | W | M (sem ela, inferida)
      eventos: ["2022-11-08"]  # saltos nessas datas não contam como falha
      laudo: slides/_teste-llamaai/data/t1_validacao.md
      colunas:
        stable_bi:
          raw: "Total mcap (USD bn)"     # nome no CSV bruto
          metrica: stablecoins_total     # chave da camada B (fetchers/defillama.py) e C (fetchers/coingecko.py)
          metrica_c: stablecoins_total   # opcional, se a chave da camada C for diferente
          agregacao: last                # last | sum | mean, como a linha foi formada a partir de dados diários
          escala: 1e-9                   # valor do CSV = US$ × escala
          faixa: [1, 1000]               # ordem de grandeza esperada (falha fora dela)
          negativo: false
          permitir_constante: false      # trechos repetidos são reais (ex. BTC em caixa parado)?
          fecho_do_dia: false            # true: fechamento de d = valor da referência em d+1 (meia-noite UTC);
                                         # "misto": a fonte alterna entre d e d+1 (veredito no máximo "ressalva")
          base100: false                 # série indexada (base 100 no primeiro ponto)
          base100_abertura: false        # a base 100 usa o preço de abertura do primeiro dia
          tolerancia_c: 0.03
          explicacao_c: ""               # diferença de metodologia conhecida -> "ressalva" em vez de "nao_confiavel"
          ancoras_c:                     # pontos conferidos à mão em fonte independente
            - {data: 2026-10-31, valor: 294.1, fonte: "Tether + Circle", url: "https://..."}
      soma: {partes: [usdt, usdc], total: total, tolerancia: 0.01}   # opcional
      participacao: [binance_pct, dex_pct]                            # opcional: somam 1 (ou 100)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "fetchers"))
import coingecko  # noqa: E402
import defillama  # noqa: E402
from common import aggregate_at  # noqa: E402

TOL_B = 0.02
TOL_C = {  # plano, tabela 4.3 (pontos de partida)
    "price": 0.01, "total_mcap": 0.05, "btc_dominance": 0.05, "stablecoins_total": 0.03, "stablecoin": 0.03,
    "mcap": 0.03, "cex_volume": 0.15, "dex_volume_total": 0.15, "protocol_revenue": 0.15, "protocol_fees": 0.15,
    "chain_tvl": 0.15,
}
# métrica da camada B -> métrica da CoinGecko na camada C
C_MAP = {"stablecoins_total": "stablecoins_total", "price": "price", "stablecoin": None}
STABLE_GECKO = {"1": "tether", "2": "usd-coin"}
STALE_DAYS = {"D": 7, "W": 14, "M": 45}
CAVEAT_RE = re.compile(r"proxy|substitut|not an official|not official|approximat|estimat|couldn.t|could not|"
                       r"no stored series|not available|not in the warehouse|narrower scope", re.I)
ORDER = {"confiavel": 0, "ressalva": 1, "nao_confiavel": 2}

_cache: dict = {}


def _ref(source: str, metric: str, inicio: str) -> pd.Series | None:
    key = (source, metric)
    if key not in _cache:
        try:
            mod = defillama if source == "B" else coingecko
            _cache[key] = mod.fetch(metric, inicio)
        except Exception as e:  # noqa: BLE001
            _cache[key] = e
    r = _cache[key]
    return None if isinstance(r, Exception) else r


# ---------------------------------------------------------------- camada A

def infer_freq(dates: pd.Series) -> str:
    d = dates.diff().dt.days.dropna()
    m = float(d.median()) if len(d) else 1
    return "D" if m <= 1.5 else "W" if m <= 8 else "M"


def expected_count(first: pd.Timestamp, last: pd.Timestamp, freq: str) -> int:
    if freq == "D":
        return (last - first).days + 1
    if freq == "W":
        return (last - first).days // 7 + 1
    return (last.year - first.year) * 12 + last.month - first.month + 1


def layer_a(df: pd.DataFrame, cfg: dict, hoje: dt.date) -> tuple[list[dict], dict]:
    checks: list[dict] = []
    col_fail: dict[str, list[str]] = {c: [] for c in df.columns[1:]}

    def add(nome, status, detalhe, colunas=None):
        checks.append({"camada": "A", "check": nome, "status": status, "detalhe": detalhe, "colunas": colunas or []})
        if status == "falha":
            for c in (colunas or list(col_fail)):
                col_fail.setdefault(c, []).append(nome)

    first_col = df.columns[0]
    is_date = df[first_col].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$").all()
    freq = cfg.get("frequencia")
    if is_date:
        dates = pd.to_datetime(df[first_col])
        freq = freq or infer_freq(dates)
        dup = int(dates.duplicated().sum())
        add("datas sem duplicata", "ok" if dup == 0 else "falha", f"{dup} duplicada(s)")
        if not dates.is_monotonic_increasing:
            add("datas em ordem", "falha", "datas fora de ordem")
        u = dates.drop_duplicates().sort_values()
        exp = expected_count(u.iloc[0], u.iloc[-1], freq)
        if freq == "M":
            periods = u.dt.to_period("M")
            missing = exp - periods.nunique()
        elif freq == "W":
            missing = exp - len(u)
            bad = (u.diff().dt.days.dropna() % 7 != 0).sum()
            if bad:
                add("passo semanal", "falha", f"{bad} intervalo(s) que não são múltiplos de 7 dias")
        else:
            missing = exp - len(u)
        frac = missing / exp if exp else 0
        status = "ok" if missing <= 0 else ("falha" if frac > 0.05 else "aviso")
        add("continuidade", status, f"frequência {freq}; {max(missing, 0)} período(s) faltando de {exp} ({frac:.1%})")
        lag = (hoje - u.iloc[-1].date()).days
        lim = STALE_DAYS[freq]
        if cfg.get("serie_historica"):
            add("atualidade", "ok", f"última data {u.iloc[-1].date()} (série histórica fechada, sem exigência de atualidade)")
        else:
            add("atualidade", "ok" if lag <= lim else "falha", f"última data {u.iloc[-1].date()}, {lag} dia(s) de atraso (limite {lim})")
    else:
        add("datas", "ok", f"primeira coluna não é data ({first_col}); checagens de calendário não se aplicam")
        freq = freq or "D"

    eventos = {str(e) for e in cfg.get("eventos", [])}
    for c in df.columns[1:]:
        cc = (cfg.get("colunas") or {}).get(c, {})
        s = pd.to_numeric(df[c], errors="coerce")
        n_null = int(s.isna().sum())
        if n_null:
            st = "aviso" if n_null <= max(1, 0.01 * len(s)) else "falha"
            where = df.loc[s.isna(), first_col].astype(str).tolist()[:5]
            add("valores nulos", st, f"{n_null} nulo(s) em {c}: {where}", [c])
        else:
            add("valores nulos", "ok", f"{c}: nenhum", [c])
        v = s.dropna()
        if not cc.get("negativo", False):
            neg = int((v < 0).sum())
            add("negativos", "ok" if neg == 0 else "falha", f"{c}: {neg} negativo(s)", [c])
        vals = s.to_numpy()
        iso = [i for i in range(1, len(vals) - 1) if vals[i] == 0 and np.isfinite(vals[i - 1]) and np.isfinite(vals[i + 1])
               and vals[i - 1] != 0 and vals[i + 1] != 0]
        add("zeros isolados", "ok" if not iso else "falha",
            f"{c}: {len(iso)}" + (f" em {[str(df[first_col].iloc[i]) for i in iso[:5]]}" if iso else ""), [c])
        # picos isolados: resíduo contra a média dos vizinhos, medido em desvios robustos (MAD)
        spikes, jumps = [], []
        arr_v = v.to_numpy()
        if len(arr_v) > 10:
            resid = arr_v[1:-1] - (arr_v[:-2] + arr_v[2:]) / 2
            mad = np.median(np.abs(resid - np.median(resid))) * 1.4826
            if mad > 0:
                for k in np.where(np.abs(resid) > 10 * mad)[0]:
                    i = k + 1
                    up, down = arr_v[i] - arr_v[i - 1], arr_v[i + 1] - arr_v[i]
                    if np.sign(up) == -np.sign(down) and min(abs(up), abs(down)) >= 0.5 * max(abs(up), abs(down)) \
                            and abs(up) > 0.25 * max(abs(arr_v[i - 1]), 1e-12):
                        label = str(df[first_col].loc[v.index[i]])
                        if label not in eventos:
                            spikes.append(label)
        # saltos > 10 desvios-padrão da variação (desvio sem os 2 maiores movimentos, para não se autoabsorver)
        d = v.diff().dropna()
        if len(d) > 10:
            trimmed = d.drop(d.abs().nlargest(2).index)
            sd = trimmed.std()
            if sd:
                for i, x in d.items():
                    label = str(df[first_col].loc[i])
                    if abs(x - trimmed.mean()) > 10 * sd and label not in eventos and label not in spikes:
                        jumps.append(label)
        if spikes:
            add("saltos", "falha", f"{c}: pico isolado (> 10 desvios, volta no ponto seguinte) em {spikes[:5]}", [c])
        elif jumps:
            add("saltos", "aviso", f"{c}: salto > 10 desvios sem evento listado em {jumps[:5]}; conferir", [c])
        else:
            add("saltos", "ok", f"{c}: nenhum salto > 10 desvios", [c])
        # trechos repetidos ou perfeitamente lineares (sinal de interpolação)
        arr = v.to_numpy()
        rep = lin = 0
        if len(arr) >= 6:
            scale = max(abs(arr).max(), 1e-12)
            # tolerância da reta: o erro de arredondamento do próprio arquivo (casas decimais usadas)
            raw_txt = df[c].dropna().astype(str)
            decs = int(raw_txt.str.extract(r"\.(\d+)$")[0].str.len().fillna(0).max()) if len(raw_txt) else 0
            tol_lin = max(1e-9 * scale, 2.0 * 10 ** (-decs)) if decs <= 6 else 1e-9 * scale
            run_r = run_l = 1
            for i in range(1, len(arr)):
                run_r = run_r + 1 if arr[i] == arr[i - 1] else 1
                rep = max(rep, run_r)
                if i >= 2:
                    d2 = arr[i] - 2 * arr[i - 1] + arr[i - 2]
                    run_l = run_l + 1 if abs(d2) <= tol_lin and arr[i] != arr[i - 1] else 1
                    lin = max(lin, run_l)
        bad_rep = rep >= 5 and not cc.get("permitir_constante")
        bad_lin = lin >= 4  # 4 segundas diferenças nulas seguidas = 6 pontos em reta
        add("repetição/interpolação", "falha" if (bad_rep or bad_lin) else "ok",
            f"{c}: maior repetição {rep}, maior trecho linear {lin + 1 if lin else 0} pontos", [c])
        if cc.get("faixa"):
            lo, hi = (float(x) for x in cc["faixa"])
            out = int(((v < lo) | (v > hi)).sum())
            add("ordem de grandeza", "ok" if out == 0 else "falha",
                f"{c}: {out} valor(es) fora de [{lo}, {hi}] (mín {v.min():.4g}, máx {v.max():.4g})", [c])
    if cfg.get("soma"):
        sm = cfg["soma"]
        tot = pd.to_numeric(df[sm["total"]], errors="coerce")
        parts = sum(pd.to_numeric(df[p], errors="coerce") for p in sm["partes"])
        rel = ((parts - tot).abs() / tot.abs()).dropna()
        bad = int((rel > sm.get("tolerancia", 0.01)).sum())
        add("partes somam o todo", "ok" if bad == 0 else "falha", f"{bad} linha(s) com diferença acima da tolerância",
            sm["partes"] + [sm["total"]])
    if cfg.get("participacao"):
        cols = cfg["participacao"]
        tot = sum(pd.to_numeric(df[p], errors="coerce") for p in cols).dropna()
        alvo = 100 if tot.median() > 2 else 1
        bad = int(((tot - alvo).abs() > 0.01 * alvo).sum())
        add("participações somam 100%", "ok" if bad == 0 else "falha", f"{bad} linha(s) fora de {alvo} ± 1%", cols)
    return checks, {"freq": freq, "col_fail": col_fail, "is_date": bool(is_date)}


def caveat_columns(cfg: dict, base: Path) -> tuple[dict[str, str], list[str]]:
    """Colunas citadas em trechos de ressalva da resposta do LlamaAI ("proxy", "substitute"...)."""
    flagged: dict[str, str] = {}
    trechos: list[str] = []
    resp = cfg.get("resposta")
    if not resp or not (base / resp).exists():
        return flagged, trechos
    text = (base / resp).read_text(encoding="utf-8")
    for para in re.split(r"\n\s*\n|\n(?=[-*•]|\w+:)", text):
        if CAVEAT_RE.search(para):
            trechos.append(para.strip()[:300])
            for c, cc in (cfg.get("colunas") or {}).items():
                names = {c, str(cc.get("raw", "")).strip()}
                if any(n and n.lower() in para.lower() for n in names):
                    flagged[c] = para.strip()[:300]
    return flagged, trechos


# ---------------------------------------------------------------- camadas B e C

def pick_points(dates: list[dt.date], vals: list[float], n_rand: int = 4, seed: int = 7) -> list[int]:
    idx = [i for i, v in enumerate(vals) if v is not None and not math.isnan(v)]
    if not idx:
        return []
    pts = [idx[0], idx[-1], max(idx, key=lambda i: vals[i]), min(idx, key=lambda i: vals[i])]
    rnd = random.Random(seed)
    rest = [i for i in idx if i not in pts]
    pts += rnd.sample(rest, min(n_rand, len(rest)))
    out = []
    for i in pts:
        if i not in out:
            out.append(i)
    return out[:10]


def ref_at(ref, d, freq, agg, fecho_do_dia=False):
    """Valor de referência para a linha datada d. Com fecho_do_dia, o fechamento de d é o preço da meia-noite
    (UTC) de d+1, convenção das APIs diárias; no último dia disponível, usa d."""
    if fecho_do_dia and agg == "last":
        d1 = d + dt.timedelta(days=1)
        if d1 in ref.index:
            return float(ref.loc[d1])
    return aggregate_at(ref, d, freq, agg)


def compare(dates, vals, ref: pd.Series, idxs, freq, agg, escala, tol, fecho_do_dia=False, rotulo=""):
    rows = []
    for i in idxs:
        d = dates[i]
        if fecho_do_dia == "misto" and agg == "last":
            # a fonte mudou de convenção ao longo da série: aceita o valor de d ou de d+1, o que estiver mais perto
            cands = [x for x in (aggregate_at(ref, d, freq, agg), ref_at(ref, d, freq, agg, True)) if x is not None]
            r = min(cands, key=lambda x: abs(x * escala - vals[i])) if cands else None
        else:
            r = ref_at(ref, d, freq, agg, bool(fecho_do_dia))
        if r is None:
            continue
        rv = r * escala
        diff = (vals[i] - rv) / rv if rv else float("inf")
        rows.append({"data": d.isoformat(), "valor": vals[i], "referencia": rv, "diferenca": diff, "ok": abs(diff) <= tol,
                     "ponto": rotulo})
    return rows


def run_layers_bc(df, cfg, freq, base):
    out = {}
    first_col = df.columns[0]
    dates = [pd.Timestamp(x).date() for x in df[first_col]]
    inicio = (min(dates) - dt.timedelta(days=10)).isoformat()
    for c, cc in (cfg.get("colunas") or {}).items():
        vals = [None if pd.isna(x) else float(x) for x in pd.to_numeric(df[c], errors="coerce")]
        res = {"B": {"status": "indisponivel", "pontos": [], "fonte": None}, "C": {"status": "indisponivel", "pontos": [], "fonte": None}}
        metric = cc.get("metrica")
        agg = cc.get("agregacao", "last")
        esc = float(cc.get("escala", 1))
        fecho = cc.get("fecho_do_dia") or False
        # camada B: API pública do DefiLlama
        if metric and metric.split(":")[0] in ("stablecoins_total", "stablecoin", "dex_volume_total", "perps_volume_total",
                                                "dex_spot_mais_perps", "protocol_revenue", "protocol_fees",
                                                "chain_tvl", "price"):
            ref = _ref("B", metric, inicio)
            if ref is not None and cc.get("base100"):
                i0 = next(i for i, v in enumerate(vals) if v is not None)
                # base100_abertura: a base é o preço de abertura (meia-noite) do primeiro dia, e não o fechamento
                r0 = ref_at(ref, dates[i0], freq, agg, bool(fecho) and fecho != "misto" and not cc.get("base100_abertura"))
                esc = (vals[i0] / r0) if r0 else esc
            if ref is not None:
                rows = compare(dates, vals, ref, pick_points(dates, vals), freq, agg, esc, TOL_B, fecho)
                res["B"] = {"status": "passou" if rows and all(r["ok"] for r in rows) else ("falhou" if rows else "indisponivel"),
                            "pontos": rows, "fonte": f"DefiLlama API ({defillama.url_for(metric).split('?')[0]})", "tolerancia": TOL_B}
            else:
                res["B"]["detalhe"] = "API do DefiLlama não respondeu"
        # camada C: CoinGecko (janela de 365 dias ou só o dia de hoje)
        mc = cc.get("metrica_c")
        if mc is None and metric:
            kind, _, arg = metric.partition(":")
            if kind == "price":
                mc = metric
            elif kind == "stablecoins_total":
                mc = "stablecoins_total"
            elif kind == "stablecoin" and arg in STABLE_GECKO:
                mc = f"mcap:{STABLE_GECKO[arg]}"
        tol_c = float(cc.get("tolerancia_c", TOL_C.get((mc or metric or "").split(":")[0], 0.05)))
        rows_c = []
        if mc:
            refc = _ref("C", mc, inicio)
            if refc is not None:
                win = [i for i, d in enumerate(dates) if refc.index.min() <= d <= refc.index.max() and vals[i] is not None]
                if win:
                    sub_vals = [vals[i] if i in win else None for i in range(len(vals))]
                    idxs = pick_points(dates, sub_vals, n_rand=1)[:3] if len(win) > 1 else win
                    # garante o ponto mais recente dentro da janela
                    if win[-1] not in idxs:
                        idxs = [win[-1]] + idxs[:2]
                    esc_c = float(cc.get("escala", 1))
                    if cc.get("base100") and res["B"]["status"] != "indisponivel":
                        esc_c = esc  # mesma base da camada B (preço da data-base), já que as duas fontes concordam no preço
                    elif cc.get("base100"):
                        # a janela da fonte não alcança a data-base: reindexa no primeiro ponto da janela
                        # (confere o movimento relativo, não o nível)
                        r0 = ref_at(refc, dates[win[0]], freq, agg, bool(fecho) and fecho != "misto")
                        esc_c = vals[win[0]] / r0 if r0 else esc_c
                        idxs = [i for i in idxs if i != win[0]] or idxs
                    rows_c = compare(dates, vals, refc, idxs, freq, agg, esc_c, tol_c, fecho)
                res["C"]["fonte"] = f"CoinGecko ({coingecko.url_for(mc).split('?')[0]})"
                if not rows_c and len(refc) == 1 and cc.get("ancora_hoje"):
                    # fonte só tem o valor de hoje: compara com a última linha se ela tiver até 2 dias (métricas de estoque)
                    li = max(i for i, v in enumerate(vals) if v is not None)
                    gap = (refc.index[0] - dates[li]).days
                    if 0 <= gap <= 2:
                        rv = float(refc.iloc[0]) * esc
                        diff = (vals[li] - rv) / rv
                        rows_c.append({"data": dates[li].isoformat(), "valor": vals[li], "referencia": rv, "diferenca": diff,
                                       "ok": abs(diff) <= tol_c, "ponto": f"valor de hoje ({refc.index[0]}) na fonte"})
                if not rows_c and len(refc) == 1:
                    res["C"]["detalhe"] = (f"a CoinGecko gratuita só dá o valor de hoje ({refc.index[0]}); "
                                           f"o CSV termina em {dates[-1]}")
        for a in cc.get("ancoras_c") or []:
            d = pd.Timestamp(a["data"]).date()
            if d in dates:
                i = dates.index(d)
                diff = (vals[i] - a["valor"]) / a["valor"]
                rows_c.append({"data": d.isoformat(), "valor": vals[i], "referencia": a["valor"], "diferenca": diff,
                               "ok": abs(diff) <= tol_c, "ponto": f"âncora manual: {a.get('fonte', '')} {a.get('url', '')}".strip()})
        if rows_c:
            ok = all(r["ok"] for r in rows_c)
            res["C"].update({"status": "passou" if ok else "divergiu", "pontos": rows_c, "tolerancia": tol_c})
            if not res["C"]["fonte"]:
                res["C"]["fonte"] = "âncoras manuais"
        out[c] = res
    return out


# ---------------------------------------------------------------- veredito e laudo

def verdict(col: str, cc: dict, a_fail: list[str], bc: dict, proxy: str | None) -> tuple[str, str]:
    B, C = bc["B"]["status"], bc["C"]["status"]
    n_c = len(bc["C"]["pontos"])
    expl = (cc.get("explicacao_c") or "").strip()
    if a_fail:
        return "nao_confiavel", f"falhou na camada A ({', '.join(sorted(set(a_fail)))})"
    if proxy:
        if C == "passou" and n_c >= 3:
            return "ressalva", "o LlamaAI declarou proxy, mas a fonte independente confirma 3+ pontos"
        return "nao_confiavel", "o LlamaAI declarou que a coluna é um proxy/substituto e não há 3 pontos independentes que a confirmem"
    if B == "falhou":
        return "nao_confiavel", "diverge da API do DefiLlama acima de 2% (o LlamaAI alterou o dado)"
    if C == "divergiu":
        if expl:
            return "ressalva", f"diverge da fonte independente por metodologia conhecida: {expl}"
        return "nao_confiavel", "diverge da fonte independente sem explicação registrada"
    if B != "passou" and C == "passou" and str(bc["C"].get("fonte") or "").startswith("fonte primária"):
        if cc.get("ressalva"):
            return "ressalva", f"dado da {bc['C']['fonte']}; {cc['ressalva']}"
        return "confiavel", f"passa na camada A; dado lido direto da {bc['C']['fonte']}"
    if B == "passou" or C == "passou":
        why = " e ".join(x for x, ok in (("API do DefiLlama", B == "passou"), ("fonte independente", C == "passou")) if ok)
        if cc.get("fecho_do_dia") == "misto":
            return "ressalva", (f"confere com {why}, mas a fonte usa ora o preço da meia-noite do dia, ora o do dia seguinte; "
                                + (expl or "diferença de até um dia de variação por ponto"))
        return "confiavel", f"passa na camada A e confere com {why}"
    if expl:
        return "ressalva", f"sem conferência automática; {expl}"
    return "nao_confiavel", "métrica sem conferência possível na API do DefiLlama nem em fonte independente"


def validate_marcos(cfg: dict, base: Path, hoje: dt.date) -> dict:
    """Tabela de marcos (linha do tempo): data válida, jurisdição conhecida, rótulo e link em toda linha."""
    df = pd.read_csv(base / cfg["limpo"], comment="#")
    checks = []
    datas = pd.to_datetime(df["data"], errors="coerce")
    bad_d = df.loc[datas.isna(), "data"].tolist()
    checks.append({"camada": "A", "check": "datas válidas", "status": "ok" if not bad_d else "falha", "detalhe": f"inválidas: {bad_d}", "colunas": []})
    jur = set(cfg.get("jurisdicoes") or df["jurisdicao"].unique())
    bad_j = df.loc[~df["jurisdicao"].isin(jur), "jurisdicao"].tolist()
    checks.append({"camada": "A", "check": "jurisdições", "status": "ok" if not bad_j else "falha", "detalhe": f"{sorted(jur)}", "colunas": []})
    sem_url = df.loc[~df["url"].astype(str).str.startswith("http"), "marco"].tolist()
    checks.append({"camada": "C", "check": "fonte por marco", "status": "ok" if not sem_url else "falha",
                   "detalhe": f"{len(df) - len(sem_url)} de {len(df)} marcos com link" + (f"; sem link: {sem_url}" if sem_url else ""), "colunas": []})
    fut = df.loc[(datas.dt.date > hoje) & (df["pendente"] != 1), "marco"].tolist()
    checks.append({"camada": "A", "check": "futuro marcado como pendente", "status": "ok" if not fut else "falha",
                   "detalhe": f"marcos futuros sem pendente=1: {fut}" if fut else "ok", "colunas": []})
    dup = int(df.duplicated(["data", "jurisdicao"]).sum())
    checks.append({"camada": "A", "check": "marcos duplicados", "status": "ok" if dup == 0 else "falha", "detalhe": f"{dup}", "colunas": []})
    ok = all(c["status"] == "ok" for c in checks)
    v = "confiavel" if ok else "nao_confiavel"
    motivo = ("datas exatas conferidas na pesquisa (research.md), uma fonte com link por marco" if ok
              else "falha nas checagens da tabela de marcos")
    rows = [{"data": str(d), "valor": m, "referencia": u, "diferenca": 0.0, "ok": True, "ponto": j}
            for d, m, u, j in zip(df["data"], df["marco"], df["url"], df["jurisdicao"])]
    return {"arquivo": cfg["limpo"], "frequencia": "marcos", "hoje": hoje.isoformat(), "veredito": v,
            "colunas": {"marcos": {"veredito": v, "motivo": motivo, "B": {"status": "indisponivel", "pontos": []},
                                   "C": {"status": "passou" if ok else "divergiu", "pontos": rows, "fonte": "fontes por marco"}, "proxy": None}},
            "checks_a": checks, "ressalvas_llama": [], "plano_b": "não necessário" if ok else "corrigir a tabela"}


def validate(cfg: dict, base: Path, hoje: dt.date) -> dict:
    if cfg.get("tipo") == "marcos":
        return validate_marcos(cfg, base, hoje)
    df = pd.read_csv(base / cfg["limpo"], comment="#")
    checks, info = layer_a(df, cfg, hoje)
    proxies, trechos = caveat_columns(cfg, base)
    bc = run_layers_bc(df, cfg, info["freq"], base) if info["is_date"] else {}
    cols = {}
    for c in df.columns[1:]:
        cc = (cfg.get("colunas") or {}).get(c, {})
        r = bc.get(c, {"B": {"status": "indisponivel", "pontos": []}, "C": {"status": "indisponivel", "pontos": []}})
        if c not in (cfg.get("colunas") or {}):
            continue
        if cc.get("fonte_oficial") and r["C"]["status"] == "indisponivel":
            # o CSV veio da própria fonte primária (órgão oficial ou pesquisa que é a referência da métrica):
            # a conferência é a integridade da extração (camada A) mais as âncoras registradas, se houver
            r["C"] = {"status": "passou", "pontos": r["C"].get("pontos", []), "tolerancia": None,
                      "fonte": f"fonte primária: {cc['fonte_oficial']}",
                      "detalhe": cc.get("conferencia_extracao", "dado lido direto da fonte primária")}
        v, why = verdict(c, cc, info["col_fail"].get(c, []) + [ch["check"] for ch in checks
                                                                 if ch["status"] == "falha" and not ch["colunas"]],
                         r, proxies.get(c))
        cols[c] = {"veredito": v, "motivo": why, "B": r["B"], "C": r["C"], "proxy": proxies.get(c)}
    geral = max((x["veredito"] for x in cols.values()), key=lambda v: ORDER[v], default="nao_confiavel")
    return {"arquivo": cfg["limpo"], "frequencia": info["freq"], "hoje": hoje.isoformat(), "veredito": geral,
            "colunas": cols, "checks_a": checks, "ressalvas_llama": trechos,
            "plano_b": "acionar (seção 4.5)" if geral == "nao_confiavel" else "não necessário"}


def fmt(x):
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:,.4g}".replace(",", " ")
    return str(x)


def write_laudo(rep: dict, path: Path, nome: str) -> None:
    L = [f"# Laudo de validação: {nome}", "",
         f"- Arquivo: `{rep['arquivo']}`", f"- Frequência: {rep['frequencia']}", f"- Data da validação: {rep['hoje']}",
         f"- **Veredito geral: {rep['veredito']}**", f"- Plano B: {rep['plano_b']}", "",
         "## Veredito por coluna", "", "| Coluna | Veredito | Motivo |", "|---|---|---|"]
    for c, r in rep["colunas"].items():
        L.append(f"| {c} | **{r['veredito']}** | {r['motivo']} |")
    L += ["", "## Camada A: integridade", "", "| Checagem | Status | Detalhe |", "|---|---|---|"]
    for ch in rep["checks_a"]:
        L.append(f"| {ch['check']} | {ch['status']} | {ch['detalhe']} |")
    for c, r in rep["colunas"].items():
        for camada, titulo in (("B", "coerência com a API do DefiLlama"), ("C", "fonte independente")):
            x = r[camada]
            L += ["", f"## Camada {camada} ({titulo}): {c}", "",
                  f"Status: **{x['status']}**" + (f" · fonte: {x.get('fonte')}" if x.get("fonte") else "")
                  + (f" · tolerância {x.get('tolerancia'):.0%}" if x.get("tolerancia") else "")
                  + (f" · {x.get('detalhe')}" if x.get("detalhe") else "")]
            if x["pontos"]:
                L += ["", "| Data | Valor no CSV | Referência | Diferença | OK | Origem |", "|---|---|---|---|---|---|"]
                for p in x["pontos"]:
                    L.append(f"| {p['data']} | {fmt(p['valor'])} | {fmt(p['referencia'])} | {p['diferenca']:+.2%} | "
                             f"{'sim' if p['ok'] else '**não**'} | {p.get('ponto', '')} |")
    if rep["ressalvas_llama"]:
        L += ["", "## Ressalvas declaradas pelo LlamaAI", ""] + [f"> {t}" for t in rep["ressalvas_llama"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--grafico", default=None)
    ap.add_argument("--hoje", default=None)
    a = ap.parse_args(argv)
    hoje = dt.date.fromisoformat(a.hoje) if a.hoje else dt.date.today()
    conf = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    rc = 0
    for nome, cfg in conf.items():
        if a.grafico and nome != a.grafico:
            continue
        rep = validate(cfg, ROOT, hoje)
        laudo = ROOT / cfg.get("laudo", Path(cfg["limpo"]).with_name(Path(cfg["limpo"]).stem.replace("_clean", "") + "_validacao.md"))
        write_laudo(rep, laudo, nome)
        cols = "; ".join(f"{c}={r['veredito']}" for c, r in rep["colunas"].items())
        fails = [f"{ch['check']}" for ch in rep["checks_a"] if ch["status"] == "falha"]
        print(f"{nome}: {rep['veredito'].upper()}  [{cols}]" + (f"  falhas A: {fails}" if fails else ""))
        for c, r in rep["colunas"].items():
            print(f"    {c}: B={r['B']['status']} ({len(r['B']['pontos'])} pts)  C={r['C']['status']} ({len(r['C']['pontos'])} pts)  -> {r['motivo']}")
        print(f"    laudo: {laudo.relative_to(ROOT)}")
        if rep["veredito"] == "nao_confiavel":
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
