/* AI-styrelsen · Styrelserum, beslutsarkiv och forskning. Same-window read-only routes. */
const Atlas = (() => {
  'use strict';
  const { esc: E, icon: I, date: date, fmt, pct, money, logo, valid } = UI;
  const pages = ['styrelsen', 'beslut', 'minne', 'forskning', 'metod', 'jamforelse', 'system'];
  const titles = {
    styrelsen: 'Styrelserummet',
    beslut: 'Beslutsarkiv',
    minne: 'Institutionellt minne',
    forskning: 'Forskningslabbet',
    metod: 'Metod',
    jamforelse: 'Claude & GPT',
    system: 'Systemarkitektur',
  };
  const sections = [
    ['styrelsen', 'Möten', 'council'],
    ['beslut', 'Beslut', 'doc'],
    ['minne', 'Minne', 'history'],
    ['forskning', 'Forskning', 'chart'],
    ['system', 'System', 'pulse'],
  ];
  const roles = [
    [
      'spanare',
      'Spanaren',
      '#57e3d4',
      'Följer omvärlden och letar efter bolag som kan gynnas av nya behov.',
      'Prövar idéerna mot bolagsdata och presenterar de kandidater som håller för en diskussion.',
    ],
    [
      'analyst',
      'Analytikern',
      '#74c1ff',
      'Granskar kurser, bolagsdata och nyheter för varje instrument.',
      'Lämnar en positiv, neutral eller negativ signal med underlag till övriga roller.',
    ],
    [
      'sentiment',
      'Sentiment',
      '#be9aff',
      'Bedömer stämningen på marknaden och kring enskilda instrument.',
      'Läser nyheter och marknadsrörelser i ljuset av analytikerns genomgång.',
    ],
    [
      'bull',
      'Bull',
      '#57e5b3',
      'Driver det starkaste argumentet för ett köp eller ett fortsatt innehav.',
      'Lyfter möjligheterna som styrelsen riskerar att förbise. Bear får läsa argumenten.',
    ],
    [
      'bear',
      'Bear',
      '#ff8994',
      'Utmanar köpargumenten och söker svagheter i befintliga innehav.',
      'Läser Bulls inlägg och prövar alternativa förklaringar och nedsida.',
    ],
    [
      'risk',
      'Riskansvarig',
      '#ffc477',
      'Prövar storlek, riskspridning och förslag mot ägarens ramar.',
      'Ger sin bedömning till ordföranden. Kodens kontroller gäller alltid.',
    ],
    [
      'chair',
      'Ordföranden',
      '#86c1ff',
      'Väger samman argumenten och fattar beslut för portföljen.',
      'Formulerar order, investeringsteser och villkor för försäljning. Koden prövar sedan varje order mot ägarens ramar.',
    ],
  ].map(([key, name, color, task, detail], i) => ({ key, name, color, task, detail, i }));
  const Q = (q, r = document) => r.querySelector(q);
  const all = (q, r = document) => Array.from(r.querySelectorAll(q));
  const model = (x) =>
    x
      ? E(
          x
            .replace(/^claude-/i, 'Claude ')
            .replace(/-(\d+)-(\d+)$/, ' $1.$2')
            .replace(/ (opus|haiku|sonnet)/i, (s) => s[0] + s[1].toUpperCase() + s.slice(2)),
        )
      : 'Modell ej loggad';
  const yr = (s) => date(s, true),
    num = (n) => String(n).padStart(2, '0');
  const usd = (n) => (valid(n) ? fmt(n, 4, 2) + ' USD' : 'Uppgift saknas');
  const missing = 'Uppgift saknas',
    ref = (x) => encodeURIComponent(x);
  const text = (x) =>
    String(x ?? '')
      .replace(/\*{1,2}|^#+\s*/gm, '')
      .trim();
  const clean = (x) => text(x).replace(/\s+/g, ' ');
  const abbrev = (x, n = 185) => {
    let a = clean(x);
    return E(a.length > n ? a.slice(0, n).replace(/\s+\S*$/, '') + '…' : a);
  };
  function para(x) {
    if (typeof x !== 'string' || !x.trim()) return empty('Text saknas i det här protokollet.');
    return x
      .split(/\n{2,}/)
      .filter(Boolean)
      .map(
        (t) =>
          '<p>' +
          E(t.trim())
            .replace(/^\s*#+\s*/gm, '')
            .replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>')
            .replace(/^- /gm, '• ')
            .replace(/\n/g, '<br>') +
          '</p>',
      )
      .join('');
  }
  const empty = (s) => `<div class="axempty">${E(s)}</div>`;
  const mini = (x, cls = '') => `<div class="axmini ${cls}">${x}</div>`;
  const mesh = (i) => `<canvas data-mesh="${i}" class="amesh" aria-hidden="true"></canvas>`;
  const ico = (act, ic, name, ex = '') =>
    `<button type="button" class="axico" data-a="${act}" aria-label="${E(name)}" title="${E(name)}" ${ex}>${I(ic, 18)}</button>`;
  const button = (act, txt, ic = 'right', cl = 'alink', ex = '') =>
    `<button type="button" data-a="${act}" class="${cl}" ${ex}>${txt}${ic ? I(ic, 17) : ''}</button>`;
  const link = (to, txt, cl = 'alink', ic = 'arrow') =>
    `<a href="#/${to}" class="${cl}">${txt}${ic ? I(ic, 16) : ''}</a>`;
  const go = (path, txt) =>
    `<a href="${ctx.repo}/blob/${/^[a-f0-9]{40}$/.test(ctx.manifest.source_commit) ? ctx.manifest.source_commit : 'main'}/${path}" class="alink" target="_blank" rel="noopener noreferrer">${E(txt)} ${I('up', 15)}</a>`;
  const pairs = (rows) =>
    `<dl class="apairs">${rows.map(([t, v]) => `<div><dt>${t}</dt><dd>${v || '—'}</dd></div>`).join('')}</dl>`;
  const warn = (t) => `<div class="awarn">${I('info', 17)}<span>${t}</span></div>`;
  const btns = (what, opts, sel) =>
    `<div class="aswitch">${opts.map(([id, n]) => button(what, n, '', '', `data-value="${E(id)}" aria-pressed="${sel === id}"`)).join('')}</div>`;
  const arr = (x) => (Array.isArray(x) ? x : []);
  const nsearch = (x) =>
    String(x || '')
      .toLocaleLowerCase('sv-SE')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '');
  const findbox = (key, ph, v = '') =>
    `<label class="afind">${I('search', 18)}<input type="search" data-find="${key}" placeholder="${E(ph)}" value="${E(v)}" aria-label="${E(ph)}"></label>`;
  const byKey = (k) => roles.find((r) => r.key === k);
  let ctx,
    board,
    mt,
    di,
    mem,
    sys,
    exp,
    tx,
    role,
    view,
    doc,
    observer,
    selected,
    memoryPane = 'regler';
  let fil = 'all',
    query = '',
    mq = '',
    focusDay = '',
    mdSel = '',
    flowIndex = 0;
  const supports = (p) =>
    ['board.json', 'memory.json', 'decisions.json', 'system.json', 'experiment.json'].includes(p) ||
    /^meetings\/\d{4}-\d\d-\d\d\.json$/.test(p);
  const place = (q, h) => {
    const a = Q(q);
    if (a) a.innerHTML = h;
  };
  function leave() {
    observer?.destroy();
    observer = null;
    ctx = null;
    doc = null;
  }

  const latest = () => board.meetings.at(-1);
  const meetAt = (d) => board.meetings.find((x) => x.date === d);
  const decFor = (d) => arr(di.items).filter((x) => x.date === d);
  const activeIds = (m) => roles.filter((r) => r.key !== 'spanare' || m?.has_scout);
  const action = (d) => ({ buy: 'Köp', sell: 'Sälj', hold: 'Avvakta' })[d.action] || 'Beslut';
  const task = (d) => action(d) + (d.ticker ? ' ' + E(d.ticker) : '');
  const ticker = (t) =>
    ctx.D.instruments && Object.hasOwn(ctx.D.instruments, t)
      ? link('i/' + ref(t), 'Öppna ' + E(t), 'alink', 'up')
      : '';
  function changeURL(str) {
    history.replaceState(null, '', '#/' + str);
  }
  function show(title, body, wide = false, back = null) {
    ctx.dialog(title, `<div class="adoc">${ctx.disclaimer}${body}</div>`, {
      type: wide ? 'awide' : 'adialog',
      back,
    });
    Portraits.paint(Q('#sheet'));
  }
  function sub() {
    const cur = ['metod', 'jamforelse'].includes(ctx.page) ? 'forskning' : ctx.page;
    return `<nav class="anav" aria-label="Styrelsens avdelningar">${sections.map(([key, label, icon]) => `<a href="#/${key}" ${key === cur ? 'aria-current="page"' : ''}>${I(icon, 16)}${label}</a>`).join('')}${ctx.manifest.fixture ? button('source', 'Fryst exempel · ' + date(ctx.D.meta.data_date), 'info', 'astamp') : ''}</nav>`;
  }
  const researchTabs = () =>
    `<div class="aresnav">${[
      ['forskning', 'Resultat'],
      ['metod', 'Metod'],
      ['jamforelse', 'Claude & GPT'],
    ]
      .map(([k, t]) => `<a href="#/${k}" ${ctx.page === k ? 'aria-current="page"' : ''}>${t}</a>`)
      .join('')}</div>`;
  function page(title, body, control = '', extra = '') {
    ctx.main.innerHTML = `<div class="atlas">${sub()}<div class="ahead ${extra}"><div><h1>${title}</h1>${ctx.disclaimer}</div>${control}</div>${ctx.manifest.fixture ? warn('Fryst exempel. Börsdata till ' + yr(ctx.D.meta.data_date) + ', inte aktuella siffror.') : ''}${body}</div>`;
    Portraits.paint(ctx.main);
  }
  function needed(ok, msg = 'Underlaget är ofullständigt för den här vyn.') {
    if (!ok) throw new Error(msg);
  }
  async function open(c) {
    ctx = c;
    const { page: which, path, lazy, validRoute: live } = c;
    document.title = titles[which] + ' · AI-styrelsen';
    const need = {
      styrelsen: ['board', 'decisions'],
      beslut: ['board', 'decisions', 'trades'],
      minne: ['board', 'memory'],
      metod: ['system'],
      system: ['board', 'system'],
      jamforelse: ['experiment'],
      forskning: [],
    }[which];
    const values = await Promise.all(need.map((k) => lazy(k + '.json')));
    if (!live()) return;
    const data = Object.fromEntries(need.map((k, i) => [k, values[i]]));
    board = data.board;
    di = data.decisions;
    tx = data.trades;
    mem = data.memory;
    sys = data.system;
    exp = data.experiment;
    for (const name of need) needed(data[name]);
    if (board) {
      needed(
        Array.isArray(board.meetings) &&
          board.meetings.every(
            (m) => /^\d{4}-\d{2}-\d{2}$/.test(m.date) && Number.isInteger(m.number) && m.number > 0,
          ),
      );
    }
    if (di)
      needed(
        Array.isArray(di.items) &&
          di.items.every(
            (i) =>
              i &&
              /^[a-zA-Z0-9_-]+$/.test(i.id) &&
              Number.isInteger(i.number) &&
              /^\d{4}-\d\d-\d\d$/.test(i.date) &&
              meetAt(i.date)?.number === i.number &&
              typeof i.reason === 'string' &&
              typeof i.ticker === 'string' &&
              ['buy', 'sell', 'hold'].includes(i.action),
          ),
      );
    if (mem)
      needed(
        ['lessons', 'book', 'history', 'archive', 'audits', 'themes', 'qa'].every((k) =>
          Array.isArray(mem[k]),
        ),
      );
    if (sys) needed(sys.rules && sys.tier && Array.isArray(sys.costs));
    if (exp)
      needed(
        ['unavailable', 'collecting', 'ready', 'paused'].includes(exp.status),
        'Okänd status för experimentet.',
      );
    if (which === 'styrelsen') {
      if (!board.meetings.length) return page(titles[which], empty('Inga protokoll har publicerats ännu.'));
      const target = path[0] ? meetAt(path[0]) : latest();
      needed(target, 'Mötet finns inte i den här utgåvan. Välj Möten för senaste protokollet.');
      const loaded = await lazy('meetings/' + target.date + '.json');
      if (!live()) return;
      needed(
        loaded.meeting?.date === target.date &&
          loaded.meeting?.number === target.number &&
          loaded.chair &&
          Array.isArray(loaded.notes),
        'Protokollet matchar inte det valda mötet.',
      );
      mt = loaded;
      role = activeIds(mt.meeting).find((r) => r.key === path[1]) || roles[6];
      view = path[2] === 'flode' ? 'flow' : 'table';
      renderBoard();
    } else if (which === 'beslut') {
      selected = path[0] ? di.items.find((i) => i.id === path[0] || i.trade_id === path[0]) : null;
      if (path[0]) needed(selected, 'Beslutet finns inte i den här utgåvan. Öppna Beslut för hela arkivet.');
      if (selected) {
        const full = await lazy('meetings/' + selected.date + '.json');
        if (!live()) return;
        needed(
          full.meeting?.date === selected.date &&
            full.meeting.number === selected.number &&
            full.chair &&
            Array.isArray(full.notes),
        );
        mt = full;
        doc = tx.trades.find((t) => t.trade_id && t.trade_id === selected.trade_id);
        if (selected.trade_id)
          needed(
            doc &&
              doc.ticker === selected.ticker &&
              doc.side === selected.action &&
              (!selected.outcome ||
                (selected.outcome.ticker === doc.ticker &&
                  selected.outcome.datum === doc.date &&
                  selected.outcome.affär === (doc.side === 'buy' ? 'köp' : 'sälj'))),
            'Affären matchar inte beslutet.',
          );
        showCase();
      } else archive();
    } else if (which === 'minne') {
      memoryPane = ['regler', 'dagbok', 'revision', 'teman', 'arkiv'].includes(path[0]) ? path[0] : 'regler';
      focusDay = meetAt(path[1])?.date || latest()?.date;
      mq = '';
      memory();
    } else if (which === 'forskning') research();
    else if (which === 'metod') method();
    else if (which === 'jamforelse') compare();
    else if (which === 'system') {
      flowIndex = stages.findIndex((x) => x.key === path[0]);
      if (flowIndex < 0) flowIndex = 0;
      architecture();
    }
  }

  // Meeting index, role portraits and geometry.
  function pickMeeting() {
    const m = mt.meeting,
      n = board.meetings.findIndex((x) => x.date === m.date);
    const step = (d, label, ic) =>
      ico('jump', ic, label, board.meetings[n + d] ? `data-day="${board.meetings[n + d].date}"` : 'disabled');
    return `<div class="apick">${step(-1, 'Föregående möte', 'left')}${button('picker', I('calendar', 17) + '<span>Möte ' + m.number + '<em> · ' + date(m.date, true) + '</em></span>', 'down', 'apicker')}${step(1, 'Nästa protokoll', 'right')}</div>`;
  }
  function meetingsDialog() {
    show(
      'Välj möte',
      `<p>Datumet avser mötet. Börsdata och bokföring kan avse andra dagar.</p><div class="apicklist">${[
        ...board.meetings,
      ]
        .reverse()
        .map(
          (m) =>
            `<button data-a="jump" data-day="${m.date}" ${m.date === mt.meeting.date ? 'aria-current="true"' : ''}><span>${num(m.number)}</span><b>${yr(m.date)}<small>${decFor(m.date).map(task).join(' · ') || 'Inga registrerade beslut'}</small></b><small>${usd(m.cost)}</small>${I(m.date === mt.meeting.date ? 'check' : 'right')}</button>`,
        )
        .join('')}</div>`,
    );
  }
  function jump(day) {
    const trg = meetAt(day);
    if (!trg) return;
    ctx.closeDialog();
    location.hash =
      '/styrelsen/' +
      trg.date +
      '/' +
      (role.key === 'spanare' && !trg.has_scout ? 'chair' : role.key) +
      (view === 'flow' ? '/flode' : '');
  }
  const meta = (r) => mt.meeting.models?.[r.key];
  const active = (r) => r.key !== 'spanare' || !!mt.scout;
  function seat(r, x, y) {
    return `<button type="button" class="aseat" data-a="role" data-r="${r.key}" aria-pressed="${r === role}" style="--rx:${x}%;--ry:${y}%;--rc:${r.color}"><span class="aseatorb">${mesh(r.i)}</span><span class="aseatname">${r.name}</span></button>`;
  }
  function table() {
    const list = activeIds(mt.meeting),
      count = list.length,
      m = mt.meeting;
    const locations =
      count === 7
        ? [
            [21, 26],
            [14, 57],
            [33, 83],
            [67, 83],
            [86, 57],
            [79, 26],
            [50, 13],
          ]
        : [
            [17, 29],
            [17, 70],
            [50, 84],
            [83, 70],
            [83, 29],
            [50, 13],
          ];
    const nodes = list.map((r, i) => ({ r, x: locations[i][0], y: locations[i][1] }));
    const lines = nodes
      .map(
        ({ r, x, y }) =>
          `<path d="M500 500L${x * 10} ${y * 10}" class="aspoke ${r === role ? 'sel' : ''}" data-spoke="${r.key}" stroke="${r.color}"/>`,
      )
      .join('');
    const ticks = Array.from({ length: 120 }, (_, i) => {
      const a = (i / 60) * Math.PI;
      const x = 365 * Math.cos(a),
        y = 371 * Math.sin(a),
        z = i % 5 ? 1.014 : 1.04;
      return `M${(500 + x).toFixed(1)} ${(491 + y).toFixed(1)}L${(500 + x * z).toFixed(1)} ${(491 + y * z).toFixed(1)}`;
    }).join('');
    return `<div class="aspace">
 <svg class="atable" viewBox="0 0 1000 1000" preserveAspectRatio="none" fill="none" aria-hidden="true">
 <defs>
 <radialGradient id="glass"><stop stop-color="#122946" stop-opacity=".85"/><stop offset=".64" stop-color="#0e1e35" stop-opacity=".73"/><stop offset="1" stop-color="#1c3550" stop-opacity=".6"/></radialGradient>
 <linearGradient id="steel"><stop stop-color="#396a99"/><stop offset=".22" stop-color="#729bcd"/><stop offset=".5" stop-color="#32679b"/><stop offset=".8" stop-color="#7399bf"/><stop offset="1" stop-color="#285477"/></linearGradient>
 </defs>
 <g stroke="#274569" stroke-width="1.25"><ellipse cx="500" cy="491" rx="429" ry="438" stroke-dasharray="2 8"/><ellipse cx="500" cy="491" rx="389" ry="396"/><ellipse cx="500" cy="491" rx="364" ry="370"/><path d="${ticks}" stroke-width="2"/></g>
 <ellipse cx="500" cy="502" rx="302" ry="296" fill="#060e1a" stroke="#294467" stroke-width="2"/>
 <ellipse cx="500" cy="491" rx="302" ry="296" fill="url(#glass)" stroke="url(#steel)" stroke-width="2"/>
 <ellipse cx="500" cy="491" rx="291" ry="280" stroke="#324f73"/>
 <ellipse cx="500" cy="491" rx="276" ry="267" stroke="#547195" stroke-dasharray="1 9" stroke-width="2"/>
 ${lines}<ellipse cx="500" cy="491" rx="176" ry="159" fill="#0d1d32" stroke="#2c486d" stroke-width="2"/>
 <ellipse cx="500" cy="491" rx="164" ry="145" stroke="#233f64" stroke-width="1.5"/>
 </svg>
 <button type="button" class="ahub" data-a="picker" aria-label="Möte ${m.number}, välj ett annat möte">${logo}<b>Möte ${m.number}</b><small>${yr(m.date)}</small></button>
 ${nodes.map(({ r, x, y }) => seat(r, x, y)).join('')}
 </div>`;
  }
  function pathway() {
    const labels = ['Omvärld', 'Bolagsdata', 'Marknadsläge', 'För', 'Emot', 'Prövning', 'Beslut'];
    return `<div class="apath">${activeIds(mt.meeting)
      .map(
        (r, i) =>
          `<button data-a="role" data-r="${r.key}" aria-pressed="${role === r}" style="--rc:${r.color}"><small>${num(i + 1)}</small>${mesh(r.i)}<b>${r.name}</b><span>${labels[r.i]}</span>${I('right', 16)}</button>`,
      )
      .join('')}</div>`;
  }
  function roleSource(r) {
    switch (r.key) {
      case 'spanare':
        return mt.scout?.läge;
      case 'analyst':
        return mt.notes[0]?.[2];
      case 'sentiment':
        return mt.sentiment?.marknad;
      case 'chair':
        return mt.chair.summary;
      default:
        return mt[r.key];
    }
  }
  function transcript(r) {
    const x = roleSource(r);
    if (!x || !active(r)) return 'Inget inlägg för rollen i det här protokollet.';
    if (r.key === 'sentiment' && x.trim().startsWith('{'))
      return 'Källtexten är avkortad. Läs det sparade fragmentet i protokollet.';
    return abbrev(x, 290);
  }
  const actRole = () => activeIds(mt.meeting).indexOf(role);
  function rolePanel() {
    const r = role,
      i = actRole(),
      n = activeIds(mt.meeting).length,
      has = active(r);
    const tag =
      r.key === 'chair'
        ? 'Ordförandens sammanfattning'
        : r.key === 'analyst'
          ? 'Analys · ' + E(mt.notes?.[0]?.[0] || 'Utdrag')
          : r.key === 'spanare'
            ? 'Omvärldsläge'
            : r.key === 'sentiment'
              ? 'Marknadsläge'
              : 'Ur protokollet';
    return `<div class="arolebody" style="--rc:${r.color}">
 <div class="arow">${mini('Ledamot' + (i >= 0 ? ' &nbsp; ' + num(i + 1) + ' / ' + num(n) : ''))}<div class="aprev">${ico('prevRole', 'left', 'Föregående roll')}${ico('nextRole', 'right', 'Nästa roll')}</div></div>
 <div class="arolehero">${mesh(r.i)}<div><h2>${r.name}</h2><div class="amodel">${has ? model(meta(r)) : 'Inget inlägg'}</div></div></div>
 <p class="atask">${E(r.task)}</p>
 <div class="aexcerpt">${mini(tag)}<p>${transcript(r)}</p></div>
 <div class="arolebuttons">${button('read', 'Läs protokollet', 'arrow', 'afill')}${button('mandate', 'Uppdrag', 'info', 'aoutline')}</div>
 </div>`;
  }
  function rolePanelUpdate(r, sync = true) {
    role = r;
    place('#rolepane', rolePanel());
    Portraits.paint(Q('#rolepane'));
    all('[data-a="role"]').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.r === r.key)));
    all('[data-spoke]').forEach((x) => x.classList.toggle('sel', x.dataset.spoke === r.key));
    if (sync) changeURL('styrelsen/' + mt.meeting.date + '/' + role.key + (view === 'flow' ? '/flode' : ''));
    Q('#message').textContent = r.name + ' vald. ' + r.task;
  }
  function roomArt() {
    return `<div class="aboardbar">${btns(
      'vis',
      [
        ['table', I('council', 15) + 'Bordet'],
        ['flow', I('pulse', 15) + 'Arbetsgång'],
      ],
      view,
    )}${ico('how', 'info', 'Om styrelserummet')}</div><div class="aviz">${view === 'table' ? table() : pathway()}</div>`;
  }

  function renderBoard() {
    const m = mt.meeting,
      dd = decFor(m.date);
    page(
      titles.styrelsen,
      `<div class="aroom"><div class="ascene" id="scene">${roomArt()}</div><section id="rolepane" aria-label="Vald ledamot">${rolePanel()}</section></div>
 <div class="ameta"><div>${I('calendar', 15)} Börsdata <b>${date(m.market_date, true)}</b></div><div>${I('pulse', 16)} Möteskostnad <b>${usd(m.cost)}</b></div><span class="agrow"></span>${button('debate', 'Bull och Bear', 'trade')}${go('reports/' + m.date + '.md', 'Dagsrapport')}</div>
 <div class="atwin"><section class="asec"><div class="arow"><h2>Mötets beslut</h2>${link('beslut', 'Alla beslut')}</div>
 ${dd.map((d) => `<a class="aboarddec" href="#/beslut/${ref(d.id)}">${actionBadge(d)}<div><b>${E(d.ticker || 'Portföljen')} <span>${E(d.name || '')}</span></b><p>${abbrev(d.reason, 142)}</p></div>${I('right')}</a>`).join('') || empty('Inga registrerade beslut.')}
 ${mt.rejected?.length ? button('rejections', 'Avvisade förslag · ' + mt.rejected.length) : ''}</section>
 <section class="asec"><div class="arow"><h2>Mötets lärdom</h2>${link('minne/dagbok/' + m.date, 'Dagbok')}</div><p>${abbrev(mt.chair.lesson || 'Ingen lärdom dokumenterad.', 198)}</p>${button('follow', 'Se uppföljning')}</section></div>
 <div class="afootrow">${link('minne/revision', 'Revisorns granskning', 'alink', 'right')}${link('system', 'Så fungerar systemet')}</div>`,
      pickMeeting(),
      'meetingTitle',
    );
  }
  function roleBy(n) {
    const rolesHere = activeIds(mt.meeting);
    rolePanelUpdate(rolesHere[(actRole() + n + rolesHere.length) % rolesHere.length]);
    Q(n > 0 ? '[data-a=nextRole]' : '[data-a=prevRole]').focus({ preventScroll: true });
  }
  function mandate() {
    const r = role;
    show(
      r.name,
      `<div class="arolehero" style="--rc:${r.color}">${mesh(r.i)}<div><h2>${r.name}</h2><div class="amodel">${model(meta(r))}</div></div></div><p>${r.task} ${r.detail}</p>
 ${pairs([
   ['Möte', yr(mt.meeting.date)],
   ['Modell i anropsloggen', E(meta(r)) || 'Saknas'],
   ['Mandat', r.key === 'chair' ? 'Beslut inom ramarna' : 'Rådgivande'],
 ])}
 ${button('read', 'Läs protokollet', 'arrow', 'afill')}<br>${link('system/' + ['scout', 'board', 'board', 'board', 'board', 'board', 'chair'][r.i], 'Placering i systemet')}`,
    );
  }
  function notesList(rows) {
    return (
      findbox('notes', 'Sök instrument eller text') +
      `<div class="anotes">${rows.map(([t, signal, v]) => `<section class="anote"><div class="arow"><h3>${E(t)} <small>${E(signal)}</small></h3>${ticker(t)}</div>${para(v)}</section>`).join('')}</div><p id="noNote" hidden>Inga träffar i det här mötet.</p>`
    );
  }
  function fullText(r) {
    if (!active(r)) return empty('Inget inlägg för den här rollen på mötet.');
    if (r.key === 'chair')
      return (
        mini('Sammanfattning') +
        para(mt.chair.summary) +
        mini('Att följa upp') +
        para(mt.chair.next) +
        mini('Lärdom') +
        para(mt.chair.lesson) +
        decFor(mt.meeting.date)
          .map((d) => link('beslut/' + ref(d.id), task(d), 'arowlink'))
          .join('')
      );
    if (r.key === 'spanare')
      return (
        mini('Omvärld') +
        para(mt.scout.läge) +
        arr(mt.scout.förslag)
          .map(
            (s) =>
              `<h3>${E(s.ticker)} · ${E(s.tema)}</h3>${mini(E(s.status))}${para(s.varför)}${s.presentation ? para(s.presentation) : ''}${ticker(s.ticker)}`,
          )
          .join('')
      );
    if (r.key === 'analyst')
      return mt.notes.length
        ? `<p>${mt.notes.length} instrument i anropsloggen. Signalerna återges som de registrerades.</p>` +
            notesList(mt.notes)
        : empty('Inga individuella analyser har sparats för mötet.');
    if (r.key === 'sentiment') {
      const t = mt.sentiment?.marknad;
      return (
        (t?.trim().startsWith('{') ? warn('Avkortad källtext. Sparat fragment visas ordagrant.') : '') +
        para(t) +
        (Object.keys(mt.sentiment?.instrument || {}).length
          ? notesList(Object.entries(mt.sentiment.instrument).map(([k, v]) => [k, '', v]))
          : '')
      );
    }
    return para(mt[r.key]);
  }
  function read(r = role, back = null) {
    show(
      r.name + ' · Möte ' + mt.meeting.number,
      `<div class="arow aprovenance">${yr(mt.meeting.date)} · ${model(meta(r))}${go('logs/' + mt.meeting.date + '.json', 'Möteslogg')}</div><p class="aintro">${r.task}</p>${fullText(r)}`,
      true,
      back,
    );
  }
  function debate() {
    show(
      'Bull och Bear · Möte ' + mt.meeting.number,
      `<p>Två perspektiv från samma protokoll. Hela inläggen visas i den ordning de skrevs.</p><div class="adebate">${roles
        .slice(3, 5)
        .map(
          (r) =>
            `<section><div class="arolehero" style="--rc:${r.color}">${mesh(r.i)}<div><h2>${r.name}</h2><small>${model(meta(r))}</small></div></div>${fullText(r)}</section>`,
        )
        .join('')}</div>${button('readRisk', 'Läs riskbedömningen')}`,
      true,
    );
    Q('#sheet').classList.add('atwocol');
  }

  // Decision index. Direction on the chart is always the instrument minus ACWI,
  // including after a sale. No transaction return or win rate is inferred here.
  const actionBadge = (d) => `<span class="atag a${d.action}">${action(d)}</span>`;
  const pp = (v) => (valid(v) ? (v > 0 ? '+' : '') + fmt(v * 100, 2) + ' pp' : '—');
  const perf = (d) => d.outcome?.mot_acwi;
  function ledger() {
    const q = nsearch(query);
    const rows = di.items
      .filter(
        (d) =>
          (fil === 'all' || d.action === fil) &&
          nsearch([d.ticker, d.name, d.reason, d.date, 'möte ' + d.number].join(' ')).includes(q),
      )
      .reverse();
    const size = Math.max(...di.items.map((d) => (valid(perf(d)) ? Math.abs(perf(d)) : 0)), 0.0001);
    return `<div class="arow acount" aria-live="polite">${mini(rows.length + ' av ' + di.items.length + ' beslut')}</div>
 ${
   rows.length
     ? `<div class="aledger">
 <div class="aledgerrow alegend"><span>Beslutsdag</span><span>Åtgärd</span><span>Instrument</span><span>Motivering</span><span>Instrument mot ACWI</span><i></i></div>
 ${rows
   .map((d) => {
     let y = perf(d);
     return `<a class="aledgerrow" href="#/beslut/${ref(d.id)}">
 <span class="aldate">${date(d.date)}<small>Möte ${d.number}</small></span>${actionBadge(d)}
 <div class="alname"><strong>${E(d.ticker || 'Portföljen')}</strong><small>${E(d.name || 'Inga order')}</small></div>
 <p>${abbrev(d.reason, 125)}</p>
 <div class="albar">${valid(y) ? `<div class="acenterbar"><i style="width:${(Math.abs(y) / size) * 50}%;${y < 0 ? 'right:50%;background:#c298ff' : 'left:50%'}"></i></div><b>${pp(y)}</b>` : `<small>${d.action === 'hold' ? 'Ingen affär' : 'Utfall saknas'}</small>`}</div>
 ${I('right', 16)}</a>`;
   })
   .join('')}</div>`
     : empty('Inga matchande beslut. Prova ett annat sökord eller välj Alla.') +
       button('clear', 'Rensa urval', 'close')
 }`;
  }
  function archive() {
    page(
      titles.beslut,
      `<div class="atools">${findbox('archive', 'Sök instrument, datum eller motiv', query)}
 <div id="afilter">${filterChoices()}</div></div>
 <p class="amuted">Instrumentets rörelse mot ACWI i SEK efter affären. Positivt efter sälj betyder att instrumentet gick bättre än index.</p>
 <div id="aledger">${ledger()}</div>
 ${warn(E(di.reliability || 'Underlagets tillförlitlighet saknas.'))}`,
      button('pp', 'Så mäts utfallet', 'info', 'aoutline'),
    );
  }
  const filterChoices = () =>
    btns(
      'df',
      [
        ['all', 'Alla'],
        ['buy', 'Köp'],
        ['sell', 'Sälj'],
        ['hold', 'Avvakta'],
      ],
      fil,
    );
  function explainOutcome() {
    show(
      'Instrument mot ACWI',
      para(
        'Utfallet jämför instrumentets kurs i SEK från affärskursen med ACWI i SEK från affärsdagens stängning. Båda följs till senaste kursdag i facit. Skillnaden visas i procentenheter (pp).',
      ) +
        para(
          'En stapel åt höger betyder att instrumentet utvecklades bättre än ACWI. Vid försäljning följer värdet det sålda instrumentet. Det är ingen beräkning av portföljens realiserade resultat. Horisonten varierar mellan affärerna.',
        ) +
        warn(E(di.reliability || missing)) +
        go('src/learning.py', 'Beräkning i källkoden'),
    );
  }
  function caseOutcome(d) {
    const x = d.outcome;
    if (d.action === 'hold')
      return empty('Mötet ledde inte till en affär. Det finns därför ingen affärskurs att jämföra.');
    if (!x)
      return empty(
        doc?.date > (di.outcome_date || ctx.D.meta.data_date)
          ? 'Affären bokfördes efter senaste kursdagen. Utfall saknas tills nya kurser har bearbetats.'
          : 'Inget utfall i publicerat facit.',
      );
    const out = [
      ['Instrument', x.kurs_sedan_sek],
      ['MSCI ACWI', x.acwi_sedan_sek],
    ];
    const scale = Math.max(...out.map(([, v]) => (valid(v) ? Math.abs(v) : 0)), 0.0001);
    return `<div class="aoutcome"><div class="arow"><div>${mini('Mot ACWI · SEK')}<strong>${pp(x.mot_acwi)}</strong></div>${ico('pp', 'info', 'Förklaring av utfall')}</div>
 ${out.map(([s, v], i) => `<div class="aoutbar"><span>${s}</span><div class="acenterbar"><i style="width:${valid(v) ? (Math.abs(v) / scale) * 49 : 0}%;${v < 0 ? 'right' : 'left'}:50%;background:${i ? '#b59eff' : '#71bdff'}"></i></div><b>${pct(v)}</b></div>`).join('')}
 <p>${date(x.datum)} – ${yr(di.outcome_date || ctx.D.meta.data_date)} · ${E(x.börsdagar_sedan ?? '—')} börsdagar</p></div>
 ${d.action === 'sell' ? '<p>Jämförelsen visar hur det sålda instrumentet utvecklades efter försäljningen.</p>' : ''}
 ${warn('För lite data för en säker slutsats. Se jämförelsens längd ovan.')}`;
  }
  function meetingVoices(d) {
    const tk = d.ticker;
    const note = mt.notes.find((x) => x[0] === tk);
    const sent = mt.sentiment?.instrument?.[tk];
    const cards = activeIds(mt.meeting)
      .filter((r) => r.key !== 'chair')
      .map((r) => {
        let t = '',
          k = r.key;
        if (k === 'analyst') t = note?.[2];
        else if (k === 'sentiment') t = sent;
        else if (k === 'spanare') t = mt.scout?.förslag?.find((s) => s.ticker === tk)?.presentation;
        else if (tk) {
          const lines = String(mt[k] || '').split('\n');
          const line = lines.find((l) =>
            l.split(/[^A-Za-z0-9.-]+/).some((x) => x.replace(/[.]+$/, '') === tk),
          );
          if (line) {
            const j = line.indexOf(tk),
              before = j <= 40 ? 0 : j - 32;
            t = (before ? '…' : '') + line.slice(before);
          }
        }
        return `<button type="button" class="avoice" data-a="voice" data-r="${k}">${mesh(r.i)}<span><b>${r.name}</b><small>${t ? abbrev(t, 155) : 'Läs hela mötesinlägget'}</small></span>${I('right', 16)}</button>`;
      })
      .join('');
    return `<p class="amuted">Analytikerns och Sentiments uppgifter är strukturerade per instrument när de finns. Bull, Bear och Risk visas som textträffar i protokollet. En träff behöver inte vara en rekommendation.</p>${cards}`;
  }
  const step = (i, title, content, expanded = false) =>
    `<details class="astep" ${expanded ? 'open' : ''}><summary><span>${num(i)}</span><b>${title}</b>${I('down', 17)}</summary><div class="astepbody">${content}</div></details>`;
  function showCase() {
    const d = selected,
      x = mt.theses?.[d.ticker],
      th = x?.at_meeting || x?.before;
    const related = di.items.filter((k) => d.ticker && k.ticker === d.ticker && k.id !== d.id);
    const trade = doc
      ? pairs([
          ['Bokförd', yr(doc.date) + ' · ' + E(doc.time)],
          ['Antal', fmt(doc.shares, 6, 0)],
          ['Kurs', fmt(doc.price, 4, 2) + ' ' + E(doc.currency)],
          ['Belopp', money(doc.value_sek, 2)],
          ['Avgift', money(doc.fee_sek, 2)],
          ['Källa', E(doc.price_source)],
        ]) + ticker(d.ticker)
      : para(d.action === 'hold' ? 'Inga order.' : d.status || 'Uppgift om bokföring saknas.');
    const thesis = th?.tes
      ? mini(x?.at_meeting ? 'Ordförandens tes vid mötet' : 'Tes i underlaget före mötet') +
        para(th.tes) +
        (th.sälj_om ? mini('Säljvillkor') + para(th.sälj_om) : '')
      : empty('Ingen separat tes i mötesunderlaget.');
    page(
      titles.beslut,
      `<div class="acase"><article class="acasebody">
 <div class="acasetitle"><div class="arow">${actionBadge(d)}<small>Möte ${d.number} · ${yr(d.date)}</small></div>
 <h2>${E(d.ticker || 'Portföljen')} <span>${E(d.name || '')}</span></h2>${para(d.reason)}${valid(d.target_weight) ? mini('Målvikt &nbsp; ' + pct(d.target_weight, 2, false)) : ''}</div>
 <div class="achapters">${step(1, 'Investeringstes', thesis)}
 ${step(2, 'Argument och risk', meetingVoices(d), true)}
 ${step(3, 'Ordförandens beslut', para(mt.chair.summary) + link('styrelsen/' + d.date + '/chair', 'Till styrelserummet'))}
 ${step(4, doc ? 'Bokföring · ' + date(doc.date) : 'Bokföring', trade)}
 ${step(5, 'Lärdom och uppföljning', '<p class="amuted">Mötets anteckningar gäller hela portföljen. Någon koppling till enskilda lärdomar har inte fastställts.</p>' + mini('Lärdom') + para(mt.chair.lesson) + mini('Följs upp') + para(mt.chair.next) + link('minne/dagbok/' + d.date, 'Öppna dagboken'))}</div></article>
 <aside><div class="asec"><h2>Utfall efter affären</h2>${caseOutcome(d)}${related.length ? '<h3>Fler beslut om ' + E(d.ticker) + '</h3>' + related.map((k) => link('beslut/' + ref(k.id), task(k) + ' · ' + yr(k.date), 'arowlink')).join('') : ''}</div>
 <div class="acasefoot">${link('styrelsen/' + d.date + '/chair', 'Möte ' + d.number)}${go('reports/' + d.date + '.md', 'Dagsrapport')}</div></aside></div>`,
      link('beslut', I('back', 16) + ' Alla beslut', 'aoutline', ''),
    );
  }

  // Institutional memory: an edge only indicates a full literal date in the evidence.
  // No inference from topic similarity, shortened dates or ordering.
  function refs(r) {
    return board.meetings.filter((m) => String(r.belägg || '').includes(m.date));
  }
  function memoryNav() {
    return `<div class="amemnav">${[
      ['regler', 'Lärdomsbok'],
      ['dagbok', 'Dagbok'],
      ['revision', 'Revision'],
      ['teman', 'Teman'],
      ['arkiv', 'Arkiv'],
    ]
      .map(([k, t]) => `<a href="#/minne/${k}" ${memoryPane === k ? 'aria-current="page"' : ''}>${t}</a>`)
      .join('')}</div>`;
  }
  function memory() {
    let active = memoryPane === 'regler',
      archived = memoryPane === 'arkiv';
    let r = active ? mem.book : archived ? mem.archive : mem.themes;
    mdSel = '';
    const desc = active
      ? 'Regler som styrelsen tar med till nästa möte. ' +
        ['rutin', 'hypotes', 'belagd'].map((k) => mem.book.filter((r) => r.status === k).length + ' ' + k).join(' · ') + '.'
      : archived
        ? 'Strukna regler ligger kvar här. De ingår inte i den aktuella lärdomsboken.'
        : 'Spanarens arbetshypoteser om behov, möjliga vinnare och berörda instrument.';
    page(
      titles.minne,
      `${memoryNav()}${
        memoryPane === 'dagbok'
          ? diary()
          : memoryPane === 'revision'
            ? reviewer()
            : `<section class="amem">
 <div class="amemhead"><div>${mini(active ? 'Aktiv bok' : archived ? 'Historik' : 'Omvärld')}<h2>${r.length} ${active ? 'aktiva regler' : archived ? 'strukna regler' : 'teman'}</h2><p>${desc}</p>
 ${active ? link('minne/revision', 'Senaste granskningen') : link('minne/regler', 'Till lärdomsboken')}</div>
 ${active ? '<div id="evidence"></div>' : mini(archived ? 'Bevarade i arkivet' : 'Från Spanaren')}</div>
 <div class="atools">${findbox('memory', active || archived ? 'Sök regler, datum eller belägg' : 'Sök tema eller instrument', mq)}<span id="mcount" class="amuted" aria-live="polite"></span></div>
 <div id="mrows"></div></section>`
      }`,
      button('memoryHelp', 'Om minnet', 'info', 'aoutline'),
    );
    if (memoryPane === 'dagbok') {
      const holder = Q('.adates'),
        selectedDay = Q('.adates a[aria-current]');
      if (holder && selectedDay) {
        holder.scrollLeft = selectedDay.offsetLeft - (holder.clientWidth - selectedDay.offsetWidth) / 2;
        holder.scrollTop = selectedDay.offsetTop - (holder.clientHeight - selectedDay.offsetHeight) / 2;
      }
    }
    if (active) {
      place('#evidence', threads());
      Q('#evidence').addEventListener('click', (event) => {
        const svg = event.target.closest('svg[role=img]');
        if (!svg) return;
        const meetings = board.meetings.slice(-20),
          rect = svg.getBoundingClientRect();
        const i = Math.round(
          ((((event.clientX - rect.left) * 520) / rect.width - 12) / 496) * (meetings.length - 1),
        );
        if (!meetings[i]) return;
        const sel = Q('#dateFilter');
        sel.value = mdSel === meetings[i].date ? '' : meetings[i].date;
        sel.dispatchEvent(new Event('change', { bubbles: true }));
      });
    }
    if (active || archived || memoryPane === 'teman') memRows();
  }
  function threads() {
    const meetings = board.meetings.slice(-20),
      rules = mem.book;
    if (!rules.length || !meetings.length) return empty('Inga kopplingar i underlaget.');
    const px = (i, n) => (n === 1 ? 260 : 12 + (i / (n - 1)) * 496);
    const edge = (x, y, j) =>
      `<path d="M${x} 12C${x} 68 ${y} 30 ${y} 86" stroke="${j ? '#75e0df' : '#639bd8'}" stroke-width="${j ? 2 : 1.35}" opacity="${mdSel ? (j ? 1 : 0.13) : 0.66}"/>`;
    return `<div class="arow">${mini('Möten → aktiva regler')}${ico('mapHelp', 'info', 'Om kopplingarna')}</div>
 <svg role="img" aria-label="Linjer från mötesdatum som nämns i beläggen till respektive regel. Välj ett datum nedanför." viewBox="0 0 520 100" fill="none">
 ${rules
   .map((r, j) => {
     let y = px(j, rules.length);
     return (
       refs(r)
         .filter((m) => meetings.includes(m))
         .map((m) => edge(px(meetings.indexOf(m), meetings.length), y, mdSel === m.date))
         .join('') + `<circle cx="${y}" cy="87" r="4" fill="#57d3ca"/>`
     );
   })
   .join('')}
 ${meetings.map((m, i) => `<circle cx="${px(i, meetings.length)}" cy="12" r="5" fill="${mdSel === m.date ? '#ffffff' : '#78baff'}"/>`).join('')}</svg>
 <label class="adatefilter">${I('filter', 15)}<select id="dateFilter" aria-label="Filtrera regler efter datum i belägg"><option value="">Alla datum i beläggen</option>${board.meetings.map((m) => `<option value="${m.date}" ${m.date === mdSel ? 'selected' : ''}>Möte ${m.number} · ${yr(m.date)}</option>`).join('')}</select></label>`;
  }
  // Status is computed by the backend. The client only explains it.
  function statusText(r) {
    if (r.status === 'rutin') return 'Räkning, datatolkning eller arbetssätt. Gäller alltid och prövas inte mot affärer.';
    const ev = mem.evidence || {};
    return r.status === 'hypotes'
      ? 'En hypotes är ett argument bland andra, aldrig ensamt skäl för ett beslut.' +
          (valid(ev.min_tickers)
            ? ' Belagd kräver att utfallet stöder regeln i minst ' + ev.min_tickers + ' instrument' +
              (valid(ev.min_new) ? ', varav minst ' + ev.min_new + ' i affärer som knöts till regeln redan vid beslutet' : '') + '.'
            : '')
      : 'Utfallen stöder regeln, även i affärer som gjordes efter att den skrevs.';
  }
  // The rule's track record: each trade against ACWI, measured and frozen by the backend.
  function trial(r) {
    const p = r.prövning;
    if (!p) return '';
    const days = mem.evidence?.min_days ?? 20,
      cases = arr(p.affärer),
      cell = (n, t, c) => `<div class="${c}"><b>${E(n ?? 0)}</b><span>${t}</span></div>`,
      word = { för: 'Talar för', emot: 'Talar emot', brus: 'Brus', väntar: 'Väntar på utfall' };
    return `${mini('Prövning mot utfall')}
 ${r.varning ? `<p class="atrialwarn">${I('info', 15)}<span>${E(r.varning)}</span></p>` : ''}
 <div class="atrial">${cell(p.för, 'för', 'pro')}${cell(p.emot, 'emot', 'con')}${cell(p.brus, 'brus', '')}${cell(p.väntar, 'väntar', '')}</div>
 ${
   cases.length
     ? `<ul class="atrials">${[...cases]
         .reverse()
         .map((c) => {
           const [t, d] = String(c.affär).split(' ');
           return `<li class="t-${{ för: 'pro', emot: 'con' }[c.utslag] || 'mute'}"><span><b>${E(t)}</b> ${E(c.sida)} ${date(d)}<small>${c.följde ? 'Följde regeln' : 'Bröt mot regeln'}${c.ny ? ' · knuten vid beslutet' : ''}</small></span><span>${E(word[c.utslag] || c.utslag)}${valid(c.mot_acwi) ? `<small>${pp(c.mot_acwi)} mot ACWI</small>` : ''}</span></li>`;
         })
         .join('')}</ul>`
     : para('Ingen genomförd affär är knuten till regeln än.')
 }
 <small class="atrialnote">Antal instrument. Utfallet mäts mot ACWI i kronor ${E(days)} börsdagar efter affären. För en försäljning är det bra om aktien sedan går sämre än index.</small>`;
  }
  function memRows() {
    const k = memoryPane,
      source = k === 'regler' ? mem.book : k === 'arkiv' ? mem.archive : mem.themes;
    const entries = source
      .map((r, i) => ({ r, i }))
      .filter(
        ({ r }) =>
          (!mdSel || refs(r).some((x) => x.date === mdSel)) &&
          nsearch(Object.values(r).filter((v) => typeof v === 'string' || Array.isArray(v)).join(' ')).includes(nsearch(mq)),
      );
    place('#mcount', entries.length + ' av ' + source.length);
    place(
      '#mrows',
      entries
        .map(({ r, i }) => {
          let theme = k === 'teman',
            arc = k === 'arkiv';
          const badges = theme
            ? arr(r.tickers)
                .map((t) => ticker(t) || `<span class="atag">${E(t)}</span>`)
                .join(' ')
            : refs(r)
                .map((m) =>
                  link('minne/dagbok/' + m.date, 'Möte ' + m.number + ' · ' + date(m.date), 'atag', ''),
                )
                .join(' ');
          return `<details class="arule"><summary><span class="aruleid">${num(i + 1)}</span><div><div class="arow">${mini(E(theme ? r.status : arc ? 'Struken' : r.status || r.typ), theme || arc ? '' : 'as-' + ({ rutin: 'rutin', hypotes: 'hypotes', belagd: 'belagd' }[r.status] || 'typ'))}${!theme && !arc && r.varning ? mini('Motsägs', 'as-warn') : ''}<small>${date(r.struken || r.uppdaterad || r.sedan, true)}</small></div><b>${E(theme ? r.tema : r.regel)}</b></div>${I('down', 18)}</summary>
 <div class="arulebody">${theme ? mini('Behov') + para(r.behov) + mini('Vem kan gynnas?') + para(r.vem_tjänar) : ''}
 ${theme || arc || !r.status ? '' : mini('Status · ' + E(r.status)) + para(statusText(r)) + trial(r)}
 ${mini('Belägg i underlaget')}${para(r.belägg)}<div class="achips">${badges}</div>
 <small>${arc ? 'Struken av ' + E(r.av || 'okänd') + ' · ' : ''} Registrerad ${yr(r.sedan)}</small></div></details>`;
        })
        .join('') || empty('Inga poster i det här urvalet.') + button('mclear', 'Rensa urval', 'close'),
    );
  }
  function diary() {
    const list = mem.lessons,
      next = list.find((d) => d.date === focusDay) || list.at(-1);
    if (!next) return empty('Inga dagliga lärdomar har publicerats.');
    const m = meetAt(next.date),
      linked = mem.book.filter((r) => refs(r).includes(m));
    return `<div class="adiary"><div class="adates" aria-label="Dagliga lärdomar">${[...list]
      .reverse()
      .map(
        (d) =>
          `<a href="#/minne/dagbok/${E(d.date)}" ${d.date === next.date ? 'aria-current="date"' : ''}><span></span><b>${date(d.date)}</b><small>Möte ${E(meetAt(d.date)?.number ?? '—')}</small></a>`,
      )
      .join('')}</div>
 <article>${mini('Daglig lärdom · ' + yr(next.date))}<h2>Möte ${E(m?.number ?? '—')}</h2>${para(next.text)}
 ${m ? link('styrelsen/' + m.date + '/chair', 'Öppna mötet') : ''}
 <h3>Regler som nämner datumet</h3>
 ${linked.map((r) => step(mem.book.indexOf(r) + 1, E(r.regel), para(r.belägg))).join('') || empty('Inget fullständigt datum från den här dagen i de aktiva reglernas belägg.')}
 ${link('minne/regler', 'Till lärdomsboken')} </article></div>`;
  }
  function reviewer() {
    const a = mem.audits.at(-1);
    return `<div class="atwin arevision"><article class="asec">
 <div class="arolehero" style="--rc:#9bcaef">${mesh(7)}<div><h2>Revisorn</h2><small>${model(mem.reviewer)} · Veckogranskning</small></div></div>
 <p>Läser arkiv, utfall och beslutslogg. Granskar lärdomarna separat från portföljens ordinarie möten.</p>
 ${
   a
     ? `${pairs([
         ['Granskning', yr(a.date)],
         ['Kostnad', usd(a.kostnad_usd)],
       ])}<h3>Till styrelsen</h3>${para(a.till_styrelsen)}
 ${button('audit', 'Hela rapporten', 'arrow', 'afill')}`
     : empty('Ingen publicerad granskning.')
 }</article>
 <div class="asec"><h2>Ändringar i boken</h2>${
   [...mem.history]
     .reverse()
     .map((h, i) =>
       step(
         i + 1,
         yr(h.date) + ' · ' + E(h.av || 'ändring'),
         mini(E(h.antal ?? '—') + ' regler') + para(h.ändring),
         i === 0,
       ),
     )
     .join('') || empty('Ändringslogg saknas.')
 }
 ${link('minne/arkiv', 'Strukna regler · ' + mem.archive.length)}</div></div>
 ${mem.qa.length ? `<section class="asec"><h2>Ägarens frågor</h2>${mem.qa.map((x, i) => step(i + 1, yr(x.date) + ' · ' + E(x.fråga), para(x.svar))).join('')}</section>` : ''}`;
  }

  // Research reads the backend's supplied series, including its initial observation.
  // Rescaling to screen coordinates is handled by the existing portfolio plot.
  let fees = false,
    zoomed;
  function chartConfig() {
    if (ctx.page === 'jamforelse') {
      return {
        title: 'Avkastning i SEK',
        research: true,
        paired: true,
        range: 'start',
        ranges: [{ key: 'start', name: 'Pilotperiod' }],
        series: [{ name: 'Claude' }, { name: 'GPT' }],
        points: exp.series.points.map((p) => ({ d: p.d, values: [p.claude, p.gpt] })),
      };
    }
    const perf = ctx.D.performance,
      after = fees ? 'nav_after_ai' : 'nav';
    const pts = perf?.unit === 'fraction_since_start' ? arr(perf.points) : [];
    return {
      title: 'Avkastning i SEK',
      research: true,
      range: 'start',
      ranges: [{ key: 'start', name: 'Sedan start' }],
      series: [{ name: fees ? 'Efter AI-kostnad' : 'Portfölj' }, { name: 'MSCI ACWI' }],
      points: pts.map((p, i) => ({ d: p.d, run: p.run, start: i === 0, values: [p.v?.[after], p.v?.ACWI] })),
    };
  }
  function drawResearch() {
    observer?.destroy();
    const cfg = chartConfig(),
      root = Q('#rchart');
    if (!cfg.points.some((p) => valid(p.values[0]))) {
      root.innerHTML = empty('Serien saknas i det här underlaget.');
      place('#figCaption', '');
      return;
    }
    observer = mountPlot(root, cfg);
    const b = Q('[data-act=expand]', root);
    if (b) {
      b.removeAttribute('data-act');
      b.dataset.a = 'zoomResearch';
    }
    place(
      '#figCaption',
      cfg.paired
        ? 'Gemensam period i SEK. Luckor visas utan interpolation.'
        : fees
          ? E(ctx.D.metrics?.after_ai_cost_method || 'Metoduppgift saknas.')
          : 'Portföljens andelsvärde efter handelsavgifter. Insättningar räknas inte som avkastning.',
    );
  }
  function researchZoom() {
    show(
      'Avkastning i SEK',
      `<div id="rzoom" class="panel ${ctx.page === 'jamforelse' ? 'paired' : ''}"></div>`,
      true,
    );
    zoomed = mountPlot(Q('#rzoom'), { ...chartConfig(), expanded: true });
    const b = Q('#rzoom [data-act=table]');
    if (b) {
      b.removeAttribute('data-act');
      b.dataset.a = 'obs';
    }
  }
  function observations() {
    const cfg = chartConfig();
    if (cfg.paired) {
      zoomed?.destroy();
      zoomed = null;
      show('Portföljer i SEK', pilotTable(cfg), true);
      return;
    }
    zoomed?.destroy();
    zoomed = null;
    show(
      'Rapportserien',
      `<p>Första raden är startpunkten. Därefter visas mötena i rapportordning.</p>
 <div class="aseries"><div><b>Kursdag</b><b>${cfg.series[0].name}</b><b>ACWI</b></div>
 ${cfg.points.map((p) => `<div><span>${date(p.d)}<small>${p.start ? 'Start' : 'Körning ' + date(p.run)}</small></span><b>${pct(p.values[0])}</b><b>${pct(p.values[1])}</b></div>`).join('')}</div>`,
      true,
    );
  }
  function research() {
    const d = ctx.D,
      metrics = d.metrics || {},
      perf = d.performance || {};
    const last = arr(perf.points).at(-1)?.v;
    const rr = (k, title, f) => {
      let r = metrics[k];
      return [
        title,
        `${r?.tillräckligt === true && valid(r.value) ? f(r.value) : r?.tillräckligt === false ? 'För lite data' : 'Saknas'}<small>n = ${E(r?.n ?? '—')}${valid(r?.min_n) ? ' · minst ' + r.min_n : ''}</small>`,
      ];
    };
    page(
      titles.forskning,
      `<div class="aqblock">${mini('Huvudfråga · ' + yr(d.meta.start_date) + ' – ' + yr(d.meta.data_date))}<h2>Slår styrelsen MSCI ACWI i SEK efter avgifter?</h2>
 <div class="arstats">${[
   ['Portfölj', pct(last?.nav)],
   ['MSCI ACWI', pct(last?.ACWI)],
   ['Skillnad', valid(metrics.excess_acwi_pp) ? fmt(metrics.excess_acwi_pp) + ' pp' : '—'],
   ['Efter AI-kostnad¹', pct(metrics.after_ai_cost_ret)],
 ]
   .map(([l, v]) => `<div><small>${l}</small><b>${v}</b></div>`)
   .join('')}</div>
 <p>Från samma rapportserie · ${E(perf.date_count ?? '—')} kursdagar. ¹ Ett alternativt förlopp där API-kostnaden dras från kassan.</p></div>
 <div class="aresearch"><div class="asec">
 ${btns(
   'fee',
   [
     ['off', 'Portfölj'],
     ['on', 'Efter AI-kostnad'],
   ],
   fees ? 'on' : 'off',
 )}
 <div id="rchart"></div><div class="arow">${button('obs', 'Alla observationer', 'table')}${link('metod', 'Metod')}</div><p class="amuted" id="figCaption"></p></div>
 <div class="asec"><h2>Vad räcker datan till?</h2>${warn('Resultatet är beskrivande. Skillnaden mot ACWI bygger på värden före avrundning. Tidsserien ger inget säkert svar på om styrelsen har ett varaktigt övertag.')}
 ${pairs([rr('volatility', 'Volatilitet', pct), rr('sharpe', 'Sharpekvot', fmt), rr('drawdown', 'Största nedgång', pct)])}
 ${button('riskMath', 'Definitioner', 'info')}<br>${link('jamforelse', 'Studien med Claude och GPT', 'aoutline')}</div></div>`,
      researchTabs(),
      'researchTitle',
    );
    drawResearch();
  }
  function method() {
    const rules = sys.rules;
    const parts = [
      ['Startkapital', money(ctx.D.meta.start, 0)],
      ['Maximal vikt', pct(rules.max_position_weight, 0, false)],
      ['Order per möte', 'Högst ' + E(rules.max_orders_per_day ?? '—')],
      ['Antal innehav', 'Högst ' + E(rules.max_positions ?? '—')],
      ['Courtage', valid(sys.fees?.commission) ? pct(sys.fees.commission, 2, false) : missing],
      ['Valutaväxling', valid(sys.fees?.fx_fee) ? pct(sys.fees.fx_fee, 2, false) : missing],
      ['Belåning och blankning', 'Ej tillåtet'],
    ];
    page(
      'Metod och källor',
      `<div class="atwin amethod"><div class="asec"><h2>Så följs experimentet</h2>
 ${step(1, 'Urval och beslut', para('Koden väljer kandidater ur marknadsunderlaget. Styrelsen läser bolagsdata, kurser, nyheter och tidigare erfarenheter. Ordföranden fattar beslut som kontrolleras mot fasta regler.') + link('system', 'Följ informationsflödet'), true)}
 ${step(2, 'Från order till bokföring', para('Pappersaffärer bokförs med marknadsdata. ' + (sys.execution?.delay_minutes ? 'Koden söker en kurs från ' + sys.execution.delay_minutes + ' minuter efter börsens öppning inom ett fönster på ' + (sys.execution.window_minutes ?? '—') + ' minuter. ' : '') + 'Därför kan beslutsdag, affärsdag och senaste värderingsdag vara olika.') + link('beslut', 'Utforska besluten'))}
 ${step(3, 'Jämförelse och kostnader', para('Andelsvärdet tar hänsyn till insättningar. Jämförelsen gäller ACWI i kronor sedan samma startpunkt. Skillnaden i procentenheter levereras före avrundning. Den historiska rapportserien kan avvika från översiktens senare bokförda värde. Mötets ord återges som de skrevs och kan innehålla fel.') + para(ctx.D.metrics?.after_ai_cost_method) + go('src/webdata.py', 'Serie och beräkningar'))}
 ${step(4, 'Begränsningar', para('En kort period, överlappande prognoser och gemensamma marknadsrörelser begränsar slutsatserna. Simulerad handel återger inte all friktion vid riktiga köp. Historiska kurser kan redan ha förekommit i modellernas träning. Ändringar av policy och modellval kan påverka jämförbarheten.'))}
 ${step(
   5,
   'Placeringspolicy',
   para(sys.policy) +
     arr(sys.policies)
       .slice()
       .reverse()
       .map((h) => `<details><summary>${yr(h.date)}</summary>${para(h.motivering)}${para(h.text)}</details>`)
       .join(''),
 )}
 </div><aside class="asec"><h2>Ägarens ramar</h2>${pairs(parts)}<p class="amuted">Avgifter och tid för bokföring hämtas ur den aktuella konfigurationen. En snävare placeringspolicy kan gälla vid ett enskilt möte.</p>
 <div class="afootrow">${go('config.yaml', 'Konfiguration')}${go('src/portfolio.py', 'Portföljkod')}</div>
 ${pairs([
   ['Börsdata', yr(ctx.D.meta.data_date)],
   ['Publiceringsunderlag', ctx.manifest.fixture ? 'Fryst exempel' : 'Exporterad rapport'],
   ['Schema', E(ctx.manifest.schema_version)],
   ['Utgåva', E(ctx.manifest.snapshot_id)],
 ])}
 ${button('source', 'Datakällor', 'info')}</aside></div>`,
      researchTabs(),
      'researchTitle',
    );
  }
  function pilotTable(cfg) {
    return `<p>Avkastning i SEK sedan pilotens start.</p><div class="aseries"><div><b>Kursdag</b><b>Claude</b><b>GPT</b></div>
 ${cfg.points.map((p) => `<div><span>${yr(p.d)}</span><b>${pct(p.values[0])}</b><b>${pct(p.values[1])}</b></div>`).join('')}</div>`;
  }

  function compare() {
    const live = exp.status !== 'unavailable';
    const n = exp.forecasts,
      ok =
        live &&
        n?.tillräckligt === true &&
        valid(n.n_raw) &&
        valid(n.n_effective) &&
        n.n_effective > 0 &&
        n.n_raw >= n.n_effective;
    function cell(o, field, kind) {
      const v = o?.[field];
      if (!live || !valid(v)) return '—';
      if (kind === 'score' && !ok) return 'För lite data';
      return kind === 'pct' ? pct(v) : kind === 'usd' ? usd(v) : kind === 'score' ? fmt(v, 3) : fmt(v, 0);
    }
    const rows = [
      ['Avkastning', 'ret', 'pct'],
      ['Brier Skill Score', 'bss', 'score'],
      ['API-kostnad', 'cost_usd', 'usd'],
    ];
    const info = {
      unavailable: 'Inga pilotdata är publicerade',
      collecting: 'Datainsamling',
      ready: 'Publicerade mätvärden',
      paused: 'Pausad pilot',
    };
    const r = exp.reviewer;
    const ps = exp.series;
    const hasSeries =
      live &&
      ps?.unit === 'fraction_since_start' &&
      Array.isArray(ps.points) &&
      ps.points.length >= 2 &&
      ps.points.every(
        (p, i) =>
          typeof p?.d === 'string' &&
          /^\d{4}-\d\d-\d\d$/.test(p.d) &&
          (!i || ps.points[i - 1].d < p.d) &&
          ['claude', 'gpt'].every((k) => p[k] === null || valid(p[k])),
      ) &&
      ps.points.filter((p) => valid(p.claude) && valid(p.gpt)).length >= 2 &&
      ps.points[0].d === exp.period?.start &&
      ps.points.at(-1).d === exp.period?.end;
    const sample = live && valid(n?.n_raw) && valid(n?.n_effective);
    const evidence = live && r?.tillräckligt === true && valid(r?.n) && r.n > 0;
    page(
      titles.jamforelse,
      `<div class="aqblock">${mini('Pilotprotokoll · fas 1 · ' + E(info[exp.status]))}<h2>Tillför en oberoende röst bättre beslut per API-krona?</h2>
 <p>Försöket jämför en hel styrelse med en ensam skuggordförande. Det går inte att isolera vilken modellfamilj som är bäst.</p></div>
 <div class="aresearch"><section class="asec">
 <div class="arow"><h2>Som förvaltare</h2>${ico('pilot', 'info', 'Om piloten')}</div>
 ${hasSeries ? '<div id="rchart" class="paired"></div><p id="figCaption" class="amuted"></p>' + button('obs', 'Alla observationer', 'table') : ''}
 <div class="astudy"><div><span></span><b>Claude<small>Styrelse</small></b><b>GPT<small>Skuggordförande</small></b></div>
 ${rows.map(([t, f, k]) => `<div><span>${t}</span><b>${cell(exp.manager?.claude, f, k)}</b><b>${cell(exp.manager?.gpt, f, k)}</b></div>`).join('')}</div>
 ${warn(live ? (exp.period ? 'Gemensam period · ' + yr(exp.period.start) + ' – ' + yr(exp.period.end) : 'Period saknas.') : 'Streck betyder att värden saknas.')}
 ${pairs([
   ['Råa prognoser', sample ? fmt(n.n_raw, 0) : '—'],
   ['Effektiva observationer', sample ? fmt(n.n_effective, 0) : '—'],
   ['Underlag för Brier', ok ? 'Tillräckligt enligt exporten' : sample ? 'För lite data' : 'Saknas'],
   ['ACWI i SEK', live ? pct(exp.manager?.acwi_ret) : '—'],
 ])}
 ${button('pilot', 'Definitioner och villkor', 'info')}</section>
 <aside class="asec"><h2>Som granskare</h2><p>GPT:s reservationer utvärderas separat. De kan inte påverka huvudportföljens handel i fas 1.</p>
 ${pairs([
   ['Reservationer med facit', live && valid(r?.n) ? fmt(r.n, 0) : '—'],
   [
     'Träffsäkerhet',
     evidence ? pct(r.hit_rate, 1, false) : live && r?.tillräckligt === false ? 'För lite data' : '—',
   ],
   ['Oenigheter', cell(exp.disagreements, 'n', 'int')],
   [
     'Värde efter API-kostnad',
     live && valid(exp.disagreements?.net_sek) ? money(exp.disagreements.net_sek, 2) : '—',
   ],
 ])}
 ${live && arr(exp.reservations).length ? exp.reservations.map((x, i) => step(i + 1, E(x.ticker) + ' · ' + yr(x.date), para(x.risk) + para(x.outcome || 'Väntar på utfall.'))).join('') : empty('Inga publicerade reservationer.')}
 <h3>Blind jämförelse</h3><div class="ablind"><div>Samma tidsstämplade rådata</div><div><span>Claude</span><span>GPT</span></div><div>Gemensamt facit · 20 börsdagar</div></div>
 </aside></div>`,
      researchTabs(),
      'researchTitle',
    );
    if (hasSeries) drawResearch();
  }
  function pilot() {
    show(
      'Pilotens metod',
      mini('Förslag enligt protokoll 1.1') +
        para(
          'I fas 1 får båda samma tidsstämplade rådata och ser inte varandras svar. Skuggportföljen har samma ramar, avgifter och insättningar. GPT:s svar sparas före styrelsens diskussion. Prognoser har en separat aktiveringsflagga.',
        ) +
        mini('Prognoser och referens') +
        para(
          'Prognosen gäller sannolikheten att slå ACWI i SEK på 20 börsdagar. Första mötet per instrument och vecka ingår i poängen. Referensen sätts vid prognosen och bygger på andelen av alla redan mognade prognoser där instrumentet slog ACWI. Före 30 mognade prognoser används 0,5. Brier Skill Score jämför sannolikhetsprognoserna med referensen. Ett positivt värde anger förbättring mot referensen.',
        ) +
        mini('Hur stort är urvalet?') +
        para(
          'Utöver det råa antalet visas antalet icke överlappande tjugodagarsfönster per instrument, summerat. Det effektiva antalet är en uppskattning. Instrument påverkas fortfarande av samma marknad.',
        ) +
        mini('Avstämningar') +
        para(
          'Efter sex veckor, med minst två veckor med mognade prognoser, granskas stabilitet, budget och datakvalitet. Efter tre månader får nästa fas föreslås bara om GPT:s Brier Skill Score når minst styrelsens, slår referensen och oenigheterna gett positivt värde efter API-kostnad. Beslutet ligger hos ägaren.',
        ),
      true,
    );
  }

  const stages = [
    {
      key: 'in',
      title: 'Källdata',
      caption: 'Marknad',
      icon: 'globe',
      desc: 'Kurser, bolagsdata och nyhetsflöden tidsstämplas inför körningen. Tidigare bokföring stäms av mot portföljen.',
      next: 'Spanaren och urvalskoden använder underlaget.',
      file: 'src/data.py',
      target: [1, 2],
    },
    {
      key: 'scout',
      title: 'Spanaren',
      caption: 'Omvärld',
      icon: 'search',
      desc: 'Läser omvärldsnyheter, uppdaterar teman och föreslår kandidater. Förslagen prövas mot hämtade uppgifter. Spanaren kan begära ett extramöte inom en fast kvot.',
      next: 'Kandidater som håller för granskning tillförs mötesunderlaget.',
      file: 'src/world.py',
      target: [3],
    },
    {
      key: 'screen',
      title: 'Urval',
      caption: 'Kod',
      icon: 'filter',
      desc: 'Koden väljer kandidater ur instrumentuniversumet med flera urvalskriterier. Innehav och bevakningslista följer också med. Vissa dagar kan vakten lämna en rapport utan möte.',
      next: 'Underlag för analysen vid ordinarie eller extra möte.',
      file: 'src/screen.py',
      target: [3],
    },
    {
      key: 'board',
      title: 'Diskussion',
      caption: 'Analys',
      icon: 'council',
      desc: 'Analytikern granskar instrument. Sentiment bedömer marknadsläget. Bull argumenterar för möjligheter och Bear läser och bemöter förslagen. Riskansvarig får båda perspektiven.',
      next: 'Analys, debatt och riskbedömning går till ordföranden.',
      file: 'src/board.py',
      target: [4],
    },
    {
      key: 'chair',
      title: 'Beslut',
      caption: 'Ordförande',
      icon: 'doc',
      desc: 'Ordföranden läser underlag, diskussion och arkiv. Den dokumenterar motiven, ändrar teser och beslutar om order eller att avvakta.',
      next: 'Orderförslag går till oberoende kontroller i kod.',
      file: 'src/board.py',
      target: [5],
    },
    {
      key: 'rules',
      title: 'Regelspärrar',
      caption: 'Kontroll',
      icon: 'shield',
      desc: 'Portföljkoden kontrollerar bland annat antal order, innehav, vikt och tillgänglig kassa. En föreslagen order kan stoppas. Modellerna kan inte upphäva spärrarna.',
      next: 'Godkända order väntar på bokföring. Avvisade förslag redovisas i underlaget.',
      file: 'src/portfolio.py',
      target: [6],
    },
    {
      key: 'fill',
      title: 'Bokföring',
      caption: 'Simulering',
      icon: 'trade',
      desc: 'En simulerad affär behöver en tillgänglig kurs. Kod hämtar kurser, tar hänsyn till valuta och avgifter och sparar resultatet. Det kan ske vid en senare körning.',
      next: 'Portföljens senast bokförda tillstånd används vid publicering och uppföljning.',
      file: 'src/fill.py',
      target: [7, 8],
    },
    {
      key: 'revision',
      title: 'Revision',
      caption: 'Söndagar',
      icon: 'history',
      desc: 'Revisorn läser beslut, utfall och arkiv. Lärdomsboken kan ändras och strukna regler sparas. Erfarenheterna följer med i framtida underlag utan att modellernas vikter ändras.',
      next: 'Återkoppling till kommande möten.',
      file: 'src/revisor.py',
      target: [3],
    },
    {
      key: 'site',
      title: 'Webbplats',
      caption: 'Publicering',
      icon: 'grid',
      desc: 'Python exporterar beräknade värden, datum och versioner till JSON. Klienten hämtar de delar som behövs. Ett möte och en senare bokföring kan ge olika utgåvor av samma kursdag.',
      next: 'Presentationen kan inte starta ett möte eller lägga en order.',
      file: 'src/webdata.py',
      target: [],
    },
  ];
  function circuit() {
    const pos = [
      [50, 8],
      [21, 23],
      [79, 23],
      [50, 37],
      [50, 50],
      [50, 63],
      [50, 76],
      [21, 91],
      [79, 91],
    ];
    const edge = (i, k) => {
      const [x, y] = pos[i],
        [tx, ty] = pos[k],
        mid = (y + ty) * 5;
      let d =
        i === 7
          ? 'M210 910H66Q36 910 36 880V400Q36 370 66 370H500'
          : `M${x * 10} ${y * 10} V${mid} H${tx * 10} V${ty * 10}`;
      return `<path d="${d}" class="${i === flowIndex || k === flowIndex ? 'alit ' : ''}${i === 7 ? 'loop' : ''}"/>`;
    };
    return `<div class="acircuit"><svg aria-hidden="true" viewBox="0 0 1000 1000" preserveAspectRatio="none">${stages.map((s, i) => s.target.map((k) => edge(i, k)).join('')).join('')}</svg>
 ${stages.map((s, i) => `<button data-a="stage" data-value="${i}" style="--rx:${pos[i][0]}%;--ry:${pos[i][1]}%" aria-pressed="${i === flowIndex}">${I(s.icon, 17)}<b>${s.title}</b></button>`).join('')}</div>`;
  }
  function stageDetail() {
    const f = stages[flowIndex],
      k = f.key,
      r = sys.rules,
      m = latest();
    const more = {
      in: pairs([
        ['Kursdag', yr(ctx.D.meta.data_date)],
        ['Senast bokfört', E(ctx.D.status?.run_status)],
      ]),
      scout: link('minne/teman', 'Öppna temaboken'),
      screen: pairs([
        ['Instrument i urvalet', valid(sys.universe) ? fmt(sys.universe, 0) : '—'],
        ['Kandidater', valid(sys.candidates) ? fmt(sys.candidates, 0) : '—'],
      ]),
      board: link('styrelsen', 'Besök styrelserummet'),
      chair: link('beslut', 'Öppna beslutsarkivet'),
      rules: pairs([
        ['Vikt per innehav', pct(r.max_position_weight, 0, false)],
        ['Order per möte', E(r.max_orders_per_day)],
        ['Innehav', E(r.max_positions)],
      ]),
      fill: link('affarer', 'Öppna affärerna'),
      revision: link('minne/revision', 'Läs granskningen'),
      site: button('source', 'Datakällor', 'info'),
    }[k];
    return `<div class="arow">${mini('Steg ' + num(flowIndex + 1) + ' / 09 · ' + f.caption)}<div class="aprev">${ico('stagePrev', 'left', 'Föregående steg', flowIndex ? '' : 'disabled')}${ico('stageNext', 'right', 'Nästa steg', flowIndex === 8 ? 'disabled' : '')}</div></div>
 <div class="astageicon">${I(f.icon, 30)}</div><h2>${f.title}</h2><p>${f.desc}</p>${more}
 <div class="aexcerpt">${mini('Vidare i systemet')}<p>${f.next}</p></div>${go(f.file, 'Läs ' + f.file)}`;
  }
  function architecture() {
    const tier = sys.tier;
    page(
      titles.system,
      `<div class="aroom flowroom"><div class="ascene" id="circuit">${circuit()}</div><section id="stagepane" aria-live="polite">${stageDetail()}</section></div>
 <div class="ameta"><div>${I('pulse', 15)} Förenklat informationsflöde</div><div><i class="adash"></i> Återkoppling</div><span class="agrow"></span>${link('metod', 'Metod och källor')}</div>
 <div class="atwin"><div class="asec"><h2>Drift och kostnadssteg</h2>${pairs([
   ['Aktivt i underlaget', E(tier.name)],
   ['Mötesform', E(sys.vakt?.typ)],
   ['Planerat vid export', E(ctx.D.status?.next_meeting)],
   ['API-kostnad totalt', usd(ctx.D.kpi?.ai_cost)],
 ])}${button('tiers', 'Visa kostnadsstegen')}</div>
 <div class="asec"><h2>Senaste kostnader</h2>${costs()}${button('costs', 'Alla körningar')}</div></div>`,
      button('source', 'Om datan', 'info', 'aoutline'),
    );
  }
  function costs() {
    const a = sys.costs.slice(-18),
      max = Math.max(0.001, ...a.map((x) => (valid(x.usd) ? x.usd : 0)));
    if (!a.length) return empty('Kostnadslogg saknas.');
    return `<div class="acost">
 ${a.map((x, i) => `<span aria-hidden="true" class="${i === a.length - 1 ? 'achosen' : ''}"><i style="height:${valid(x.usd) ? (x.usd * 96) / max : 0}%"></i></span>`).join('')}
 <input id="aCostSlider" type="range" min="0" max="${a.length - 1}" value="${a.length - 1}" aria-label="Kostnad per körning i USD" aria-valuetext="${yr(a.at(-1).date)} · ${usd(a.at(-1).usd)}"></div>
 <div class="arow"><small>${date(a[0].date)}</small><small>Dra för att läsa av</small><small>${date(a.at(-1).date)}</small></div>
 <div id="aCostDetail">${costReading(a.length - 1)}</div>`;
  }
  function costReading(i) {
    const item = sys.costs.slice(-18)[i];
    return button('cost', yr(item.date) + ' · ' + usd(item.usd), 'right', 'arowlink', `data-value="${i}"`);
  }

  function reveal(sel, amount) {
    const pane = Q(sel);
    if (!pane || matchMedia('(min-width:851px)').matches) return;
    const room = innerHeight - 80 - pane.getBoundingClientRect().top;
    if (room < amount)
      window.scrollBy({
        top: amount - room,
        behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
      });
  }
  function stageMove(k, fromMap = false) {
    if (!stages[k]) return;
    flowIndex = k;
    place('#circuit', circuit());
    place('#stagepane', stageDetail());
    changeURL('system/' + stages[k].key);
    Q(
      fromMap
        ? '[data-a=stage][aria-pressed=true]'
        : flowIndex === 8
          ? '[data-a=stagePrev]'
          : '[data-a=stageNext]',
    ).focus({ preventScroll: true });
    if (fromMap) reveal('#stagepane', 190);
    Q('#message').textContent = stages[k].title;
  }
  function roleClick(v) {
    const r = byKey(v);
    if (r === role) read();
    else {
      rolePanelUpdate(r);
      reveal('#rolepane', 160);
    }
  }
  const operations = {
    source: () => Q('#foot button[data-act=source]')?.click(),
    picker: meetingsDialog,
    jump: (b) => jump(b.dataset.day),
    role: (b) => roleClick(b.dataset.r),
    nextRole: () => roleBy(1),
    prevRole: () => roleBy(-1),
    read: () => read(),
    mandate,
    debate,
    readRisk: () => read(byKey('risk'), debate),
    voice: (b) => read(byKey(b.dataset.r)),
    vis: (b) => {
      view = b.dataset.value;
      place('#scene', roomArt());
      Portraits.paint(Q('#scene'));
      rolePanelUpdate(role);
      Q('[data-a=vis][aria-pressed=true]').focus({ preventScroll: true });
    },
    how: () =>
      show(
        'Så läser du mötet',
        para(
          'Välj en roll för att se uppdraget och läsa inlägget. Tryck igen för hela texten. Mittknappen öppnar arkivet. Arbetsgång visar ordningen på inläggen. En linje till bordet markerar deltagande, inte en röst eller ett godkännande.',
        ) +
          para(
            'Färger och former identifierar rollerna. Modellnamnet hämtas från mötets anropslogg. Äldre möten kan sakna uppgifter. Revisorn arbetar utanför mötet.',
          ) +
          link('minne/revision', 'Till revisorn'),
      ),
    follow: () =>
      show(
        'Mötets lärdom',
        para(mt.chair.lesson) +
          mini('Till nästa möte') +
          para(mt.chair.next) +
          link('minne/dagbok/' + mt.meeting.date, 'Öppna dagboken'),
      ),
    rejections: () =>
      show('Avvisade förslag', mt.rejected.map((x) => para(x.reason || x.skäl || missing)).join('')),
    pp: explainOutcome,
    df: (b) => {
      fil = b.dataset.value;
      place('#afilter', filterChoices());
      place('#aledger', ledger());
      Q('[data-a=df][aria-pressed=true]').focus({ preventScroll: true });
    },
    clear: () => {
      query = '';
      fil = 'all';
      archive();
      Q('[data-find=archive]').focus();
    },
    memoryHelp: () =>
      show(
        'Så fungerar minnet',
        para(
          'Dagboken återger ordförandens lärdom efter varje möte. Utvalda regler går vidare till lärdomsboken och följer med som text till nya möten. Revisorn kan slå ihop eller stryka regler. Ändringar loggas i sammanfattning. En fullständig historik per regel saknas.',
        ) +
          para(
            'Spanarens teman är idéer som kan undersökas. De är inga köpbeslut. Styrelsens formuleringar återges ur den sparade utgåvan.',
          ) +
          link('system/revision', 'Öppna systemkartan'),
      ),
    mapHelp: () =>
      show(
        'Datum i beläggen',
        para(
          'Överst finns mötesdatum i tidsordning, nederst aktiva regler i bokens ordning. Varje linje visar att ett fullständigt mötesdatum förekommer i regelns belägg. Förkortade datum, datum utan möten och mellanliggande dagar i intervall får ingen egen linje. En datumträff bevisar inget orsakssamband.',
        ) +
          para(
            'Tryck i höjd med en mötespunkt eller välj datum under diagrammet för att filtrera reglerna. Vid fler än 20 möten visas de 20 senaste i bilden.',
          ),
      ),
    mclear: () => {
      mq = '';
      mdSel = '';
      memory();
    },
    audit: () => {
      const a = mem.audits.at(-1);
      show(
        'Revision · ' + yr(a.date),
        para(a.rapport) +
          mini('Mönster') +
          arr(a.mönster).map(para).join('') +
          mini('Ändringar') +
          para(a.ändring) +
          link('minne/arkiv', 'Se strukna regler'),
        true,
      );
    },
    fee: (b) => {
      fees = b.dataset.value === 'on';
      all('[data-a=fee]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      drawResearch();
    },
    zoomResearch: researchZoom,
    obs: observations,
    riskMath: () =>
      show(
        'Definitioner',
        Object.entries({ volatility: 'Volatilitet', sharpe: 'Sharpekvot', drawdown: 'Största nedgång' })
          .map(([k, t]) => mini(t) + para(ctx.D.metrics?.[k]?.method))
          .join('') + link('metod', 'Hela metoden'),
      ),
    pilot,
    stage: (b) => stageMove(+b.dataset.value, true),
    stageNext: () => stageMove(flowIndex + 1),
    stagePrev: () => stageMove(flowIndex - 1),
    tiers: () =>
      show(
        'Kostnadssteg',
        para(
          'Konfigurerade nivåer ur det senaste underlaget. De beskriver möjliga lägen. Anropsloggen i varje möte visar vilka modeller som användes.',
        ) +
          arr(sys.tier.steps)
            .map((s, i) =>
              step(
                i + 1,
                E(s.name),
                pairs([
                  ['Från', money(s.from_sek, 0)],
                  [
                    'Mötestakt',
                    E(
                      s.meetings === 'tis_fre'
                        ? 'Tisdag och fredag'
                        : ['daglig','daily'].includes(s.meetings)
                          ? 'Varje börsdag'
                          : s.meetings,
                    ),
                  ],
                  ...roles.map((r) => [r.name, E(s.models?.[r.key === 'spanare' ? 'scout' : r.key])]),
                ]),
                s.name === sys.tier.name,
              ),
            )
            .join(''),
      ),
    cost: (b) => {
      const x = sys.costs.slice(-18)[Number(b.dataset.value)];
      show(
        'Körning · ' + yr(x.date),
        pairs([
          ['Kostnad', usd(x.usd)],
          ['Loggtyp', E(x.typ)],
        ]) +
          (meetAt(x.date)
            ? link('styrelsen/' + x.date, 'Till mötet')
            : x.typ === 'revisor'
              ? link('minne/revision', 'Till revisorn')
              : ''),
      );
    },
    costs: () =>
      show(
        'Kostnad per körning',
        pairs([...sys.costs].reverse().map((x) => [yr(x.date) + ' · ' + E(x.typ), usd(x.usd)])),
      ),
  };
  document.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-a]');
    if (!ctx || !b || !Object.hasOwn(operations, b.dataset.a)) return;
    operations[b.dataset.a](b);
  });
  document.addEventListener('input', (e) => {
    if (!ctx) return;
    if (e.target.id === 'aCostSlider') {
      const i = e.target.valueAsNumber,
        item = sys.costs.slice(-18)[i];
      all('.acost span').forEach((el, k) => el.classList.toggle('achosen', i === k));
      e.target.setAttribute('aria-valuetext', yr(item.date) + ' · ' + usd(item.usd));
      place('#aCostDetail', costReading(i));
      return;
    }
    if (!e.target.dataset.find) return;
    const key = e.target.dataset.find;
    if (key === 'archive') {
      query = e.target.value;
      place('#aledger', ledger());
    }
    if (key === 'memory') {
      mq = e.target.value;
      memRows();
    }
    if (key === 'notes') {
      const q = nsearch(e.target.value);
      let count = 0;
      all('.anote').forEach((el) => {
        el.hidden = !nsearch(el.textContent).includes(q);
        if (!el.hidden) count++;
      });
      Q('#noNote').hidden = count > 0;
    }
  });
  document.addEventListener('change', (e) => {
    if (ctx && e.target.id === 'dateFilter') {
      mdSel = e.target.value;
      place('#evidence', threads());
      memRows();
      Q('#dateFilter').focus({ preventScroll: true });
    }
  });
  Q('#sheet').addEventListener('close', () => {
    if (!Q('#sheet').open) {
      zoomed?.destroy();
      zoomed = null;
    }
  });
  return { open, leave, pages, titles, supports };
})();
