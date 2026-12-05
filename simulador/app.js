// Simulador de alocação em NCI para a carteira do Majuba Family Office.
// Depende de: dados.js (const DADOS) e Chart.js (CDN). Sem build: abra index.html no navegador.

// ---------- Contexto do cliente (fonte: majuba-family-office.html) ----------
const CLASSES = [
  { col: 'cdi',         n: 'Renda Fixa (Pós-fixada)', idx: 'CDI',        p: 26 },
  { col: 'ima_b',       n: 'Inflação',                idx: 'IMA-B',      p: 25 },
  { col: 'ibovespa',    n: 'Ibovespa',                idx: 'IBOV',       p: 18 },
  { col: 'ihfa',        n: 'Multimercado',            idx: 'IHFA',       p: 10 },
  { col: 'ifix',        n: 'Fundo Imobiliário',       idx: 'IFIX',       p: 4 },
  { col: 'commodities', n: 'Commodities',             idx: 'índice',     p: 4 },
  { col: 'msci_world',  n: 'Renda Variável Global',   idx: 'MSCI World', p: 13 },
  { col: 'nci',         n: 'Cripto (NCI)',            idx: 'HASH11',     p: 0 },
];
// Carteira atual do Majuba (referência fixa de comparação).
const MAJUBA = Object.fromEntries(CLASSES.map((c) => [c.col, c.p / 100]));
const BENCH = [
  { col: 'cdi', n: 'CDI', c: '#a9b4a6', on: true },
  { col: 'ibovespa', n: 'Ibovespa', c: '#8fb39a', on: true },
  { col: 'ima_b', n: 'IMA-B', c: '#e6d6ad', on: false },
  { col: 'ihfa', n: 'IHFA', c: '#6f9a7e', on: false },
  { col: 'msci_world', n: 'MSCI World', c: '#b7d0bd', on: false },
  { col: 'nci', n: 'NCI (100%)', c: '#7fb4f5', on: false },
];
const COR = { atual: '#c9a45c', nci: '#4d98f1', pos: '#6fcf97', neg: '#e57373', line: '#1f3328', mut: '#a9b4a6' };
const USD = new Set(['msci_world', 'nci']);
const DU = 252;

const $ = (s) => document.querySelector(s);
const D = DADOS.datas;
const pct = (x, d = 2) => (x == null || !isFinite(x)) ? '–' : (x * 100).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }) + '%';
const num = (x, d = 2) => (x == null || !isFinite(x)) ? '–' : x.toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
const sgn = (x) => (x > 0 ? 'pos' : x < 0 ? 'neg' : '');
const brDate = (s) => s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4);
const MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const shortDate = (s) => MES[+s.slice(5, 7) - 1] + '/' + s.slice(2, 4);

// ---------- Séries de preço (com conversão opcional para R$) ----------
let P = {};
function buildPrices(moeda) {
  P = {};
  for (const [col, arr] of Object.entries(DADOS.series)) {
    P[col] = (moeda === 'brl' && USD.has(col)) ? arr.map((v, i) => v * DADOS.ptax[i]) : arr;
  }
}

// ---------- Motor de simulação ----------
const periodKey = (d, reb) => reb === 'M' ? d.slice(0, 7) : reb === 'Q' ? d.slice(0, 4) + ((+d.slice(5, 7) - 1) / 3 | 0) : reb === 'Y' ? d.slice(0, 4) : '';

// Retorna o valor da carteira (começa em 1) para cada dia de i0 a i1.
function simulate(w, i0, i1, reb) {
  const cols = Object.keys(w).filter((c) => w[c] > 0);
  const h = cols.map((c) => w[c]);
  const out = new Float64Array(i1 - i0 + 1);
  out[0] = 1;
  for (let t = i0 + 1; t <= i1; t++) {
    let V = 0;
    for (let k = 0; k < cols.length; k++) { h[k] *= P[cols[k]][t] / P[cols[k]][t - 1]; V += h[k]; }
    out[t - i0] = V;
    if (reb !== 'N' && periodKey(D[t], reb) !== periodKey(D[t - 1], reb)) {
      for (let k = 0; k < cols.length; k++) h[k] = V * w[cols[k]];
    }
  }
  return out;
}
const seriesOf = (col, i0, i1) => { const a = P[col], o = new Float64Array(i1 - i0 + 1); for (let t = i0; t <= i1; t++) o[t - i0] = a[t] / a[i0]; return o; };

function metrics(v, cdi, i0) {
  const n = v.length - 1, last = v[n];
  const cagr = Math.pow(last, DU / n) - 1, cdiCagr = Math.pow(cdi[n], DU / n) - 1;
  let s = 0, s2 = 0, down = 0, peak = 0, mdd = 0, mddEnd = 0, peakAt = 0, mddStart = 0;
  for (let t = 1; t <= n; t++) {
    const r = v[t] / v[t - 1] - 1, rf = cdi[t] / cdi[t - 1] - 1;
    s += r; s2 += r * r;
    const e = Math.min(0, r - rf); down += e * e;
  }
  const dd = new Float64Array(n + 1);
  for (let t = 0; t <= n; t++) {
    if (v[t] > peak) { peak = v[t]; peakAt = t; }
    dd[t] = v[t] / peak - 1;
    if (dd[t] < mdd) { mdd = dd[t]; mddEnd = t; mddStart = peakAt; }
  }
  let rec = null; // dias úteis do fundo do poço até recuperar o pico anterior
  for (let t = mddEnd; t <= n; t++) if (v[t] >= v[mddStart]) { rec = t - mddEnd; break; }
  const mean = s / n, vol = Math.sqrt(Math.max(0, s2 / n - mean * mean) * DU);
  const dsd = Math.sqrt(down / n * DU);
  const months = [];
  let prev = v[0];
  for (let t = 1; t <= n; t++) {
    if (t === n || D[i0 + t].slice(0, 7) !== D[i0 + t + 1].slice(0, 7)) { months.push(v[t] / prev - 1); prev = v[t]; }
  }
  return {
    total: last - 1, cagr, vol, sharpe: (cagr - cdiCagr) / vol, sortino: (cagr - cdiCagr) / dsd,
    mdd, mddDate: D[i0 + mddEnd], rec, calmar: mdd < 0 ? cagr / -mdd : null,
    best: Math.max(...months), worst: Math.min(...months), dd,
  };
}

// ---------- Pesos ----------
// Pesos da carteira simulada (inputs, incluindo o NCI).
function simWeights() {
  const w = {}; let tot = 0;
  for (const c of CLASSES) { const x = Math.max(0, +$('#w_' + c.col).value || 0); w[c.col] = x; tot += x; }
  for (const k in w) w[k] = tot > 0 ? w[k] / tot : 0; // normaliza se não somar 100
  return { w, tot };
}
// Carteira atual com x% de NCI tirado proporcionalmente de todas as classes (usada na sensibilidade).
function withNci(base, nciPct) {
  const n = nciPct / 100, w = {};
  for (const k in base) w[k] = k === 'nci' ? 0 : base[k] * (1 - n);
  w.nci = n;
  return w;
}

// ---------- UI ----------
function buildControls() {
  $('#base').innerHTML = CLASSES.map((c) =>
    `<div class="row${c.col === 'nci' ? ' nci' : ''}"><label for="w_${c.col}">${c.n} <span class="hint">${c.idx}</span></label>` +
    `<input type="number" id="w_${c.col}" min="0" max="100" step="0.5" value="${c.p}"></div>`).join('');
  $('#bench').innerHTML = BENCH.map((b, i) =>
    `<label><input type="checkbox" data-b="${i}" ${b.on ? 'checked' : ''}><span style="color:${b.c}">${b.n}</span></label>`).join('');
  $('#ref').innerHTML = '<option value="atual">Carteira atual</option>' + BENCH.filter((b) => b.col !== 'nci').map((b) => `<option value="${b.col}">${b.n}</option>`).join('');
  $('#ini').min = $('#fim').min = D[0]; $('#ini').max = $('#fim').max = D[D.length - 1];
  $('#ini').value = D[0]; $('#fim').value = D[D.length - 1];
  $('#reset').onclick = () => { CLASSES.forEach((c) => ($('#w_' + c.col).value = c.p)); run(); };
  document.querySelectorAll('aside input, aside select, #ref').forEach((el) => el.addEventListener(el.type === 'number' ? 'input' : 'change', run));
}
const range = () => {
  let a = D.findIndex((d) => d >= $('#ini').value), b = D.length - 1;
  while (b > 0 && D[b] > $('#fim').value) b--;
  if (a < 0) a = 0;
  if (b - a < 30) { a = 0; b = D.length - 1; } // período curto demais: usa tudo
  return [a, b];
};

// ---------- Gráficos ----------
let CH = {};
function initCharts() {
  if (typeof Chart === 'undefined') {
    document.querySelectorAll('.chart').forEach((el) => (el.innerHTML = '<p class="hint">Não foi possível carregar o Chart.js (sem internet?). As tabelas continuam funcionando.</p>'));
    return;
  }
  Chart.defaults.color = COR.mut; Chart.defaults.borderColor = COR.line; Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  const xAxis = { ticks: { maxTicksLimit: 8, maxRotation: 0, callback(v) { return shortDate(this.getLabelForValue(v)); } }, grid: { display: false } };
  const base = (yFmt) => ({
    animation: false, responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
    elements: { point: { radius: 0 }, line: { borderWidth: 2 } },
    plugins: { legend: { labels: { boxWidth: 12 } }, tooltip: { callbacks: { title: (it) => brDate(it[0].label), label: (c) => `${c.dataset.label}: ${yFmt(c.parsed.y)}` } } },
    scales: { x: xAxis, y: { ticks: { callback: yFmt } } },
  });
  CH.evo = new Chart($('#cEvo'), { type: 'line', data: { labels: [], datasets: [] }, options: base((y) => 'R$ ' + num(y, 0)) });
  CH.exc = new Chart($('#cExc'), { type: 'line', data: { labels: [], datasets: [] }, options: base((y) => num(y, 1) + ' p.p.') });
  CH.dd = new Chart($('#cDD'), { type: 'line', data: { labels: [], datasets: [] }, options: base((y) => num(y, 0) + '%') });
  CH.sw = new Chart($('#cSw'), {
    type: 'line', data: { labels: [], datasets: [] },
    options: { animation: false, responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
      plugins: { legend: { labels: { boxWidth: 12 } }, tooltip: { callbacks: { title: (it) => 'NCI ' + it[0].label + '%', label: (c) => c.dataset.yAxisID === 'y2' ? `Sharpe: ${num(c.parsed.y)}` : `${c.dataset.label}: ${num(c.parsed.y, 1)}%` } } },
      scales: { x: { title: { display: true, text: '% em NCI' }, grid: { display: false } },
        y: { position: 'left', ticks: { callback: (v) => v + '%' } },
        y2: { position: 'right', grid: { display: false }, title: { display: true, text: 'Sharpe' } } } },
  });
}
const ds = (label, data, color, extra = {}) => ({ label, data: Array.from(data), borderColor: color, backgroundColor: color, ...extra });

// ---------- Execução ----------
function run() {
  buildPrices($('#moeda').value);
  const { w: sim, tot } = simWeights();
  const off = Math.abs(tot - 100) > 0.01;
  const pp = (x) => num(Math.abs(x), 2).replace(/,00$/, '');
  $('#baseSum').textContent = pp(tot) + '%' + (!off ? '' : tot > 100 ? ` (${pp(tot - 100)} p.p. acima; tire de alguma classe)` : ` (faltam ${pp(100 - tot)} p.p.)`);
  $('#baseSum').className = off ? 'bad' : '';
  const nci = Math.round(sim.nci * 1e4) / 100, reb = $('#reb').value;
  const [i0, i1] = range();
  const labels = D.slice(i0, i1 + 1);
  const cdi = seriesOf('cdi', i0, i1);
  const vA = simulate(MAJUBA, i0, i1, reb), vN = simulate(sim, i0, i1, reb);
  const mA = metrics(vA, cdi, i0), mN = metrics(vN, cdi, i0);
  const benches = BENCH.filter((b, i) => document.querySelector(`[data-b="${i}"]`).checked)
    .map((b) => { const v = seriesOf(b.col, i0, i1); return { ...b, v, m: metrics(v, cdi, i0) }; });
  const nciTxt = num(nci, nci % 1 ? 1 : 0) + '%';
  document.querySelectorAll('.nciTxt').forEach((e) => (e.textContent = nciTxt));
  $('#periodo').textContent = `${brDate(D[i0])} a ${brDate(D[i1])} · ${num((i1 - i0) / DU, 1)} anos`;

  // KPIs
  const kpi = (lab, a, b, fmt, better) => {
    const d = b - a, good = better === 'up' ? d > 0 : d < 0;
    return `<div class="kpi"><span>${lab}</span><strong>${fmt(b)}</strong><em class="${Math.abs(d) < 1e-9 ? '' : good ? 'pos' : 'neg'}">${d >= 0 ? '+' : ''}${fmt === pct ? num(d * 100) + ' p.p.' : num(d)} vs atual (${fmt(a)})</em></div>`;
  };
  $('#kpis').innerHTML = kpi('Retorno anualizado', mA.cagr, mN.cagr, pct, 'up') + kpi('Volatilidade', mA.vol, mN.vol, pct, 'down') +
    kpi('Sharpe', mA.sharpe, mN.sharpe, num, 'up') + kpi('Máx. drawdown', mA.mdd, mN.mdd, pct, 'up');

  // Tabela de estatísticas
  const cols = [{ n: 'Carteira atual', m: mA }, { n: `Simulada (${nciTxt} NCI)`, m: mN }, ...benches.map((b) => ({ n: b.n, m: b.m }))];
  const rowsDef = [
    ['Retorno acumulado', (m) => pct(m.total), (a, b) => b.total - a.total, 'pp'],
    ['Retorno anualizado', (m) => pct(m.cagr), (a, b) => b.cagr - a.cagr, 'pp'],
    ['Volatilidade anualizada', (m) => pct(m.vol), (a, b) => a.vol - b.vol, 'ppi'],
    ['Sharpe', (m) => num(m.sharpe), (a, b) => b.sharpe - a.sharpe, 'n'],
    ['Sortino', (m) => num(m.sortino), (a, b) => b.sortino - a.sortino, 'n'],
    ['Máx. drawdown', (m) => pct(m.mdd), (a, b) => b.mdd - a.mdd, 'pp'],
    ['Data do fundo do drawdown', (m) => brDate(m.mddDate), null],
    ['Dias úteis para recuperar', (m) => (m.rec == null ? 'não recuperou' : m.rec), null],
    ['Calmar (retorno a.a. ÷ |MDD|)', (m) => num(m.calmar), (a, b) => b.calmar - a.calmar, 'n'],
    ['Melhor mês', (m) => pct(m.best), null],
    ['Pior mês', (m) => pct(m.worst), (a, b) => b.worst - a.worst, 'pp'],
  ];
  $('#stats').innerHTML = `<thead><tr><th></th>${cols.slice(0, 2).map((c) => `<th>${c.n}</th>`).join('')}<th>Diferença</th>${cols.slice(2).map((c) => `<th>${c.n}</th>`).join('')}</tr></thead><tbody>` +
    rowsDef.map(([lab, f, dfn, kind]) => {
      let diff = '';
      if (dfn) {
        const d = dfn(mA, mN), shown = kind === 'ppi' ? -d : d;
        diff = `<span class="${Math.abs(d) < 1e-9 ? '' : d > 0 ? 'pos' : 'neg'}">${shown >= 0 ? '+' : ''}${kind === 'n' ? num(shown) : num(shown * 100) + ' p.p.'}</span>`;
      }
      return `<tr><td>${lab}</td><td>${f(mA)}</td><td>${f(mN)}</td><td>${diff}</td>${cols.slice(2).map((c) => `<td>${f(c.m)}</td>`).join('')}</tr>`;
    }).join('') + '</tbody>';

  // Sensibilidade
  const steps = []; for (let x = 0; x <= 30; x += 1) steps.push(x);
  const sw = steps.map((x) => ({ x, m: metrics(simulate(withNci(MAJUBA, x), i0, i1, reb), cdi, i0) }));
  const best = sw.reduce((a, b) => (b.m.sharpe > a.m.sharpe ? b : a));
  const shown = sw.filter((s) => s.x <= 15 || s.x % 5 === 0);
  $('#sweep').innerHTML = '<thead><tr><th>% NCI</th><th>Retorno a.a.</th><th>Excesso vs atual</th><th>Volatilidade</th><th>Sharpe</th><th>Sortino</th><th>Máx. drawdown</th><th>Retorno acumulado</th></tr></thead><tbody>' +
    shown.map((s) => `<tr data-x="${s.x}" class="${s.x === nci ? 'sel' : ''} ${s === best ? 'best' : ''}"><td>${s.x}%</td><td>${pct(s.m.cagr)}</td>` +
      `<td class="${sgn(s.m.cagr - mA.cagr)}">${num((s.m.cagr - mA.cagr) * 100)} p.p.</td><td>${pct(s.m.vol)}</td><td>${num(s.m.sharpe)}</td><td>${num(s.m.sortino)}</td><td>${pct(s.m.mdd)}</td><td>${pct(s.m.total)}</td></tr>`).join('') + '</tbody>';
  document.querySelectorAll('#sweep tbody tr').forEach((tr) => (tr.onclick = () => {
    const w = withNci(MAJUBA, +tr.dataset.x);
    CLASSES.forEach((c) => ($('#w_' + c.col).value = Math.round(w[c.col] * 1e4) / 100));
    run();
  }));

  // Retornos por período
  const lines = [{ n: 'Carteira atual', v: vA }, { n: `Simulada (${nciTxt} NCI)`, v: vN }, ...benches.map((b) => ({ n: b.n, v: b.v }))];
  const per = [];
  const years = [...new Set(labels.map((d) => d.slice(0, 4)))];
  for (const y of years) {
    const end = labels.map((d) => d.slice(0, 4)).lastIndexOf(y), startIdx = labels.findIndex((d) => d.slice(0, 4) === y);
    const s = startIdx > 0 ? startIdx - 1 : 0;
    const partial = (startIdx === 0 && labels[0].slice(5) > '01-10') || (end === labels.length - 1 && labels[end].slice(5) < '12-20');
    per.push({ n: y + (partial ? '*' : ''), s, e: end });
  }
  const back = (k) => Math.max(0, labels.length - 1 - k);
  [['12 meses', 252], ['24 meses', 504], ['36 meses', 756]].forEach(([n, k]) => { if (labels.length - 1 >= k) per.push({ n, s: back(k), e: labels.length - 1 }); });
  per.push({ n: 'Período total', s: 0, e: labels.length - 1 });
  $('#per').innerHTML = `<thead><tr><th></th>${per.map((p) => `<th>${p.n}</th>`).join('')}</tr></thead><tbody>` +
    lines.map((l) => `<tr><td>${l.n}</td>${per.map((p) => { const r = l.v[p.e] / l.v[p.s] - 1; return `<td class="${sgn(r)}">${pct(r)}</td>`; }).join('')}</tr>`).join('') +
    `</tbody><caption style="caption-side:bottom;text-align:left" class="hint">* ano parcial dentro do período escolhido. Anos ainda em curso contam até a última data.</caption>`;

  // Gráficos
  if (!CH.evo) return;
  CH.evo.data = { labels, datasets: [ds('Carteira atual', vA.map((x) => x * 1e4), COR.atual), ds(`Simulada (${nciTxt} NCI)`, vN.map((x) => x * 1e4), COR.nci),
    ...benches.map((b) => ds(b.n, b.v.map((x) => x * 1e4), b.c, { borderWidth: 1.5, borderDash: [5, 4] }))] };
  CH.evo.update();
  const ref = $('#ref').value, rv = ref === 'atual' ? vA : seriesOf(ref, i0, i1);
  const refName = ref === 'atual' ? 'carteira atual' : BENCH.find((b) => b.col === ref).n;
  CH.exc.data = { labels, datasets: [ds(`Simulada − ${refName}`, vN.map((x, t) => (x - rv[t]) * 100), COR.nci,
    { fill: { target: 'origin', above: 'rgba(111,207,151,.22)', below: 'rgba(229,115,115,.25)' } }),
    ...(ref !== 'atual' ? [ds(`Carteira atual − ${refName}`, vA.map((x, t) => (x - rv[t]) * 100), COR.atual, { borderWidth: 1.5 })] : [])] };
  CH.exc.update();
  CH.dd.data = { labels, datasets: [ds('Carteira atual', mA.dd.map((x) => x * 100), COR.atual), ds(`Simulada (${nciTxt} NCI)`, mN.dd.map((x) => x * 100), COR.nci)] };
  CH.dd.update();
  CH.sw.data = { labels: steps, datasets: [
    ds('Retorno a.a.', sw.map((s) => s.m.cagr * 100), COR.pos, { yAxisID: 'y', pointRadius: 0 }),
    ds('Volatilidade', sw.map((s) => s.m.vol * 100), COR.atual, { yAxisID: 'y', pointRadius: 0 }),
    ds('Máx. drawdown', sw.map((s) => s.m.mdd * 100), COR.neg, { yAxisID: 'y', pointRadius: 0 }),
    ds('Sharpe', sw.map((s) => s.m.sharpe), COR.nci, { yAxisID: 'y2', borderDash: [6, 4], pointRadius: sw.map((s) => (s.x === nci ? 5 : 0)) }),
  ] };
  CH.sw.update();
}

buildControls();
initCharts();
run();
