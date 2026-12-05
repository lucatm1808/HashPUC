# HashPUC: desafio Hashdex

Projeto do grupo da PUC para o desafio da Hashdex: avaliar a inclusão do **NCI (Nasdaq CME Crypto Index)**
na carteira do cliente fictício **Majuba Family Office**.

**Comece por [`CONTEXTO.md`](CONTEXTO.md)**: cliente, dados, premissas e decisões.

## Simulador

Abra `simulador/index.html` no navegador, ou rode:

```bash
python3 -m http.server 8765 --directory simulador
```

e acesse http://localhost:8765. Para regerar os dados a partir de `precos.csv`: `python3 scripts/gerar_dados.py`.

## Arquivos

| Caminho | O que é |
|---|---|
| `precos.csv` | Preços diários dos índices (fornecido pelo desafio) |
| `majuba-family-office.html` | Página do cliente com a alocação atual (fornecida) |
| `simulador/` | Simulador da carteira Majuba + NCI |
| `scripts/gerar_dados.py` | Gera `simulador/dados.js` |
| `dados/ptax_usdbrl.csv` | Câmbio PTAX (Banco Central) para converter NCI e MSCI World em R$ |
| `analise/simulacao_cenarios_nci.xlsx` | 53.018 cenários com até 5% de NCI e a alocação recomendada |
| `analise/filtros_cenarios_nci.xlsx` | Os cenários filtrados por Sharpe, retorno, volatilidade, drawdown e equilíbrio, com correlação |
| `analise/*.py` | Scripts que geram a planilha (`cenarios_nci.py`, depois `gerar_planilha.py` e `filtrar_cenarios.py`); `contribuicao_risco.py` imprime a covariância e a contribuição de risco |
| `referencias/` | Deck e enunciado da fase 1 (PDF e texto em .md), Market Pulse T3'26 da Hashdex e estudo sobre BTC como reserva de valor |
| `precos (1).csv` / `majuba-family-office (1).html` | Etapa 3: preços de 01/08/2025 a 10/10/2026 e a posição do fundo em 10/10/2026 |
| `apresentacao/` | Slides do case 2 (no template atual, dados até 31/07/2025) |
| `apresentacao/etapa3/` | Slides da etapa 3 (template verde e dourado do Majuba, dados até 10/10/2026) |
| `Hashdex_Template.pptx` | Template de slides no padrão visual da Hashdex |
| `CONTEXTO.md` | Contexto completo para o grupo e para agentes de IA |
| `AGENTS.md` / `CLAUDE.md` | Instruções curtas para agentes (apontam para o `CONTEXTO.md`) |
