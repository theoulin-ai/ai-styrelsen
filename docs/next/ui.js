// Shared formatting and small SVG primitives. JSON never contributes raw markup.
const UI = (() => {
  const glyphs = {
    council:'M8 7a4 4 0 1 1 8 0 4 4 0 1 1-8 0ZM5 21v-2a7 5 0 0 1 14 0v2M5 5a3 3 0 0 0 0 6M19 5a3 3 0 0 1 0 6M1 19v-2q0-3 3-3M23 19v-2q0-3-3-3',
    grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    wallet:
      'M20 8V5a1 1 0 0 0-1.3-1L5 6.4a2.5 2.5 0 0 0 .4 5H21M5 8h15a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H5a2 2 0 0 1-2-2V9m18 4h-5a2 2 0 0 0 0 4h5',
    pie: 'M10 3a9 9 0 1 0 11 11H10z M14 2v8h8a9 9 0 0 0-8-8z',
    trade: 'M3 7h17m-4-4 4 4-4 4 M21 17H4m4-4-4 4 4 4',
    market:
      'M3 11v9m0-14V3m6 9v5m0-9V2m6 12v8m0-12V5m6 3v9m0-13V2M1.5 6h3v5h-3zM7.5 8h3v4h-3zM13.5 10h3v4h-3zM19.5 4h3v4h-3z',
    search: 'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
    bell: 'M9 19a3 3 0 0 0 6 0M18.5 9a6.5 6.5 0 1 0-13 0c0 5-2.5 6-2.5 7.5h18C21 15 18.5 14 18.5 9Z',
    close: 'M6 6l12 12M6 18 18 6',
    right: 'm9 6 6 6-6 6',
    left: 'm15 6-6 6 6 6',
    down: 'm6 9 6 6 6-6',
    arrow: 'M4 12h16m-6-6 6 6-6 6',
    back: 'M20 12H4m6-6-6 6 6 6',
    expand: 'M9 4H4v5m11-5h5v5M9 20H4v-5m11 5h5v-5',
    up: 'M5 19 19 5M6 5h13v13',
    fall: 'M5 5l14 14M6 19h13V6',
    trend: 'm2 17 7-7 4 4 8-9m-6 0h6v6',
    info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v5m0-9v.4',
    calendar: 'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM7 3v4m10-4v4M3 10h18',
    shield: 'M12 2 3.5 5.5V11c0 5 4 9 8.5 11 4.5-2 8.5-6 8.5-11V5.5ZM8.5 12l2.5 2.5 5-5',
    eye: 'M2 12S5 5 12 5s10 7 10 7-3 7-10 7S2 12 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    blind: 'm3 3 18 18M10 5q8-1 12 7l-3 4m-3 2c-6 3-11-1-14-6l3-4',
    history: 'M3 5v5h5M3 10a9 9 0 1 1 1.5 7M12 7v5l3 2',
    clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 7v5l3 2',
    check: 'm4 12 5 5L20 6',
    more: 'M5 12h.2M12 12h.2M19 12h.2',
    chart: 'M4 20V4m0 16h17M8 15l4-5 4 2 5-7',
    sort: 'M8 20V4L4 8m12-4v16l4-4',
    filter: 'M4 7h6m4 0h6M4 17h10m4 0h2M14 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM18 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z',
    pulse: 'M2 12h5l3-9 4 18 3-9h5',
    doc: 'M6 2h8l5 5v15H5V2ZM14 2v6h5M9 12h6m-6 5h5',
    globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2c-6 5-6 15 0 20 6-5 6-15 0-20Z',
    download: 'M4 16v4h16v-4M12 3v12m-5-5 5 5 5-5',
    alert: 'M12 3 2 20h20ZM12 9v4m0 3v.2',
    table: 'M3 4h18v16H3zM3 9h18M3 14.5h18M11 9v11',
    plus: 'M4 12h16M12 4v16',
    minus: 'M4 12h16',
  };
  const icon = (name, size = 18) =>
    '<svg width="' +
    size +
    '" height="' +
    size +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
    (glyphs[name] || '') +
    '"/></svg>';
  const logo =
    '<svg class="logo" width="36" height="36" viewBox="0 0 42 40" aria-hidden="true"><path fill="#a3e6ff" d="M1 36 18 4h6L7 36Z"/><path fill="#57b6ff" d="M10 36 25.5 6.8 29 13.5 17 36Z"/><path fill="#387eff" d="M20 36 30.5 16.3 41 36H33L30.5 31.3 28 36Z"/></svg>';
  const esc = (s) =>
    String(s ?? '').replace(
      /[<>"'&]/g,
      (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&#39;' })[c],
    );
  const valid = Number.isFinite,
    memo = new Map(),
    missing = '<span class="missing" aria-label="Uppgift saknas">—</span>';
  function fmt(n, places = 2, min = places) {
    if (!valid(n)) return '—';
    const key = min + '-' + places;
    if (!memo.has(key))
      memo.set(
        key,
        new Intl.NumberFormat('sv-SE', {
          minimumFractionDigits: min,
          maximumFractionDigits: places,
          useGrouping: true,
        }),
      );
    return memo.get(key).format(n);
  }
  const shortDate = (s, year = false) => {
    if (!s || !Number.isFinite(Date.parse(s))) return '—';
    return new Date(s)
      .toLocaleDateString('sv-SE', {
        day: 'numeric',
        month: 'short',
        year: year ? 'numeric' : undefined,
        timeZone: 'UTC',
      })
      .replace('.', '');
  };
  const cls = (n) => (!valid(n) || !n ? '' : n > 0 ? 'pos' : 'neg');
  const sign = (n) => (n > 0 ? '+' : '');
  const pct = (n, d = 2, signed = true) =>
    valid(n) ? (signed ? sign(n) : '') + fmt(n * 100, d) + '\u00a0%' : '—';
  const chip = (n, d = 2) => (valid(n) ? '<span class="num ' + cls(n) + '">' + pct(n, d) + '</span>' : missing);
  const money = (n, d = 0, c = 'kr') =>
    valid(n) ? '<span class="secret num">' + fmt(n, d) + ' ' + esc(c) + '</span>' : missing;
  const tag = (str, tone = '') => '<span class="tag ' + tone + '">' + esc(str) + '</span>';
  const short = (t, name) =>
    name?.replace(/(,? Inc\.?| Corporation| Company| AB \(publ\)| Ltd\.)$/, '') || t;
  // Neutral identifiers derived from the ticker: no company logos, colours or names are imitated.
  const tones = ['#1f3b63', '#23485a', '#2f3f6e', '#3a3566', '#244f4a', '#4a3b2a', '#3d2f4f', '#2b4258'];
  function badge(t) {
    const core = String(t || '').replace(/\.[A-Z]{1,3}$/, '').replace(/[^A-Z0-9]/g, '');
    let h = 0;
    for (const ch of String(t || '')) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    return (
      '<span class="ticker-logo" style="background:' +
      tones[h % tones.length] +
      ';color:#e6eefb" aria-hidden="true">' +
      esc(core.slice(0, 2) || '?') +
      '</span>'
    );
  }
  function namecell(t, n, meta, compact = false) {
    const first = compact
      ? '<span class="concise"><b>' +
        esc(String(t).replace(/\.[A-Z]{1,3}$/, '').split('-')[0]) +
        '</b><small>' +
        esc(short(t, n)) +
        '</small></span>'
      : '';
    return (
      '<span class="company">' +
      badge(t) +
      first +
      '<span><b>' +
      esc(short(t, n)) +
      '</b><small>' +
      esc(meta ?? t) +
      '</small></span></span>'
    );
  }
  function spark(values, color) {
    const a = values?.filter(valid);
    if (!a || a.length < 2) return missing;
    const min = Math.min(...a),
      max = Math.max(...a);
    let path = '',
      end = true;
    values.forEach((v, i) => {
      if (!valid(v)) {
        end = true;
        return;
      }
      path +=
        (end ? 'M' : 'L') +
        ((i * 100) / (values.length - 1)).toFixed(1) +
        ' ' +
        (max === min ? 15 : 27 - (24 * (v - min)) / (max - min)).toFixed(1);
      end = false;
    });
    return (
      '<svg viewBox="0 0 100 30" class="spark ' +
      color +
      '" role="img" aria-label="Senaste ' +
      a.length +
      ' stängningskurserna"><path d="' +
      path +
      '" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'
    );
  }
  const link = (t) => '#/i/' + encodeURIComponent(t);
  const label = (b) => (b?.t === 'ACWI' ? 'MSCI ACWI' : b?.name || b?.t);
  const btn = (act, ic, txt, cls = '') =>
    '<button type="button" class="icon ' +
    cls +
    '" data-act="' +
    act +
    '" aria-label="' +
    esc(txt) +
    '" title="' +
    esc(txt) +
    '">' +
    icon(ic) +
    '</button>';
  const dl = (rows) =>
    '<dl class="facts">' +
    rows
      .map(([k, v]) => '<div><dt>' + esc(k) + '</dt><dd>' + (v || v === 0 ? v : missing) + '</dd></div>')
      .join('') +
    '</dl>';
  return {
    icon,
    logo,
    esc,
    valid,
    fmt,
    missing,
    date: shortDate,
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
  };
})();
