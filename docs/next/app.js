(() => {
  'use strict';
  const {
    icon,
    logo,
    esc,
    valid,
    fmt,
    missing,
    date,
    cls,
    sign,
    pct,
    chip,
    money,
    tag,
    badge,
    namecell,
    short,
    spark,
    link,
    label,
    btn,
    dl,
  } = UI;
  const $ = (q, el = document) => el.querySelector(q);
  const $$ = (q, el = document) => Array.from(el.querySelectorAll(q));
  const main = $('#content'),
    sheet = $('#sheet'),
    embedded = window.PREVIEW;
  const legal = 'Pappersportfölj – inga riktiga pengar – inte investeringsråd';
  const disclaimer = '<div class="disclaimer">' + icon('shield', 15) + '<span>' + legal + '</span></div>';
  const pages = [
    ['', 'Översikt', 'grid'],
    ['portfolj', 'Portfölj', 'pie'],
    ['styrelsen', 'Styrelsen', 'council'],
    ['affarer', 'Affärer', 'trade'],
    ['marknad', 'Marknad', 'market'],
  ];
  const repo = 'https://github.com/theoulin-ai/ai-styrelsen';
  const cache = new Map();
  let manifest,
    D,
    K,
    H,
    N,
    series,
    chart,
    zoom,
    seq = 0,
    current = '',
    compare = 'ACWI',
    period = 'start',
    mask = false;
  let sort = 'v',
    direction = -1,
    filter = '',
    query = '',
    tradeFilter = '',
    tradeText = '',
    activeInstrument = '',
    pane = 'tes';
  let modalBack = null,
    results = [],
    expandedTrades = [],
    recentPriceRange = '1m',
    historic = null;
  const quote = (v, c, dp = 2) => (valid(v) ? fmt(v, dp) + ' ' + esc(c) : missing);
  const tick = (t) => Object.prototype.hasOwnProperty.call(N, t);
  const byT = (t) => H.find((x) => x.t === t);
  const place = (id, html) => {
    const el = $(id);
    if (el) el.innerHTML = html;
  };
  const empty = (s) => '<div class="empty">' + esc(s) + '</div>';
  const state = (s) => '<div role="status" class="state"><span class="loader"></span>' + esc(s) + '</div>';
  const msg = (s) => {
    $('#message').textContent = s;
  };
  const more = (text, url) => '<a class="more" href="' + url + '">' + esc(text) + icon('arrow', 16) + '</a>';
  const panel = (title, body, act = '', klass = '') =>
    '<section class="panel ' +
    klass +
    '"><div class="ph"><h2>' +
    esc(title) +
    '</h2>' +
    act +
    '</div>' +
    body +
    '</section>';
  const explain = (heading, body) =>
    '<div class="copy"><h3>' + esc(heading) + '</h3><p>' + esc(body) + '</p></div>';
  const failure = (error, act = 'refresh') =>
    '<div class="state bad" role="alert">' +
    icon('alert', 25) +
    '<b>Det gick inte att läsa datan</b><span>' +
    esc(error.message || error) +
    '</span><button class="primary" data-act="' +
    act +
    '">Försök igen</button></div>';
  function check(ok, text) {
    if (!ok) throw new Error(text);
  }
  async function file(path, m = null) {
    const hash = m?.files?.[path];
    if (m)
      check(
        typeof hash === 'string' && /^[a-f0-9]{64}$/.test(hash),
        'Filen saknas i manifestet eller har fel format.',
      );
    let obj;
    if (embedded) {
      obj = embedded[path];
      check(obj, 'Filen ingår inte i förhandsvisningen.');
    } else {
      const controller = new AbortController(),
        timeout = setTimeout(() => controller.abort(), 12000);
      try {
        const root = document.querySelector('meta[name=preview-data]')?.content === './data/' ? './data/' : '../data/';
        const response = await fetch(root + path + (hash ? '?v=' + hash : ''), {
          signal: controller.signal,
          cache: hash ? 'default' : 'no-cache',
          credentials: 'omit',
        });
        check(response.ok, 'Datakällan svarade med HTTP ' + response.status + '.');
        const buf = await response.arrayBuffer();
        if (hash) {
          check(
            globalThis.crypto?.subtle,
            'Öppna webbappen via HTTPS eller localhost för att kontrollera datafilerna.',
          );
          const actual = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', buf)), (v) =>
            v.toString(16).padStart(2, '0'),
          ).join('');
          check(hash === actual, 'Filversionen stämmer inte med manifestet. Läs in hela sidan igen.');
        }
        obj = JSON.parse(new TextDecoder().decode(buf));
      } catch (e) {
        if (e.name === 'AbortError') throw new Error('Datan tog för lång tid att hämta.');
        if (e instanceof SyntaxError) throw new Error('Filen innehåller ogiltig JSON.');
        if (e instanceof TypeError)
          throw new Error(
            'Kontrollera anslutningen. Använd den fristående förhandsvisningen för lokal visning.',
          );
        throw e;
      } finally {
        clearTimeout(timeout);
      }
    }
    check(
      obj && typeof obj === 'object' && /^1\.\d+\.\d+$/.test(obj.schema_version),
      'Den här versionen av datakontraktet stöds inte.',
    );
    if (m)
      check(
        obj.snapshot_id === m.snapshot_id &&
          obj.data_date === m.data_date &&
          obj.schema_version === m.schema_version,
        'Filerna tillhör olika rapporter. Läs in sidan igen.',
      );
    return obj;
  }
  function lazy(path) {
    if (!cache.has(path)) {
      const loading = file(path, manifest)
        .then((o) => {
          if (path === 'trades.json')
            check(
              Array.isArray(o.trades) && o.trades.every((t) => typeof t?.ticker === 'string'),
              'Affärslistan är ogiltig.',
            );
          else if(!Atlas.supports(path)) check('instruments/' + o.ticker + '.json' === path, 'Fel instrument i datafilen.');
          return o;
        })
        .catch((e) => {
          if (cache.get(path) === loading) cache.delete(path);
          throw e;
        });
      cache.set(path, loading);
    }
    return cache.get(path);
  }
  // Shared shell, including on deep links.
  function top(page) {
    const nav = pages
      .map(
        ([id, n, ic]) =>
          '<a href="#/' +
          id +
          '" ' +
          (id === page ? 'aria-current="page"' : '') +
          '>' +
          icon(ic, 19) +
          '<span>' +
          n +
          '</span></a>',
      )
      .join('');
    $('#head').innerHTML =
      '<div class="top wrap"><a class="brand" href="#/">' +
      logo +
      'AI-styrelsen</a><nav aria-label="Huvudmeny">' +
      nav +
      '</nav>' +
      (D
        ? '<div class="actions"><button data-act="search" class="quick" aria-label="Sök instrument">' +
          icon('search', 19) +
          '<span>Sök instrument</span><kbd>⌘ K</kbd></button><button data-act="notices" class="icon bell" aria-label="Meddelanden">' +
          icon('bell', 21) +
          (K.credit?.varna || D.pending?.length ? '<i></i>' : '') +
          '</button></div>'
        : '') +
      '</div>';
    $('#tabs').innerHTML = D ? nav : '';
    $('#foot').innerHTML = D
      ? '<button data-act="source">' +
        icon('info', 15) +
        (manifest.fixture ? 'Fryst exempel' : 'Datakälla') +
        ' · ' +
        date(D.meta.data_date, true) +
        '</button><a href="' +
        repo +
        '" target="_blank" rel="noopener noreferrer">Källkod ' +
        icon('up', 14) +
        '</a><a href="https://theoulin-ai.github.io/ai-styrelsen/gammal/">Gamla sidan</a>'
      : legal;
  }
  function closeDialog() {
    zoom?.destroy();
    zoom = null;
    historic?.destroy();
    historic = null;
    if (sheet.open) sheet.close();
    document.body.classList.remove('locked');
    sheet.innerHTML = '';
    modalBack = null;
  }
  function dialog(title, content, options = {}) {
    zoom?.destroy();
    zoom = null;
    historic?.destroy();
    historic = null;
    modalBack = options.back || null;
    sheet.className = options.type || '';
    sheet.innerHTML =
      '<header>' +
      (modalBack ? btn('return', 'back', 'Tillbaka') : '') +
      '<h2 id="dialog-title">' +
      esc(title) +
      '</h2>' +
      btn('close', 'close', 'Stäng') +
      '</header><div class="dialog-body">' +
      content +
      '</div>';
    if (!sheet.open) {
      sheet.showModal();
      document.body.classList.add('locked');
    }
    sheet.scrollTop = 0;
    $('.dialog-body', sheet).scrollTop = 0;
    ((!$('.adoc', sheet) && $('input[type=search]', sheet)) || $('[data-act=close]', sheet)).focus({ preventScroll: true });
  }
  sheet.addEventListener('cancel', (e) => {
    e.preventDefault();
    closeDialog();
  });
  sheet.addEventListener('click', (e) => {
    if (e.target === sheet) {
      const b = sheet.getBoundingClientRect();
      if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) closeDialog();
    }
  });
  function pageTitle(name, other = '') {
    return (
      '<div class="heading"><div><h1>' +
      esc(name) +
      '</h1>' +
      disclaimer +
      '</div>' +
      (other || stamp()) +
      '</div>'
    );
  }
  const stamp = () =>
    '<button class="stamp" data-act="source">' +
    icon('calendar', 16) +
    'Börsdata ' +
    date(D.meta.data_date, true) +
    icon('down', 14) +
    '</button>';
  const earth = () =>
    '<div class="planet"><canvas aria-hidden="true"></canvas><button data-market="US">New York</button><button data-market="SE">Stockholm</button></div>';
  // Some snapshots include a later booking but keep the earlier research series.
  function bookingDay() {
    const d = /^(\d{4}-\d\d-\d\d) – affärer bokförda/.exec(D.meta.updated || '')?.[1];
    return d && Number.isFinite(Date.parse(d)) ? d : null;
  }
  function reportEnd() {
    return D.performance?.unit === 'fraction_since_start' ? D.performance.points?.at(-1) : null;
  }
  function hero() {
    const ret = K.ret, booked = bookingDay(), last = reportEnd()?.d;
    const separate = booked && last && booked > last;
    return (
      '<section class="hero' + (separate ? ' two-dates' : '') + '">' +
      earth() +
      '<div class="headline"><div class="capline"><h1>Portföljvärde</h1>' +
      btn('privacy', mask ? 'blind' : 'eye', mask ? 'Visa belopp' : 'Dölj belopp') +
      '</div>' +
      '<div class="value"><span class="secret">' +
      fmt(K.nav) +
      '</span> <small>kr</small></div>' +
      '<div class="changes"><span class="ret ' +
      cls(ret) +
      '">' +
      (valid(ret) && ret !== 0 ? icon(ret > 0 ? 'up' : 'fall', 16) : '') +
      pct(ret) +
      '</span><span>sedan start</span><i></i><button data-act="method">MSCI ACWI ' +
      chip(D.bench_since?.[D.bench.findIndex((x) => x.t === 'ACWI')]) +
      '</button></div>' +
      (separate
        ? '<div class="booking-note">Bokfört ' + date(booked) + ' · Graf till ' + date(last) + '</div>'
        : '') +
      disclaimer +
      '</div>' +
      stamp() +
      '</section>'
    );
  }
  // Series are precomputed in the report. A range only clips observations.
  function plotConfig() {
    const perf = D.performance,
      points = perf?.unit === 'fraction_since_start' ? perf.points || [] : [];
    const b = D.bench.find((s) => s.t === compare);
    const a = points.map((p, i) => ({
      d: p.d,
      start: i === 0,
      run: p.run,
      values: b ? [p.v?.nav, p.v?.[b.t]] : [p.v?.nav],
    }));
    const span = a.length ? (Date.parse(a.at(-1).d) - Date.parse(a[0].d)) / 86400000 : 0;
    const ranges = [
      { key: '1w', name: '1 v', days: 7 },
      { key: '2w', name: '2 v', days: 14 },
      { key: '1m', name: '1 mån', days: 30 },
      { key: '3m', name: '3 mån', days: 91 },
      { key: '1y', name: '1 år', days: 365 },
    ].filter((r) => r.days < span && !(r.key === '2w' && span > 30));
    ranges.push({ key: 'start', name: 'Sedan start' });
    return {
      title: 'Avkastning',
      range: ranges.some((r) => r.key === period) ? period : 'start',
      ranges,
      points: a,
      compare: true,
      series: [{ name: 'Portfölj' }, ...(b ? [{ name: label(b) }] : [])],
      onRange: (key) => {
        period = key;
      },
    };
  }
  function mount(cfg) {
    chart?.destroy();
    series = cfg;
    chart = mountPlot($('#mainchart'), series);
  }
  // Link by actual trading day, never by the wording of a model's argument.
  async function historyDialog(initial) {
    const cfg = plotConfig(),
      pts = cfg.points;
    if (!pts.length) return;
    let index = initial ?? pts.length - 1;
    dialog(
      'Dag för dag',
      '<div id="rec" class="chart"></div><div class="stepper">' +
        btn('earlier', 'left', 'Föregående observation') +
        '<strong></strong>' +
        btn('later', 'right', 'Nästa observation') +
        '</div><div class="returns"></div><div id="booked">' +
        state('Hämtar affärer…') +
        '</div>',
      { type: 'timeline' },
    );
    const root = $('#rec'),
      earlier = $('[data-act=earlier]'),
      later = $('[data-act=later]');
    let tx = null;
    function show(indexNow) {
      index = indexNow;
      const p = pts[index];
      earlier.disabled = index === 0;
      later.disabled = index === pts.length - 1;
      $('.stepper strong').textContent = date(p.d, true) + (p.start ? ' · start' : '');
      $('.returns').innerHTML = cfg.series
        .map((s, k) => '<span>' + esc(s.name) + ' <b>' + pct(p.values[k]) + '</b></span>')
        .join('');
      if (!tx) return;
      const list = tx.trades.filter((t) => t.date === p.d);
      $('#booked').innerHTML =
        '<h3>Bokfört på börsdagen</h3>' +
        (list.length
          ? tradingItems(list)
          : empty(tx.partial ? 'Ingen affär i utdraget.' : 'Inga bokförda affärer den här dagen.')) +
        '<p class="note">Avkastningen gäller sedan start. Kurspunkten kommer från körningen ' +
        date(p.run, true) +
        '. Affärer visas på sitt handelsdatum och kan ha bokförts vid en senare körning.</p>';
      $$('#booked [data-trade]').forEach(
        (b, k) =>
          (b.onclick = (e) => {
            e.stopPropagation();
            tradeDetails(list[k], () => historyDialog(index));
          }),
      );
    }
    historic = mountPlot(root, {
      ...cfg,
      compare: false,
      ranges: [{ key: 'start', name: 'Sedan start' }],
      range: 'start',
      record: show,
      onRange: null,
    });
    const instance = historic;
    earlier.onclick = () => instance.inspect(index - 1);
    later.onclick = () => instance.inspect(index + 1);
    instance.inspect(index);
    try {
      tx = await lazy('trades.json');
      if (instance === historic) show(index);
    } catch (e) {
      if (instance === historic) place('#booked', failure(e, 'history'));
    }
  }
  function expandPlot() {
    dialog(
      series.title + ' · ' + (series.instrument ? activeInstrument : 'sedan start'),
      '<div id="wideplot" class="chart"></div>',
      { type: 'wide' },
    );
    zoom = mountPlot($('#wideplot'), {
      ...series,
      expanded: true,
      range: chart.state?.range || series.range,
      onRange: null,
    });
  }
  function valuesTable() {
    const rows = zoom?.rows() || [];
    const cells = rows
      .map(
        (p) =>
          '<tr><td>' +
          date(p.d, true) +
          (p.time ? ' ' + p.time : p.start ? ' · start' : '') +
          '</td>' +
          p.values.map((v) => '<td>' + (series.instrument ? fmt(v) : pct(v)) + '</td>').join('') +
          '</tr>',
      )
      .join('');
    dialog(
      'Observationer',
      '<table><thead><tr><th>Datum</th>' +
        series.series.map((s) => '<th>' + esc(s.name) + '</th>').join('') +
        '</tr></thead><tbody>' +
        cells +
        '</tbody></table>',
      { back: expandPlot },
    );
  }
  function compareDialog() {
    const enlarged = !!zoom;
    dialog(
      'Jämförelseindex',
      '<p>Avkastning sedan start i SEK till grafens sista kursdag. Välj en serie att visa tillsammans med portföljen.</p>' +
        D.bench
          .map(
            (b, i) =>
              '<button class="choice" data-bench="' +
              esc(b.t) +
              '">' +
              (compare === b.t ? icon('check') : '<span></span>') +
              '<b>' +
              esc(label(b)) +
              '</b>' +
              chip(reportEnd()?.v?.[b.t]) +
              '</button>',
          )
          .join('') +
        '<button class="choice" data-bench="">' +
        (!compare ? icon('check') : '<span></span>') +
        '<b>Endast portfölj</b></button>',
      { back: enlarged ? expandPlot : null },
    );
  }
  const hues = ['#559fff', '#44d8bf', '#a890fb', '#f5bd70', '#85caff'];
  // Arc lengths use exported weights. The browser does not group or value assets.
  function allocation() {
    const list = D.allocation || [];
    if (!list.length || list.some((a) => !valid(a.w) || a.w < 0 || a.w > 1))
      return empty('Fördelning saknas för den här rapporten.');
    let at = 0;
    const ring = list
      .map((a, i) => {
        const start = at;
        at += a.w * 100;
        const c = hues[i % hues.length],
          gap = Math.min(0.55, a.w * 24);
        return (
          '<circle data-arc="' +
          i +
          '" style="--ring:' +
          c +
          '" cx="120" cy="120" r="87" pathLength="100" stroke-dasharray="' +
          (a.w * 100 - gap) +
          ' 100" stroke-dashoffset="' +
          (-start - gap / 2) +
          '" transform="rotate(-90 120 120)"/>'
        );
      })
      .join('');
    const marks = Array.from(
      { length: 120 },
      (_, i) => '<path d="M120 10v' + (i % 10 === 0 ? 7 : 4) + '" transform="rotate(' + i * 3 + ' 120 120)"/>',
    ).join('');
    return (
      '<div class="alloc"><div class="dial"><svg viewBox="0 0 240 240" aria-hidden="true"><g class="marks">' +
      marks +
      '</g><circle cx="120" cy="120" r="65" fill="none" stroke="#29384e"/><g class="segments">' +
      ring +
      '</g></svg><button data-act="allocation" class="hub" aria-label="Visa kapitalfördelning"><b>' +
      fmt(K.positions, 0) +
      '</b><span>innehav</span></button></div>' +
      '<div class="alloc-list">' +
      list
        .map(
          (a, i) =>
            '<button data-group="' +
            i +
            '"><i style="background:' +
            hues[i % hues.length] +
            '"></i><span>' +
            esc(a.label) +
            '</span>' +
            money(a.v) +
            '<strong>' +
            pct(a.w, 1, false) +
            '</strong></button>',
        )
        .join('') +
      '</div></div>'
    );
  }
  function focusGroup(n = -1) {
    $$('.dial [data-arc]').forEach((p) => (p.style.opacity = n < 0 || +p.dataset.arc === n ? 1 : 0.27));
    const a = D.allocation?.[n];
    $$('.hub').forEach((el) => {
      el.innerHTML =
        '<b class="' +
        (a ? 'smallval' : '') +
        '">' +
        (a ? pct(a.w, 1, false) : fmt(K.positions, 0)) +
        '</b><span>' +
        esc(a ? a.label : 'innehav') +
        '</span>';
    });
  }
  function groupDialog(n) {
    const a = D.allocation?.[n];
    if (!a) {
      dialog(
        'Kapitalfördelning',
        allocation() +
          '<p>Fonderna redovisas som egna innehav. Underliggande bolag, länder och valutor framgår inte. Beloppen är avrundade.</p>',
      );
      return;
    }
    const lines = H.filter((h) => a.tickers?.includes(h.t));
    dialog(
      a.label,
      dl([
        ['Andel av portföljen', pct(a.w, 2, false)],
        ['Värde', money(a.v)],
      ]) +
        lines
          .map(
            (h) =>
              '<a class="choice" href="' +
              link(h.t) +
              '">' +
              namecell(h.t, h.name) +
              '<b>' +
              pct(h.w, 2, false) +
              '</b>' +
              icon('right') +
              '</a>',
          )
          .join('') +
        (a.id === 'cash'
          ? '<p>Kassan är den del av portföljen som inte ligger i värdepapper.</p>'
          : '<p>Andelar avser hela portföljen. För fonder saknas genomlysning av de underliggande innehaven.</p>'),
      { back: () => groupDialog() },
    );
  }
  function orderItem(o, i) {
    return (
      '<button class="order" data-order="' +
      i +
      '"><span class="ordericon ' +
      (o.action === 'sell' ? 'sell' : 'buy') +
      '">' +
      icon(o.action === 'sell' ? 'up' : 'fall', 19) +
      '</span><span><b>' +
      esc({ sell: 'Sälj', buy: 'Köp', hold: 'Behåll' }[o.action] || o.action) +
      ' ' +
      esc(o.ticker) +
      '</b><small>' +
      esc(short(o.ticker, N[o.ticker])) +
      '</small></span>' +
      tag('Väntar', 'warn') +
      icon('right', 16) +
      '</button>'
    );
  }
  const pending = () =>
    Array.isArray(D.pending)
      ? D.pending.length
        ? D.pending.map(orderItem).join('')
        : empty('Inga väntande ordrar.')
      : empty('Orderuppgifter saknas.');
  function activity() {
    const l = D.latest;
    return panel(
      'Senaste beslut',
      pending() +
        (l
          ? '<button class="summary" data-act="meeting"><span>' +
            icon('doc', 16) +
            ' Möte ' +
            fmt(l.number, 0) +
            ' · ' +
            date(l.date, true) +
            '</span><span class="snippet">' +
            esc(l.summary) +
            '</span><span class="more">Läs sammanfattningen ' +
            icon('arrow', 15) +
            '</span></button>'
          : ''),
      more('Affärer', '#/affarer'),
      'decisions',
    );
  }
  function ops() {
    const cr = K.credit;
    return panel(
      'Drift och kostnader',
      dl([
        ['Senaste möte', date(D.status?.last_meeting, true)],
        ['Nästa möte', esc(D.status?.next_meeting) || 'Ej angivet'],
        ['Driftstatus', esc(D.status?.run_status) || 'Uppgift saknas'],
        ['AI-kostnad totalt', money(K.ai_cost, 2, 'USD')],
        [
          'API-saldo i rapporten',
          '<span class="' + (cr?.varna ? 'warn' : '') + '">' + money(cr?.usd, 2, 'USD') + '</span>',
        ],
      ]) +
        (cr?.varna
          ? '<button class="alert" data-act="notices">' +
            icon('alert', 18) +
            'Lågt API-saldo' +
            icon('right') +
            '</button>'
          : ''),
      btn('source', 'info', 'Visa datakällor', 'quiet'),
    );
  }
  function tableHeader(brief) {
    const cols = [
      ['t', 'Instrument', 'id'],
      ['w', 'Vikt', 'weight'],
      ['trend', '90 kurser', 'curve'],
      ['d1', '1 dag', 'day'],
      ['v', 'Värde', 'amount'],
      ['pnl', 'Avkastning', 'pnl'],
    ];
    return (
      '<div class="line heads">' +
      cols
        .map(
          ([key, title, css]) =>
            '<span class="' +
            css +
            '">' +
            (brief || key === 'trend'
              ? title + (key === 'v' ? '<span class="small-head"> / avk.</span>' : '')
              : '<button data-sort="' +
                key +
                '">' +
                title +
                (key === sort ? icon(direction < 0 ? 'down' : 'up', 14) : '') +
                '</button>') +
            '</span>',
        )
        .join('') +
      '<span></span></div>'
    );
  }
  function holdingRow(h) {
    const p = h.position || {};
    return (
      '<a class="line item" href="' +
      link(h.t) +
      '">' +
      namecell(h.t, h.name, h.t + ' · ' + (p.cur || '—'), true) +
      '<span class="weight">' +
      pct(h.w, 1, false) +
      '</span><span class="curve">' +
      spark(h.spark, cls(h.d1)) +
      '</span><span class="day">' +
      chip(h.d1) +
      '</span><span class="amount">' +
      money(h.v) +
      '<small>' +
      chip(h.pnl) +
      '</small></span><span class="pnl">' +
      chip(h.pnl) +
      '</span>' +
      icon('right', 16) +
      '</a>'
    );
  }
  function holdingsTable(items, brief = false) {
    if (!items.length)
      return empty(brief ? 'Inga innehav i den här rapporten.' : 'Inga innehav matchar urvalet.');
    return '<div class="positions">' + tableHeader(brief) + items.map(holdingRow).join('') + '</div>';
  }
  function orderBy(items, key, dir) {
    return items.slice().sort((a, b) => {
      if (a[key] == null || b[key] == null) return Number(a[key] == null) - Number(b[key] == null);
      return dir * (key === 't' ? a.t.localeCompare(b.t, 'sv') : a[key] - b[key]);
    });
  }
  function home() {
    const topRows = orderBy(H, 'v', -1).slice(0, 5);
    main.innerHTML =
      hero() +
      '<div class="layout overview"><section class="panel chart" id="mainchart"></section>' +
      panel(
        'Kapitalfördelning',
        allocation(),
        btn('allocation', 'expand', 'Utforska fördelning', 'quiet'),
        'capital',
      ) +
      '<div class="column primary-col">' +
      panel(
        'Största innehav',
        holdingsTable(topRows, true),
        more('Visa alla' + (H.length ? ' (' + H.length + ')' : ''), '#/portfolj'),
        'hold',
      ) +
      panel('Marknad', markets(D.market?.slice(0, 4)), more('Visa marknad', '#/marknad')) +
      '</div>' +
      '<div class="column secondary-col">' +
      activity() +
      ops() +
      '</div></div>';
    paintEarth($('.planet canvas'));
    mount(plotConfig());
  }
  function searchbox(id, placeholder, value = '') {
    return (
      '<label class="input">' +
      icon('search') +
      '<input autocomplete="off" autocapitalize="off" spellcheck="false" id="' +
      id +
      '" type="search" aria-label="' +
      esc(placeholder) +
      '" placeholder="' +
      esc(placeholder) +
      '" value="' +
      esc(value) +
      '"></label>'
    );
  }
  const contains = (text, q) =>
    String(text || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .includes(
        q
          .normalize('NFD')
          .replace(/[\u0300-\u036f]/g, '')
          .toLowerCase()
          .trim(),
      );
  const segments = (type, items, active) =>
    '<div class="segments-ui">' +
    items
      .map(
        ([id, n]) =>
          '<button data-' + type + '="' + id + '" aria-pressed="' + (active === id) + '">' + n + '</button>',
      )
      .join('') +
    '</div>';
  function paintHoldings() {
    const rows = H.filter(
      (h) =>
        (!filter || (filter === 'ETF' ? h.region === 'ETF' : h.region && h.region !== 'ETF')) &&
        contains(h.t + ' ' + h.name + ' ' + short(h.t, h.name), query),
    );
    place('#holdrows', holdingsTable(orderBy(rows, sort, direction)));

    $$('[data-filter]').forEach((x) => x.setAttribute('aria-pressed', String(filter === x.dataset.filter)));
    place(
      '#sortLabel',
      icon('sort') +
        ' ' +
        { v: 'Värde', d1: '1 dag', t: 'Ticker', pnl: 'Avkastning', w: 'Vikt' }[sort] +
        (direction === 1 ? ' ↑' : ' ↓'),
    );
  }
  function riskBlock() {
    const s = D.metrics || {},
      n = D.performance?.date_count;
    const read = (x, unit) => {
      const count = ' · n = ' + (valid(x?.n) ? fmt(x.n, 0) : '—');
      if (x?.tillräckligt === false || (manifest.fixture && x?.tillräckligt == null))
        return 'För lite data' + count;
      if (x?.tillräckligt !== true || !valid(x.value) || !valid(x.n)) return 'Saknas' + count;
      return (unit ? pct(x.value) : fmt(x.value)) + count;
    };
    return panel(
      'Risk',
      dl([
        ['Volatilitet', read(s.volatility, true)],
        ['Sharpekvot', read(s.sharpe, false)],
        ['Största nedgång', read(s.drawdown, true)],
        ['Maxvikt per innehav', pct(D.rules?.max_position_weight, 0, false)],
      ]) +
        '<p class="note">' +
        (valid(n) ? fmt(n, 0) + ' börsdatum i historiken. ' : '') +
        (s.sharpe?.n == null ? 'Antal observationer per riskmått saknas.' : '') +
        '</p>',
      btn('method', 'info', 'Om måtten', 'quiet'),
    );
  }
  function portfolio() {
    main.innerHTML =
      pageTitle('Portfölj') +
      '<div class="layout"><div class="column">' +
      panel(
        'Innehav',
        '<div class="filters">' +
          segments(
            'filter',
            [
              ['', 'Alla'],
              ['stock', 'Aktier'],
              ['ETF', 'ETF:er'],
            ],
            filter,
          ) +
          searchbox('holdingSearch', 'Filtrera innehav', query) +
          '</div><div id="holdrows"></div>' +
          '<p class="note">Avkastning avser öppna innehav i SEK. Dagsrörelsen avser instrumentets lokala valuta.</p>',
        '<button class="text-btn" data-act="sort" id="sortLabel"></button>',
        'hold all',
      ) +
      '</div>' +
      '<div class="column">' +
      panel(
        'Kapitalfördelning',
        allocation(),
        btn('allocation', 'expand', 'Utforska fördelning', 'quiet'),
        'capital',
      ) +
      panel(
        'Portföljvärde',
        dl([
          ['Värde', money(K.nav, 2)],
          ['Insatt kapital', money(K.invested, 2)],
          ['Kassa', money(K.cash, 2)],
          ['Handelsavgifter', money(K.fees, 2)],
          ['Avkastning sedan start', chip(K.ret)],
          ['Samma insättningar i ACWI', money(K.shadow, 2)],
        ]),
        btn('privacy', mask ? 'blind' : 'eye', mask ? 'Visa belopp' : 'Dölj belopp'),
      ) +
      riskBlock() +
      '</div></div>';
    paintHoldings();
    $('#holdingSearch').oninput = (e) => {
      query = e.target.value;
      paintHoldings();
    };
  }
  function markets(rows) {
    if (!rows?.length) return empty('Marknadsdata saknas.');
    return (
      '<table class="markets"><thead><tr><th>Marknad</th><th>Senast</th><th>1 dag</th><th>1 mån</th></tr></thead><tbody>' +
      rows
        .map(
          (r) =>
            '<tr><td>' +
            esc(r.name?.split(' (')[0]) +
            '</td><td>' +
            fmt(r.senast, 3, 2) +
            '</td><td>' +
            chip(r['1d']) +
            '</td><td>' +
            chip(r['1m']) +
            '</td></tr>',
        )
        .join('') +
      '</tbody></table>'
    );
  }
  function market() {
    main.innerHTML =
      pageTitle('Marknad') +
      '<div class="layout"><div class="column">' +
      panel(
        'Marknadsläge',
        markets(D.market) +
          '<p class="note">Lokala indexnivåer och förändringar på börsdagen. Portföljgrafens jämförelser räknas i SEK.</p>',
        btn('source', 'info', 'Visa datakällor'),
      ) +
      panel(
        'Instrument',
        '<div class="filters">' +
          searchbox('universe', 'Sök bland instrument') +
          '</div><div id="universeList"></div>',
      ) +
      '</div>' +
      '<div class="column">' +
      panel(
        'Index i SEK',
        dl(D.bench.map((b, i) => [label(b), chip(D.bench_since?.[i])])) +
          '<p class="note">Sedan ' +
          date(D.meta.start_date, true) +
          '.</p>',
      ) +
      panel(
        'Styrelsens marknadsbild',
        D.sentiment?.text ? '<p class="prose">' + esc(D.sentiment.text) + '</p>' : empty('Bedömning saknas.'),
        tag(D.sentiment?.mood || '—'),
      ) +
      '</div></div>';
    const list = (q) => place('#universeList', catalog(q));
    list('');
    $('#universe').oninput = (e) => list(e.target.value);
  }
  function catalog(q) {
    const found = Object.entries(N)
      .filter(([t, n]) => contains(t + ' ' + n + ' ' + short(t, n), q))
      .sort(([a], [b]) => Number(!!byT(b)) - Number(!!byT(a)) || a.localeCompare(b));
    return found.length
      ? found
          .map(
            ([t, n]) =>
              '<a class="choice instrument" href="' +
              link(t) +
              '">' +
              namecell(t, n) +
              (byT(t) ? tag('Innehav') : '') +
              icon('right', 16) +
              '</a>',
          )
          .join('')
      : empty('Inga matchande instrument.');
  }
  function tradingItems(items) {
    return items.length
      ? items
          .map(
            (t, i) =>
              '<button class="trade-row" data-trade="' +
              i +
              '">' +
              tag(
                t.side === 'buy' ? 'Köp' : t.side === 'sell' ? 'Sälj' : '—',
                t.side === 'buy' ? 'pos' : 'neg',
              ) +
              '<span><b>' +
              esc(t.ticker) +
              '</b><small>' +
              date(t.date, true) +
              ' · ' +
              esc(t.time || '—') +
              '</small></span><span class="tradepx">' +
              quote(t.price, t.currency) +
              '</span><span>' +
              money(t.value_sek, 2) +
              '<small>Avgift ' +
              money(t.fee_sek, 2) +
              '</small></span>' +
              icon('right', 16) +
              '</button>',
          )
          .join('')
      : empty('Inga bokförda affärer i urvalet.');
  }
  function showTrades(items) {
    expandedTrades = items;
    place('#txs', tradingItems(items));
  }
  function tradeDetails(t, back = null) {
    dialog(
      (t.side === 'buy' ? 'Köp ' : 'Sälj ') + t.ticker,
      dl([
        ['Bokförd', date(t.date, true) + ' · ' + esc(t.time || '—')],
        ['Beslutsdag', date(t.decided, true)],
        ['Antal', valid(t.shares) ? '<span class="secret">' + fmt(t.shares, 6, 0) + '</span>' : missing],
        ['Kurs', quote(t.price, t.currency)],
        ['Belopp', money(t.value_sek, 2)],
        ['Avgift', money(t.fee_sek, 2)],
        ['Växelkurs', fmt(t.fx, 4)],
        ['Kurskälla', esc(t.price_source)],
        ['Valutakälla', esc(t.fx_source)],
      ]) +
        explain('Styrelsens motivering', t.reason || 'Motivering saknas.') + (t.trade_id ? more('Följ beslutet', '#/beslut/' + encodeURIComponent(t.trade_id)) + ' &nbsp; ' : '') +
        (tick(t.ticker) ? more('Öppna ' + t.ticker, link(t.ticker)) : ''),
      { back },
    );
  }
  function showFills(items) {
    const back = zoom ? expandPlot : null;
    if (items.length === 1) return tradeDetails(items[0], back);
    dialog('Affärer i diagrammet', tradingItems(items), { back });
    $$('[data-trade]', sheet).forEach(
      (el, i) =>
        (el.onclick = (e) => {
          e.stopPropagation();
          tradeDetails(items[i], () => showFills(items));
        }),
    );
  }
  async function trades(id) {
    main.innerHTML =
      pageTitle('Affärer') +
      '<div class="layout"><div class="column">' +
      panel(
        'Bokförda affärer',
        '<div class="filters">' +
          segments(
            'side',
            [
              ['', 'Alla'],
              ['buy', 'Köp'],
              ['sell', 'Sälj'],
            ],
            tradeFilter,
          ) +
          searchbox('txsearch', 'Sök affärer', tradeText) +
          '</div><div id="txs">' +
          state('Hämtar affärer…') +
          '</div>',
      ) +
      '</div><div class="column">' +
      panel('Väntande ordrar', pending()) +
      panel(
        'Handelskostnad',
        dl([
          ['Bokförda affärer', fmt(K.trades, 0)],
          ['Avgifter sedan start', money(K.fees, 2)],
        ]),
      ) +
      '</div></div>';
    try {
      const tx = await lazy('trades.json');
      if (id !== seq) return;
      const items = tx.trades.slice().reverse();
      const update = () =>
        showTrades(
          items.filter(
            (t) =>
              (!tradeFilter || t.side === tradeFilter) &&
              contains(t.ticker + ' ' + N[t.ticker] + ' ' + t.date + ' ' + (t.reason || ''), tradeText),
          ),
        );
      $('#txsearch').oninput = (e) => {
        tradeText = e.target.value;
        update();
      };
      $$('[data-side]').forEach(
        (b) =>
          (b.onclick = () => {
            tradeFilter = b.dataset.side;
            $$('[data-side]').forEach((k) => k.setAttribute('aria-pressed', String(k === b)));
            update();
          }),
      );
      update();
      if (tx.partial) $('#txs').insertAdjacentHTML('beforebegin', '<p>Urval av bokförda affärer.</p>');
    } catch (e) {
      if (id === seq) place('#txs', failure(e, 'retry'));
    }
  }
  // Decode timestamp offsets only. Prices are unchanged, including gaps.
  function compact(c, intraday) {
    if (!c) return [];
    const offsets = intraday ? c.io : c.do,
      values = intraday ? c.iv : c.dv;
    if (!offsets || !values) return [];
    const origin = intraday ? c.i0 * 1000 : Date.parse(c.d0);
    check(
      valid(origin) && Array.isArray(offsets) && Array.isArray(values) && offsets.length === values.length,
      'Ogiltig kursserie.',
    );
    const clock = new Intl.DateTimeFormat('sv-SE', {
      timeZone: 'Europe/Stockholm',
      hour: '2-digit',
      minute: '2-digit',
    });
    return offsets.map((o, i) => {
      const ms = origin + o * (intraday ? 60000 : 86400000);
      check(valid(o) && valid(ms) && (!i || o > offsets[i - 1]), 'Fel ordning i kursserien.');
      return {
        ms,
        d: new Date(ms).toISOString().slice(0, 10),
        time: intraday ? clock.format(ms) : null,
        values: [values[i]],
      };
    });
  }
  function instrumentConfig(obj, tx) {
    const d = compact(obj.charts, false),
      i = compact(obj.charts, true),
      data = d.length ? d : i;
    const span = data.length ? (data.at(-1).ms - data[0].ms) / 86400000 : 0;
    const short = i.length ? i : data;
    const options = [
      { key: '1w', name: '1 v', points: short, sessions: 5 },
      { key: '1m', name: '1 mån', points: short, sessions: 23 },
      { key: '3m', name: '3 mån', days: 92 },
      { key: '6m', name: '6 mån', days: 183 },
      { key: 'ytd', name: 'Årets', from: data.at(-1)?.d.slice(0, 4) + '-01-01' },
      { key: '1y', name: '1 år', days: 365 },
      { key: '3y', name: '3 år', days: 1096 },
      { key: '5y', name: '5 år', days: 1827 },
    ];
    const ranges = options.filter((r) => !r.days || r.days <= span + 10);
    return {
      title: 'Kursutveckling',
      instrument: true,
      series: [{ name: obj.charts?.cur || 'Kurs' }],
      currency: obj.charts?.cur || '',
      gav: obj.position?.gav,
      points: data,
      trades: tx,
      onTrade: showFills,
      ranges,
      range: ranges.some((r) => r.key === recentPriceRange) ? recentPriceRange : '1m',
      onRange: (k) => {
        recentPriceRange = k;
      },
    };
  }
  function fundamentals(f, c) {
    if (!f?.rows?.length) return empty('Nyckeltal saknas för det här instrumentet.');
    const field = ([name, v, type]) => {
      if (v == null) return [name, missing];
      if (type === 'txt') return [name, esc(v)];
      if (type.startsWith('pct')) return [name, pct(v, type === 'pct2' ? 2 : 1, false)];
      if (type.startsWith('mdr'))
        return [name, fmt(v, 2, 0) + ' mdr ' + esc(type === 'mdrusd' ? 'USD' : f.valuta || c)];
      return [name, fmt(v, 2, 0)];
    };
    return (
      dl(f.rows.map(field)) +
      (f.reports?.length
        ? '<h3>Vinst per aktie · ' +
          esc(f.valuta || c) +
          '</h3><table><thead><tr><th>Period</th><th>Utfall</th><th>Prognos</th><th>Avvikelse</th></tr></thead><tbody>' +
          f.reports
            .map(
              (r) =>
                '<tr><td>' +
                date(r.kvartal, true) +
                '</td><td>' +
                fmt(r.vinst_per_aktie) +
                '</td><td>' +
                fmt(r.förväntat) +
                '</td><td>' +
                chip(r.överraskning, 1) +
                '</td></tr>',
            )
            .join('') +
          '</tbody></table>'
        : '') +
      (f.next_report ? dl([['Nästa rapport', date(f.next_report, true)]]) : '')
    );
  }
  function analysis(a) {
    if (!a) return empty('Analysmodeller saknas för instrumentet.');
    const r = a.faktorrank_percentil,
      pi = a.piotroski_f,
      alt = a.altman_z,
      dcf = a.omvänd_dcf,
      gr = a.greenblatt;
    return (
      (r
        ? '<h3>Faktorpercentiler</h3>' +
          ['värde', 'kvalitet', 'momentum', 'låg_volatilitet']
            .map(
              (k, i) =>
                '<div class="factor"><span>' +
                ['Värde', 'Kvalitet', 'Momentum', 'Låg volatilitet'][i] +
                '</span><div>' +
                (valid(r[k]) ? '<i style="width:' + Math.min(100, Math.max(0, r[k])) + '%"></i>' : '') +
                '</div><b>' +
                fmt(r[k], 0) +
                '</b></div>',
            )
            .join('') +
          '<p class="note">Jämförelse med ' +
          fmt(r.av_antal_aktier, 0) +
          ' aktier enligt rapporten.</p>'
        : '') +
      dl([
        ['Räkenskapsår', date(a.räkenskapsår, true)],
        ['Piotroski F', pi?.poäng ? esc(pi.poäng) + ' · ' + esc(pi.tolkning) : missing],
        ['Altman Z', valid(alt?.z) ? fmt(alt.z) + ' · ' + esc(alt.zon) : missing],
        ['Greenblatt', esc(gr?.tolkning)],
        ['Vinstavkastning EBIT/EV', pct(gr?.vinstavkastning_ebit_ev, 1, false)],
        ['Avkastning på kapital', pct(gr?.avkastning_på_kapital, 1, false)],
        ['Omvänd DCF · tillväxtkrav per år', pct(dcf?.kräver_fcf_tillväxt_per_år_10_år, 1, false)],
      ]) +
      (dcf?.tolkning ? explain('Omvänd DCF', dcf.tolkning + '. ' + (dcf.antaganden || '')) : '')
    );
  }
  async function instrument(t, id) {
    activeInstrument = t;
    if (!tick(t) || !/^[A-Z0-9.^=-]{1,32}$/.test(t)) {
      main.innerHTML =
        pageTitle('Okänt instrument') +
        empty('Instrumentet finns inte i rapporten.') +
        more('Till portföljen', '#/portfolj');
      return;
    }
    main.innerHTML =
      '<a class="crumb" href="#/portfolj">' +
      icon('left', 16) +
      ' Portfölj</a>' +
      disclaimer +
      state('Hämtar ' + t + '…');
    const [inst, tx] = await Promise.allSettled([lazy('instruments/' + t + '.json'), lazy('trades.json')]);
    if (id !== seq) return;
    try {
      if (inst.status === 'rejected') throw inst.reason;
      const o = inst.value,
        p = o.position,
        h = byT(t),
        cur = p?.cur || o.charts?.cur || '—';
      const items = tx.value?.trades.filter((x) => x.ticker === t).reverse() || [];
      const cfg = instrumentConfig(o, items);
      const price = p?.last ?? o.charts?.dv?.at(-1),
        d1 = h?.d1 ?? o.candidate?.d1;
      const order = (D.pending || []).findIndex((r) => r.ticker === t);
      const details = p
        ? dl([
            ['Marknadsvärde', money(h?.v)],
            ['Andel av portföljen', pct(h?.w, 2, false)],
            ['Avkastning i SEK', chip(h?.pnl)],
            ['Antal', valid(p.shares) ? '<span class="secret">' + fmt(p.shares, 6, 0) + '</span>' : missing],
            ['GAV', quote(p.gav, cur)],
            ['GAV i SEK', quote(p.gav_sek, 'kr')],
            ['Anskaffningsvärde', money(p.cost, 2)],
            ['Växelkurs till SEK', fmt(p.fx, 4)],
          ])
        : empty(h ? 'Positionsdata saknas.' : 'Ingår inte i portföljen.');
      main.innerHTML =
        '<div class="crumbline"><a class="crumb" href="#/portfolj">' +
        icon('left', 16) +
        ' Portfölj</a>' +
        stamp() +
        '</div><div class="instrument-top"><div>' +
        badge(t) +
        '<div><h1>' +
        esc(short(t, o.name)) +
        '</h1><p>' +
        esc(t) +
        ' · ' +
        esc(h?.region === 'ETF' ? 'ETF' : o.fund?.bransch || o.fund?.typ || 'Instrument') +
        ' · Stängning ' +
        date(D.meta.data_date) +
        '</p></div></div><div class="quote"><b>' +
        fmt(price) +
        ' <small>' +
        esc(cur) +
        '</small></b><span>' +
        chip(d1) +
        ' <small>1 dag</small></span></div></div>' +
        disclaimer +
        '<div class="layout instrument-layout"><section id="mainchart" class="panel chart"></section>' +
        panel(
          'Position',
          details + (order >= 0 ? orderItem(D.pending[order], order) : ''),
          btn('privacy', mask ? 'blind' : 'eye', mask ? 'Visa belopp' : 'Dölj belopp'),
        ) +
        '<section class="panel research"><div id="pills"></div><div id="reading"></div></section>' +
        '<div class="column">' +
        panel(
          'Affärer',
          tx.status === 'fulfilled' ? '<div id="txs"></div>' : failure(tx.reason, 'retry'),
          more('Alla affärer', '#/affarer'),
        ) +
        (o.fund?.about
          ? panel('Om instrumentet', '<p class="prose" lang="en">' + esc(o.fund.about) + '</p>')
          : '') +
        '</div></div>';
      const read = () => {
        place(
          '#pills',
          segments(
            'pane',
            [
              ['tes', 'Tes'],
              ['fund', 'Nyckeltal'],
              ['models', 'Analys'],
            ],
            pane,
          ),
        );
        const th = o.thesis;
        let html = th
          ? '<div class="thesis-title"><h2>Investeringstes</h2>' +
            tag(th.status || '—', th.status === 'försvagad' ? 'warn' : '') +
            '</div><p class="prose">' +
            esc(th.tes || 'Tes saknas.') +
            '</p>' +
            explain('Säljvillkor', th.sälj_om || 'Säljvillkor saknas.') +
            dl([
              ['Tes sedan', date(th.sedan, true)],
              ['Bevakad säljnivå', quote(th.säljnivå, cur)],
              ['Nästa rapport', date(th.nästa_rapport || o.fund?.next_report, true)],
            ])
          : empty('Det finns ingen öppen investeringstes i rapporten.');
        if (o.note || o.candidate?.note) html += explain('Analytikerns anteckning', o.note || o.candidate.note);
        place(
          '#reading',
          pane === 'tes' ? html : pane === 'fund' ? fundamentals(o.fund, cur) : analysis(o.analys),
        );
        $$('[data-pane]').forEach(
          (b) =>
            (b.onclick = () => {
              pane = b.dataset.pane;
              read();
              $('[data-pane="' + pane + '"]').focus({ preventScroll: true });
            }),
        );
      };
      read();
      showTrades(items);
      mount(cfg);
      document.title = short(t, o.name) + ' · AI-styrelsen';
    } catch (e) {
      main.innerHTML = pageTitle(t) + failure(e, 'retry') + more('Till portföljen', '#/portfolj');
    }
  }
  function search() {
    dialog('Sök instrument', searchbox('seek', 'Namn eller ticker') + '<div id="matches"></div>', {
      type: 'finder',
    });
    const el = $('#seek');
    const show = () => {
      place('#matches', catalog(el.value));
      results = $$('#matches a');
    };
    show();
    el.oninput = show;
    el.focus();
    sheet.onkeydown = (e) => {
      if (!$('#seek')) return;
      if (e.key === 'Enter' && document.activeElement === el) {
        e.preventDefault();
        results[0]?.click();
      }
      if (['ArrowDown', 'ArrowUp'].includes(e.key)) {
        e.preventDefault();
        const n = results.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1);
        (n < 0 ? el : results[Math.min(n, results.length - 1)] || el).focus();
      }
    };
  }
  function method() {
    const p = D.performance,
      m = D.metrics;
    dialog(
      'Så läser du avkastningen',
      dl([
        ['Startdatum', date(D.meta.start_date, true)],
        ['Börsdata till och med', date(D.meta.data_date, true)],
        ['Historikrader', fmt(p?.n, 0)],
        ['Unika börsdatum', fmt(p?.date_count, 0)],
        ['Senast bokförd avkastning', chip(K.ret)],
        ['Portfölj vid grafens slut', chip(reportEnd()?.v?.nav)],
        ['MSCI ACWI vid grafens slut', chip(reportEnd()?.v?.ACWI)],
        [
          'Mot MSCI ACWI i grafen',
          valid(m?.excess_acwi_pp)
            ? sign(m.excess_acwi_pp) + fmt(m.excess_acwi_pp) + ' procentenheter'
            : missing,
        ],
        ['Efter AI-kostnad', valid(m?.after_ai_cost_ret) ? chip(m.after_ai_cost_ret) : 'Saknas'],
      ]) +
        (bookingDay() && reportEnd()?.d && bookingDay() > reportEnd().d
          ? explain(
              'Två datum',
              'Överst visas portföljvärdet och avkastningen för portföljen och index vid bokföringen den ' +
                date(bookingDay(), true) + '. Grafen och forskningsresultaten slutar den ' +
                date(reportEnd().d, true) + '. Därför kan procentsatserna skilja sig.',
            )
          : '') +
        explain(
          'Jämförelsen',
          'Portföljens andelsvärde tar hänsyn till insättningar. Handelsavgifter ingår. AI-kostnaden redovisas separat. Alla serier avser avkastning i SEK sedan samma startdag. Periodvalet ändrar bara vilka observationer du ser.',
        ) +
        explain(
          'Precision',
          'Skillnaden mot ACWI beräknas före avrundning. Därför kan den skilja sig från differensen mellan de två avrundade procentsatserna.',
        ) +
        (manifest.fixture
          ? explain(
              'För lite data för slutsatser',
              'Den 1 december finns två observationer. Den första är startvärdet. Punkterna visas i rapportordning med jämnt avstånd. De få börsdagarna räcker inte för att avgöra om styrelsen slår index.',
            )
          : '') +
        more('Risk och portfölj', '#/portfolj'),
    );
  }
  function source() {
    dialog(
      'Rapport och källor',
      dl([
        ['Underlag', manifest.fixture ? 'Fryst exempel' : 'Publicerad rapport'],
        ['Rapportens kursdag', date(D.meta.data_date, true)],
        ...(bookingDay() ? [['Affärer bokförda', date(bookingDay(), true)]] : []),
        ['Senaste möte', date(D.status?.last_meeting, true)],
        ['Nästa möte', esc(D.status?.next_meeting) || 'Ej angivet'],
        ['Driftstatus', esc(D.status?.run_status) || 'Uppgift saknas'],
        ['Schema', esc(manifest.schema_version)],
        ['Version', esc(manifest.snapshot_id.slice(0, 12))],
      ]) +
        explain(
          'Pappersportfölj',
          'Inga riktiga pengar används. Rapporterna är tidsstämplade och innehåller inga realtidskurser. Texterna återger styrelsens bedömningar och är inte investeringsråd.',
        ) +
        (manifest.fixture
          ? explain(
              'Förhandsvisning',
              'Datan är fryst vid den angivna versionen. Fördelningen och jämförbara kurvor har tagits fram i ett separat, testat datautdrag.',
            )
          : '<button class="primary" data-act="refresh">Läs in på nytt</button>') +
        '<a class="more" target="_blank" rel="noopener noreferrer" href="' +
        repo +
        (/^[a-f0-9]{40}$/.test(manifest.source_commit || manifest.snapshot_id)
          ? '/tree/' + (manifest.source_commit || manifest.snapshot_id) : '') +
        '">Källkod och underlag ' +
        icon('up') +
        '</a>',
    );
  }
  function notices() {
    const c = K.credit;
    dialog(
      'Meddelanden',
      (c?.varna
        ? '<div class="warning">' +
          icon('alert') +
          ' Lågt API-saldo</div>' +
          dl([
            ['Rapportdatum', date(D.meta.date, true)],
            ['Rapporterat saldo', money(c.usd, 2, 'USD')],
            ['Beräknad räckvidd då', valid(c.dagar) ? 'cirka ' + fmt(c.dagar, 0) + ' dagar' : missing],
          ]) +
          '<p>Räckvidden är en uppskattning från rapporten. Aktuellt saldo saknas.</p>'
        : '<p>Ingen saldovarning i rapporten.</p>') +
        '<h3>Väntande ordrar</h3>' +
        pending() +
        more('Se alla affärer', '#/affarer'),
    );
  }
  function selectSort() {
    dialog(
      'Sortera innehav',
      [
        ['v', 'Värde'],
        ['w', 'Vikt'],
        ['pnl', 'Avkastning'],
        ['d1', '1 dag'],
        ['t', 'Ticker'],
      ]
        .map(
          ([key, title]) =>
            '<button data-sort="' +
            key +
            '" class="choice">' +
            title +
            (sort === key ? (direction < 0 ? ' ↓' : ' ↑') : '') +
            '</button>',
        )
        .join('') + '<p>Välj samma kolumn igen för att byta riktning.</p>',
    );
  }
  function openOrder(i) {
    const o = D.pending[i];
    dialog(
      'Order · ' + o.ticker,
      tag('Väntar på genomförande', 'warn') +
        dl([
          ['Beslut', esc({ sell: 'Sälj', buy: 'Köp' }[o.action] || o.action)],
          ['Beslutsdag', date(o.decided, true)],
          ['Målvikt', pct(o.target_weight, 2, false)],
        ]) +
        explain('Plan enligt rapporten', o.plan || 'Uppgift saknas.') +
        explain('Styrelsens motivering', o.reason || 'Motivering saknas.') +
        (tick(o.ticker) ? more('Öppna ' + o.ticker, link(o.ticker)) : ''),
      { back: sheet.open ? notices : null },
    );
  }
  function togglePrivacy() {
    mask = !mask;
    document.body.classList.toggle('private', mask);
    $$('[data-act=privacy]').forEach((b) => {
      b.innerHTML = icon(mask ? 'blind' : 'eye');
      b.title = mask ? 'Visa belopp' : 'Dölj belopp';
      b.setAttribute('aria-label', b.title);
    });
    msg(mask ? 'Beloppsfält dolda. Text från möten kan innehålla belopp.' : 'Belopp visas');
  }
  const actions = {
    history: () => historyDialog(),
    search,
    notices,
    source,
    method,
    expand: expandPlot,
    table: valuesTable,
    compare: compareDialog,
    close: closeDialog,
    return: () => modalBack?.(),
    privacy: togglePrivacy,
    sort: selectSort,
    allocation: () => groupDialog(),
    refresh: () => start(),
    retry: () => route(false),
    meeting: () =>
      dialog(
        'Möte ' + fmt(D.latest?.number, 0),
        ' <p>' +
          date(D.latest?.date, true) +
          ' · Ordförandens sammanfattning</p><p class="prose">' +
          esc(D.latest?.summary) +
          '</p>' +
          explain('Följs upp', D.latest?.next || 'Ingen uppföljning angiven.') + more('Öppna styrelserummet', '#/styrelsen'),
      ),
  };
  document.addEventListener('click', (e) => {
    const b = e.target.closest('button,a,[data-arc]');
    if (!b) return;
    if (b.matches('a')) {
      if (b.classList.contains('skip')) {
        e.preventDefault();
        main.focus();
        return;
      }
      if (sheet.open) closeDialog();
      if (b.getAttribute('href') === location.hash) {
        e.preventDefault();
        window.scrollTo(0, 0);
      }
      return;
    }
    const a = b.dataset;
    if (a.act && Object.hasOwn(actions, a.act)) actions[a.act]();
    else if (a.bench !== undefined) {
      const wasZoom = !!modalBack;
      compare = a.bench;
      closeDialog();
      mount(plotConfig());
      if (wasZoom) expandPlot();
    } else if (a.market) {
      const us = a.market === 'US';
      dialog(
        us ? 'New York' : 'Stockholm',
        '<p>Innehav handlade i ' +
          (us ? 'USD' : 'SEK') +
          '. Valutan avser handeln. En fonds underliggande exponering kan vara global.</p>' +
          H.filter((h) => h.position?.cur === (us ? 'USD' : 'SEK'))
            .map(
              (h) =>
                '<a class="choice" href="' +
                link(h.t) +
                '">' +
                namecell(h.t, h.name) +
                chip(h.d1) +
                icon('right') +
                '</a>',
            )
            .join('') +
          more('Till marknad', '#/marknad'),
      );
    } else if (a.group !== undefined || a.arc !== undefined) groupDialog(+(a.group ?? a.arc));
    else if (a.filter !== undefined) {
      filter = a.filter;
      paintHoldings();
    } else if (a.order !== undefined) openOrder(+a.order);
    else if (a.sort) {
      direction = sort === a.sort ? -direction : a.sort === 't' ? 1 : -1;
      sort = a.sort;
      if (sheet.open) closeDialog();
      paintHoldings();
    } else if (a.trade !== undefined) tradeDetails(expandedTrades[+a.trade]);
  });
  document.addEventListener('pointerover', (e) => {
    if (e.pointerType === 'touch') return;
    const g = e.target.closest('[data-arc],[data-group]');
    if (g) focusGroup(+(g.dataset.group ?? g.dataset.arc));
  });
  document.addEventListener('pointerout', (e) => {
    if (e.target.closest('[data-arc],[data-group]')) focusGroup();
  });
  document.addEventListener('keydown', (e) => {
    if (!D || sheet.open || e.target.matches('input,textarea')) return;
    if (e.key === '/' || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k')) {
      e.preventDefault();
      search();
    }
  });
  // Ignore late responses if the user moved to a different instrument.
  const positions = new Map();
  async function route(reset = true) {
    if (!D) return;
    closeDialog();
    const id = ++seq;
    chart?.destroy();
    chart = null;
    const hash = location.hash || '#/styrelsen';
    Atlas.leave();
    if (current) positions.set(current, window.scrollY);
    let [page, token] = hash.slice(2).split('/');
    const section=Atlas.pages.includes(page);
    if (!section && page !== 'i' && !pages.some((x) => x[0] === page)) page = '';
    top(section ? 'styrelsen' : page === 'i' ? 'portfolj' : page);
    document.title = (pages.find((a) => a[0] === page)?.[1] || 'Instrument') + ' · AI-styrelsen';
    try {
      if (section) {
        main.innerHTML = disclaimer + state('Öppnar ' + Atlas.titles[page].toLowerCase() + '…');
        await Atlas.open({page, path: hash.slice(2).split('/').slice(1), main,D,manifest,lazy,dialog,disclaimer,closeDialog,repo,validRoute:()=>id===seq});
      } else if (page === 'portfolj') portfolio();
      else if (page === 'affarer') await trades(id);
      else if (page === 'marknad') market();
      else if (page === 'i') {
        pane = 'tes';
        await instrument(decodeURIComponent(token || ''), id);
      } else home();
    } catch (e) {
      if (id === seq) main.innerHTML = disclaimer + failure(e);
    }
    if (id !== seq) return;
    const back = (current.startsWith('#/i/') && page !== 'i') ||
      (current.startsWith('#/beslut/') && hash === '#/beslut');
    current = hash;
    if (reset) {
      window.scrollTo(0, back ? positions.get(hash) || 0 : 0);
      main.focus({ preventScroll: true });
    }
  }
  async function start() {
    const id = ++seq;
    D = null;
    cache.clear();
    closeDialog();
    chart?.destroy();
    top('');
    main.innerHTML = disclaimer + state('Hämtar rapporten…');
    try {
      const m = await file('manifest.json');
      check(
        typeof m.snapshot_id === 'string' && m.snapshot_id && m.data_date && m.files,
        'Manifestet saknar versionsuppgifter.',
      );
      const o = await file('overview.json', m);
      check(
        o.kpi &&
          o.meta?.data_date === m.data_date &&
          Array.isArray(o.holdings) &&
          Array.isArray(o.bench) &&
          o.holdings.every((x) => typeof x?.t === 'string'),
        'Rapporten saknar grunduppgifter.',
      );
      if (id !== seq) return;
      manifest = m;
      D = o;
      K = o.kpi;
      H = o.holdings;
      N = o.instruments || Object.fromEntries(H.map((x) => [x.t, x.name]));
      await route();
    } catch (e) {
      if (id === seq) main.innerHTML = disclaimer + failure(e);
    }
  }
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  window.addEventListener('hashchange', () => route());
  start();
})();
