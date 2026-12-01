// Acompanhamentos do Daniel no Lysis: lista os processos com evento de
// acompanhamento no A Fazer (não realizados) e traz os últimos andamentos
// de cada um.
//
// Uso:
//   node ferramentas/lysis_acompanhamento.js --saida /caminho/fora/do/repo/acomp.json [--desde dd/mm/aaaa]
//
// --desde: andamentos com data >= essa entram como "novidades" (padrão: 7 dias atrás).
// Credenciais: LYSIS_USER e LYSIS_PASS no ambiente. Nunca imprimir os valores.
// A saída tem dados de clientes: grave sempre FORA do repositório (ele é público).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE = 'https://www.lysis.com.br/Paginas/';
const RESPONSAVEL = process.env.LYSIS_RESPONSAVEL || 'DANIEL AQUINO';
const FILTRO = /acompanh|an[aá]lise peri[oó]dica/i;
const N_ANDAMENTOS = 10;

function arg(nome, padrao) {
  const i = process.argv.indexOf(nome);
  return i > -1 ? process.argv[i + 1] : padrao;
}
const pad = n => String(n).padStart(2, '0');
const fmt = d => `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
const parse = s => { const m = (s || '').match(/(\d{2})\/(\d{2})\/(\d{4})/); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };

function frequencia(txt) {
  const t = txt.toLowerCase();
  if (/di[aá]ri/.test(t)) return 'Diário';
  if (/semana/.test(t)) return 'Semanal';
  if (/quinzena/.test(t)) return 'Quinzenal';
  if (/mens/.test(t)) return 'Mensal';
  if (/peri[oó]dica/.test(t)) return 'Periódico';
  return 'Sem frequência';
}

(async () => {
  const saida = arg('--saida');
  if (!saida) { console.error('Informe --saida <arquivo.json> fora do repositório.'); process.exit(2); }
  if (path.resolve(saida).startsWith(path.resolve(__dirname, '..'))) {
    console.error('A saída não pode ficar dentro do repositório (ele é público).'); process.exit(2);
  }
  const hoje = new Date();
  const desde = parse(arg('--desde')) || new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() - 7);

  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1400, height: 900 } });
  const p = await ctx.newPage();
  p.on('dialog', d => d.accept());

  // Login
  await p.goto(BASE + 'Login.aspx', { waitUntil: 'networkidle' });
  await p.fill('#txtUsuario', process.env.LYSIS_USER);
  await p.fill('#txtSenha', process.env.LYSIS_PASS);
  await Promise.all([p.waitForURL(/Principal\.aspx/, { timeout: 60000 }), p.click('#btnOk')]);

  // A Fazer não realizado do responsável, período amplo
  await p.goto(BASE + 'AFazerConsultar.aspx', { waitUntil: 'networkidle' });
  const isnResp = await p.$eval('#lstResponsavel', (e, nome) => {
    const o = [...e.options].find(o => o.text.trim().toUpperCase() === nome);
    if (!o) return null;
    for (const x of e.options) x.selected = x === o;
    return o.value;
  }, RESPONSAVEL);
  if (!isnResp) throw new Error('Responsável não encontrado no Lysis: ' + RESPONSAVEL);
  await p.$eval('#lblIsnResponsavel', (e, v) => e.value = v, isnResp);
  await p.fill('#txtDatIni', '01/01/2015');
  await p.fill('#txtDatFim', fmt(new Date(hoje.getFullYear() + 5, 11, 31)));
  await p.$eval('#drpRealizacao', e => e.value = '0'); // somente não realizados
  await Promise.all([p.waitForLoadState('networkidle'), p.click('#btnConsultar')]);
  await p.waitForTimeout(3000);

  const eventos = [];
  for (let pg = 1; pg <= 50; pg++) {
    if (pg > 1) {
      const sel = `#dtgEvento a[href*="Page$${pg}'"]`;
      if (!(await p.$(sel))) break;
      await Promise.all([p.waitForNavigation({ waitUntil: 'networkidle' }), p.click(sel)]);
      await p.waitForTimeout(2000);
    }
    const linhas = await p.$$eval('#dtgEvento tr', trs => trs.map(tr => ({
      c: [...tr.querySelectorAll(':scope > td')].map(td => td.innerText.replace(/\s+/g, ' ').trim()),
      proc: ([...tr.querySelectorAll('a')].map(a => a.getAttribute('href') || '').find(h => /IsnProcesso=\d+/.test(h)) || '').replace(/.*IsnProcesso=(\d+).*/, '$1'),
    })));
    let data = null;
    for (const { c, proc } of linhas) {
      const m = c.length < 10 && (c[c.length - 1] || '').match(/(Segunda|Terça|Quarta|Quinta|Sexta|Sábado|Domingo).*?(\d{2}\/\d{2}\/\d{4})/);
      if (m) { data = m[2]; continue; }
      if (c.length < 18 || c[2] === 'Título') continue;
      eventos.push({ data, titulo: c[2], tipo: c[7], instancia: c[8], pasta: c[10], responsavel: c[12],
        descricao: c[15], complemento: c[16], observacao: c[17].replace(/ ver mais$/, ''), isnProcesso: proc });
    }
  }
  const acomp = eventos.filter(e => e.isnProcesso && FILTRO.test(`${e.tipo} ${e.descricao} ${e.observacao}`));

  // Agrupa por processo
  const procs = new Map();
  for (const e of acomp) {
    if (!procs.has(e.isnProcesso)) procs.set(e.isnProcesso, { isn: e.isnProcesso, titulo: e.titulo, pasta: e.pasta, eventos: [] });
    procs.get(e.isnProcesso).eventos.push({ data: e.data, tipo: e.tipo, descricao: e.descricao, observacao: e.observacao,
      frequencia: frequencia(`${e.descricao} ${e.observacao}`), instancia: e.instancia });
  }

  // Últimos andamentos de cada processo
  for (const pr of procs.values()) {
    await p.goto(BASE + 'ProcessoEditar.aspx?Isn=' + pr.isn, { waitUntil: 'networkidle' });
    const geral = await p.evaluate(() => {
      const out = {};
      for (const tr of document.querySelectorAll('tr')) {
        const td = tr.querySelectorAll(':scope > td');
        if (td.length === 2) out[td[0].innerText.trim()] = td[1].innerText.replace(/\s+/g, ' ').trim();
      }
      return out;
    });
    pr.ultimaInstancia = geral['Última Instância'] || '';
    pr.fase = geral['Fase'] || '';
    pr.status = geral['Status'] || '';
    pr.cliente = geral['Cliente'] || '';
    const cnj = /\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}/;
    const m = pr.ultimaInstancia.match(cnj) || pr.eventos.map(e => (e.instancia || '').match(cnj)).find(Boolean);
    pr.numero = m ? m[0] : '';
    pr.andamentos = (await p.$$eval('#dtgEvento tr', trs => trs.map(tr => [...tr.querySelectorAll(':scope > td')].map(td => td.innerText.replace(/\s+/g, ' ').trim()))))
      .filter(c => c.length >= 10 && /\d{2}\/\d{2}\/\d{4}/.test(c[3] || ''))
      .slice(0, N_ANDAMENTOS)
      .map(c => ({ data: c[3], tipo: c[6], instancia: c[7], responsavel: c[8],
        descricao: c[9].replace(/ ver mais$/, ''), complemento: (c[10] || '').replace(/ ver mais$/, ''), observacao: (c[11] || '').replace(/ ver mais$/, '') }));
    pr.ultimoAndamento = pr.andamentos[0] || null;
    pr.novidades = pr.andamentos.filter(a => { const d = parse(a.data); return d && d >= desde; });
    pr.proximoEvento = pr.eventos.map(e => e.data).filter(Boolean).sort((a, c) => parse(a) - parse(c))[0] || null;
  }
  await b.close();

  const res = {
    geradoEm: new Date().toISOString(),
    responsavel: RESPONSAVEL,
    desde: fmt(desde),
    totalEventosAFazer: eventos.length,
    totalEventosAcompanhamento: acomp.length,
    processos: [...procs.values()],
  };
  fs.writeFileSync(saida, JSON.stringify(res, null, 1));
  console.log(`OK: ${res.processos.length} processos, ${acomp.length} eventos de acompanhamento, ` +
    `${res.processos.filter(x => x.novidades.length).length} com novidades desde ${res.desde}.`);
})().catch(e => { console.error('ERRO:', e.message); process.exit(1); });
