"""spec_tool.py: estado de cada slide (spec.yaml) para o fluxo /slide, retomável pelo campo `status`.

Comandos:
    python tools/spec_tool.py init 5                 # cria slides/05-regulacao/spec.yaml a partir do case e do deck
    python tools/spec_tool.py status [5]             # status de todos os slides (ou de um) e a próxima etapa
    python tools/spec_tool.py set-status 5 dados     # avança o status (só transições válidas; --forcar para voltar)
    python tools/spec_tool.py facts 5                # calcula os fatos de cada gráfico a partir do CSV limpo
    python tools/spec_tool.py fit 5                  # mede as linhas de cada texto (máx. 3) e do subtítulo
    python tools/spec_tool.py preview 5              # monta o slide em deck/build/ e gera o PNG em slides/NN/preview/
    python tools/spec_tool.py fontes 5               # copia as fontes do spec para fontes.yaml (slide de fontes)

Status, em ordem (plano, seção 2.2):
    pesquisa -> aguardando_escolha_graficos -> dados -> validacao -> graficos -> aguardando_ideias_texto
    -> texto -> montado -> aprovado
Os dois "aguardando_*" são os pontos de decisão do Rodrigo: só ele faz o fluxo sair deles.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

STATUS = ["pesquisa", "aguardando_escolha_graficos", "dados", "validacao", "graficos",
          "aguardando_ideias_texto", "texto", "montado", "aprovado"]
PROXIMA = {
    "pesquisa": "etapas 0 a 3: ler deck e case, pesquisar (research.md), propor 6 a 8 gráficos; parar no ponto de decisão 1",
    "aguardando_escolha_graficos": "PONTO DE DECISÃO 1: esperar o Rodrigo escolher 3 ou 4 gráficos",
    "dados": "etapa 4: buscar os dados no LlamaAI (skill llamaai-data) e limpar (data_clean.py)",
    "validacao": "etapa 5: validar (data_validate.py, skill data-validation); plano B se não confiável",
    "graficos": "etapas 6 e 7: montar gráficos, calcular fatos (spec_tool facts), prévia (spec_tool preview); parar no ponto 2",
    "aguardando_ideias_texto": "PONTO DE DECISÃO 2: esperar o Rodrigo dizer as ideias de cada texto",
    "texto": "etapa 8: escrever os textos (skill slide-copy), medir (spec_tool fit), apresentar com alternativa",
    "montado": "etapa 9: fechar o slide (rodapé, fontes.yaml, nova versão em deck/build, conferência, PNG final)",
    "aprovado": "nada: slide aprovado",
}
# slide do deck -> tema do case (slide 1 é a capa)
TEMA_DO_SLIDE = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, **{n: 7 for n in range(8, 15)}}  # 8 a 14: tese e perspectivas
LAYOUT_POR_N = {3: "Quatro graficos", 4: "1_Quatro graficos"}
POSICOES = {3: ["cima_esquerda", "cima_direita", "baixo_esquerda"],
            4: ["cima_esquerda", "cima_direita", "baixo_esquerda", "baixo_direita"]}


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def slide_dir(n: int) -> Path | None:
    """Pasta do slide n: a que tem spec.yaml com `slide: n` (o número no spec manda; a pasta pode ter outro prefixo
    depois de uma renumeração); sem spec, a pasta com prefixo NN-."""
    for sp in sorted((ROOT / "slides").glob("*/spec.yaml")):
        try:
            if yaml.safe_load(sp.read_text(encoding="utf-8")).get("slide") == n:
                return sp.parent
        except Exception:  # noqa: BLE001
            continue
    hits = [h for h in sorted((ROOT / "slides").glob(f"{n:02d}-*")) if not (h / "spec.yaml").exists()]
    return hits[0] if hits else None


def load_spec(n: int) -> tuple[Path, dict]:
    d = slide_dir(n)
    if d is None or not (d / "spec.yaml").exists():
        raise SystemExit(f"slide {n}: sem spec.yaml (rode: python tools/spec_tool.py init {n})")
    p = d / "spec.yaml"
    return p, yaml.safe_load(p.read_text(encoding="utf-8"))


def save_spec(p: Path, spec: dict) -> None:
    spec["atualizado_em"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    p.write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")


# ---------------------------------------------------------------- comandos

def cmd_init(n: int, forcar: bool = False) -> Path:
    case = yaml.safe_load((ROOT / "case" / "case.yaml").read_text(encoding="utf-8"))
    tema = next((t for t in case["temas"] if t["numero"] == TEMA_DO_SLIDE.get(n)), None)
    if tema is None:
        raise SystemExit(f"slide {n}: sem tema do case associado (mapa slide -> tema: {TEMA_DO_SLIDE})")
    d = slide_dir(n) or ROOT / "slides" / f"{n:02d}-{slug(tema['nome'])}"
    p = d / "spec.yaml"
    if p.exists() and not forcar:
        raise SystemExit(f"{p} já existe (use --forcar para recriar)")
    for sub in ("data", "preview"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    # estado atual do slide no deck
    from pptx_map import deck_map, latest_deck, load_deck
    deck = latest_deck()
    m = deck_map(load_deck(deck), deck)
    sm = next((s for s in m["slides"] if s["slide"] == n), None)
    estado = None
    if sm:
        estado = {"deck": str(Path(deck).relative_to(ROOT)), "layout": sm["layout"],
                  "placeholders_vazios": sm["empty_placeholders"],
                  "graficos_presentes": [c["name"] for c in sm["charts"]],
                  "titulo_atual": sm["title"]}
    spec = {
        "slide": n,
        "tema": f"{tema['numero']}. {tema['nome']}",
        "layout": (sm or {}).get("layout", "1_Quatro graficos"),
        "titulo": tema["nome"],
        "subtitulo": "",
        "descricao_case": tema["descricao"],
        "perguntas_case": tema["perguntas"],
        "criterios": {c["nome"]: c["peso"] for c in case["criterios_avaliacao"]},
        "status": "pesquisa",
        "estado_deck": estado,
        "ideias_graficos": [],
        "blocos": [],
        "fontes": [],
    }
    save_spec(p, spec)
    print(f"criado {p.relative_to(ROOT)} (status: pesquisa)")
    return p


def cmd_status(n: int | None) -> None:
    specs = sorted((ROOT / "slides").glob("[0-9][0-9]-*/spec.yaml"))
    for p in specs:
        s = yaml.safe_load(p.read_text(encoding="utf-8"))
        if n and s.get("slide") != n:
            continue
        st = s.get("status", "?")
        print(f"slide {s.get('slide')} ({s.get('tema')}): {st}")
        print(f"    próxima etapa: {PROXIMA.get(st, '?')}")
        if s.get("blocos"):
            for b in s["blocos"]:
                v = (b.get("dados") or {}).get("veredito")
                print(f"    bloco {b.get('id')} {b.get('posicao')}: {b.get('arquetipo')} · dados {v or '-'} · "
                      f"ideias {'sim' if b.get('ideias_humanas') else 'não'} · texto {'sim' if (b.get('texto') or {}).get('runs') else 'não'}")


def cmd_set_status(n: int, novo: str, forcar: bool = False) -> None:
    p, spec = load_spec(n)
    atual = spec.get("status", "pesquisa")
    if novo not in STATUS:
        raise SystemExit(f"status inválido: {novo}; válidos: {STATUS}")
    i, j = STATUS.index(atual), STATUS.index(novo)
    if j < i and not forcar:
        raise SystemExit(f"voltar de {atual} para {novo} exige --forcar")
    if j > i + 1 and not forcar:
        raise SystemExit(f"pulo de {atual} para {novo}: passe pelas etapas intermediárias (ou --forcar)")
    if atual.startswith("aguardando_") and j > i:
        chave = "escolha_graficos" if atual == "aguardando_escolha_graficos" else "ideias_texto"
        dec = (spec.get("decisoes") or {}).get(chave)
        if not dec:
            raise SystemExit(f"ponto de decisão: registre a resposta do Rodrigo em decisoes.{chave} antes de avançar")
    spec["status"] = novo
    spec.setdefault("historico", []).append({"de": atual, "para": novo, "em": dt.datetime.now().strftime("%Y-%m-%d %H:%M")})
    save_spec(p, spec)
    print(f"slide {n}: {atual} -> {novo}. Próxima: {PROXIMA[novo]}")


def _fmt_num(v: float) -> str:
    a = abs(v)
    if a >= 100:
        s = f"{v:,.0f}"
    elif a >= 10:
        s = f"{v:,.1f}"
    else:
        s = f"{v:,.2f}"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def cmd_facts(n: int) -> None:
    from chart_engine import chart_facts, load_data
    p, spec = load_spec(n)
    d = p.parent
    for b in spec.get("blocos", []):
        arq = (b.get("dados") or {}).get("arquivo_limpo")
        if not arq or not (d / arq).exists():
            print(f"bloco {b['id']}: sem CSV limpo")
            continue
        df = load_data(d / arq)
        fatos = []
        if b.get("arquetipo") == "linha_do_tempo":
            for _, r in df.sort_values("data").iterrows():
                fatos.append({"jurisdicao": r["jurisdicao"], "data": str(r["data"]), "marco": r["marco"],
                              "situacao": "pendente" if int(r.get("pendente", 0) or 0) else "ocorrido"})
            b["fatos_do_grafico"] = fatos
            print(f"bloco {b['id']}: {len(fatos)} marco(s)")
            continue
        for f in chart_facts(df, b):
            lin = {
                "serie": f["serie"],
                "primeiro": f"{f['primeiro']['x']}: {_fmt_num(f['primeiro']['valor'])}",
                "ultimo": f"{f['ultimo']['x']}: {_fmt_num(f['ultimo']['valor'])}",
                "pico": f"{f['pico']['x']}: {_fmt_num(f['pico']['valor'])}",
                "vale": f"{f['vale']['x']}: {_fmt_num(f['vale']['valor'])}",
            }
            if f["multiplo"] is not None:
                lin["multiplo_total"] = _fmt_num(f["multiplo"]) + "x"
                lin["variacao_total"] = _fmt_num(f["variacao_total"] * 100) + "%"
            if f["queda_do_pico"] is not None:
                lin["ultimo_vs_pico"] = _fmt_num(f["queda_do_pico"] * 100) + "%"
            fatos.append(lin)
        # fatos extras pedidos no spec (média antes e depois de um evento, participação inicial e final)
        for ex in b.get("fatos_extras") or []:
            col = ex["coluna"]
            s = pd.to_numeric(df[col], errors="coerce")
            x = df[df.columns[0]].astype(str)
            if ex["tipo"] in ("media_periodo", "soma_periodo"):
                m = (x >= str(ex["de"])) & (x <= str(ex["ate"]))
                v = s[m].mean() if ex["tipo"] == "media_periodo" else s[m].sum()
                f = ex.get("formato", "num")
                txt = (_fmt_num(v * 100) + "%") if f == "pct" else _fmt_num(v)
                fatos.append({"serie": col, ex["tipo"]: txt, "de": str(ex["de"]), "ate": str(ex["ate"]), "meses": int(m.sum())})
                continue
            if ex["tipo"] == "media_antes_depois":
                antes, depois = s[x < str(ex["evento"])].mean(), s[x > str(ex["evento"])].mean()
                fatos.append({"serie": col, "media_antes": _fmt_num(antes), "media_depois": _fmt_num(depois),
                              "evento": str(ex["evento"])})
        b["fatos_do_grafico"] = fatos
        print(f"bloco {b['id']}: {len(fatos)} fato(s)")
        for f in fatos:
            print("   ", f)
    save_spec(p, spec)


def cmd_fit(n: int) -> int:
    from slide_builder import BLOCOS, _fit_runs
    from text_fit import measure
    p, spec = load_spec(n)
    rc = 0
    largo = spec.get("layout") == "Quatro graficos"
    for b in spec.get("blocos", []):
        pos = "baixo_largo" if (largo and b["posicao"] == "baixo_esquerda") else b["posicao"]
        wt = BLOCOS[pos][3]
        for chave in ("texto", "texto_alternativo"):
            runs = (b.get(chave) or {}).get("runs") or []
            if not runs:
                continue
            m = measure(_fit_runs(runs), wt, 12)
            ok = m["lines"] <= 3
            rc |= 0 if ok else 1
            if chave == "texto":
                b["texto"]["linhas_medidas"] = m["lines"]
            print(f"bloco {b['id']} {chave}: {m['lines']} linha(s) {'OK' if ok else 'ACIMA DE 3'} (largura {wt}\")")
            for ln in m["line_texts"]:
                print("    |", ln)
    if spec.get("subtitulo"):
        m = measure([{"t": spec["subtitulo"]}], 11.35, 17)
        print(f"subtítulo: {m['lines']} linha(s) {'OK' if m['lines'] == 1 else 'ACIMA DE 1'}")
        rc |= 0 if m["lines"] == 1 else 1
    save_spec(p, spec)
    return rc


def cmd_preview(n: int) -> None:
    from slide_builder import build
    p, spec = load_spec(n)
    r = build(p, substituir=True, render_png=True)
    for b in r["blocos"]:
        print(f"bloco {b['id']} {b['posicao']}: {b['linhas']} linha(s); gráfico y={b['grafico_y']} h={b['grafico_h']}")
    for w in r["avisos"]:
        print("AVISO:", w)
    print("deck:", Path(r["arquivo"]).relative_to(ROOT))
    if r.get("png"):
        print("png:", Path(r["png"]).relative_to(ROOT))


def cmd_fontes(n: int) -> None:
    p, spec = load_spec(n)
    fy = ROOT / "fontes.yaml"
    data = yaml.safe_load(fy.read_text(encoding="utf-8")) if fy.exists() else {}
    data = data or {}
    itens = list(spec.get("fontes") or [])
    for b in spec.get("blocos", []):
        for f in (b.get("dados") or {}).get("fontes") or []:
            itens.append({**f, "grafico": b.get("titulo_grafico")})
    data[f"slide_{n:02d}"] = {"tema": spec.get("tema"), "fontes": itens}
    fy.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print(f"fontes.yaml: slide {n} com {len(itens)} fonte(s)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", choices=["init", "status", "set-status", "facts", "fit", "preview", "fontes"])
    ap.add_argument("slide", nargs="?", type=int)
    ap.add_argument("novo_status", nargs="?")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args(argv)
    if a.comando == "status":
        cmd_status(a.slide)
        return 0
    if a.slide is None:
        ap.error("informe o número do slide")
    if a.comando == "init":
        cmd_init(a.slide, a.forcar)
    elif a.comando == "set-status":
        cmd_set_status(a.slide, a.novo_status, a.forcar)
    elif a.comando == "facts":
        cmd_facts(a.slide)
    elif a.comando == "fit":
        return cmd_fit(a.slide)
    elif a.comando == "preview":
        cmd_preview(a.slide)
    elif a.comando == "fontes":
        cmd_fontes(a.slide)
    return 0


if __name__ == "__main__":
    sys.exit(main())
