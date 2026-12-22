// SVG coordinates, viewport and hit testing only. Values always come from JSON.
function mountPlot(root, cfg) {
  const { esc, fmt, date, pct, icon, valid, btn } = UI;
  const { instrument = false, trades = [], currency = '', title, expanded = false, gav = null } = cfg;
  let mode = cfg.range,
    all = [],
    cursor = -1,
    lo = 0,
    hi = 0,
    plot,
    hit,
    tip,
    marker,
    geo;
  const colors = ['#55acff', '#b299ff'];
  const vtext = (v, unit = true) =>
    !valid(v) ? '—' : instrument ? fmt(v) + (unit ? ' ' + esc(currency) : '') : pct(v);
  const state = {
    get range() {
      return mode;
    },
    get lo() {
      return lo;
    },
    get hi() {
      return hi;
    },
  };
  const titleOf = (p, i) =>
    date(p.d, true) +
    (p.time ? ' · ' + p.time : '') +
    (p.start
      ? ' · start'
      : p.run && all.some((r, j) => r.d === p.d && j !== i)
        ? ' · körning ' + date(p.run)
        : '');
  const paintKeys = () =>
    '<div class="legend">' +
    cfg.series
      .map((s, i) => {
        const key = '<span class="key"><i class="swatch s' + i + '"></i>' + esc(s.name) + '</span>';
        return i === 1 && cfg.compare
          ? '<button data-act="compare" aria-label="Välj jämförelseindex">' +
              key +
              icon('down', 14) +
              '</button>'
          : key;
      })
      .join('') +
    (instrument && valid(gav)
      ? '<span class="key avgkey"><i class="swatch avg"></i>GAV ' + fmt(gav) + '</span>'
      : '') +
    (cfg.compare && cfg.series.length === 1
      ? '<button data-act="compare" aria-label="Välj jämförelseindex">' + icon('plus', 15) + ' Index</button>'
      : '') +
    '</div>';
  if (!cfg.points?.length || !cfg.points.some((p) => p.values.some(valid))) {
    root.innerHTML =
      '<h2>' + esc(title) + '</h2><p class="empty">Det finns ingen serie för den här perioden.</p>';
    return { ...state, destroy() {} };
  }
  root.innerHTML =
    '<div class="plot-title"><h2>' +
    esc(title) +
    '</h2>' +
    (!instrument && !cfg.record && !cfg.research ? btn('method', 'info', 'Om avkastningen', 'quiet') : '') +
    '<div class="ranges">' +
    cfg.ranges.map((r) => '<button data-range="' + r.key + '">' + r.name + '</button>').join('') +
    '</div>' +
    '<div class="chart-tools">' +
    (expanded ? btn('table', 'table', 'Visa värden i tabell') : btn('expand', 'expand', 'Förstora diagram')) +
    '</div></div>' +
    '<div class="keyrow">' +
    paintKeys() +
    (instrument
      ? '<span class="granularity"></span>'
      : !expanded && !cfg.record && !cfg.research
        ? '<button data-act="history" class="dayview">' + icon('history', 16) + 'Dag för dag</button>'
        : '') +
    '</div>' +
    '<div class="plot"><div class="art"></div><div class="hit" role="slider" aria-label="' +
    esc(title) +
    ', bläddra mellan observationer" aria-valuemin="1" tabindex="0"><div class="probe" hidden></div><div class="tip" hidden></div></div></div>' +
    (expanded
      ? '<div class="window"><span class="bounds"></span><button class="text-btn" data-reset>Återställ</button><div class="select-window"><div class="miniart"></div><input type="range" min="0" step="1" aria-label="Första punkt"><input type="range" min="0" step="1" aria-label="Sista punkt"></div><p>Dra i handtagen för att zooma. Dra det valda området i sidled för att flytta det.</p></div>'
      : '');
  plot = root.querySelector('.plot');
  hit = plot.querySelector('.hit');
  tip = hit.querySelector('.tip');
  marker = hit.querySelector('.probe');
  const art = plot.querySelector('.art'),
    ranges = root.querySelectorAll('[data-range]');
  const frame = root.querySelector('.select-window');
  const handles = frame?.querySelectorAll('input');
  function choose(key) {
    mode = key;
    const def = cfg.ranges.find((x) => x.key === key) || cfg.ranges[0];
    all = def.points || cfg.points;
    const last = all.at(-1)?.d;
    if (def.days) {
      const offset = Date.parse(last) - def.days * 86400000;
      all = all.filter((p) => Date.parse(p.d) >= offset);
    }
    if (def.from) all = all.filter((p) => p.d >= def.from);
    if (def.sessions) {
      const days = [...new Set(all.map((v) => v.d))].slice(-def.sessions);
      all = all.filter((p) => p.d >= days[0]);
    }
    if (instrument)
      root.querySelector('.granularity').textContent = all[0]?.time ? '30 min · svensk tid' : 'Dagskurs';
    ranges.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.range === mode)));
    lo = 0;
    hi = all.length - 1;
    if (frame) {
      handles.forEach((b) => (b.max = hi));
      const overview = frame.querySelector('.miniart');
      overview.innerHTML = UI.spark(
        all.map((p) => p.values[0]),
        '',
      );
      overview.setAttribute('aria-hidden', 'true');
      overview.querySelector('svg')?.setAttribute('preserveAspectRatio', 'none');
    }
    if (cfg.onRange) cfg.onRange(mode);
    unpin();
    draw();
  }
  const hide = () => {
    marker.hidden = tip.hidden = true;
    cursor = -1;
  };
  let pinned = false;
  function unpin() {
    if (!cfg.record) {
      pinned = false;
      hide();
    }
  }
  function draw() {
    const a = all.slice(lo, hi + 1);
    const W = plot.clientWidth,
      H = plot.clientHeight;
    if (W < 100 || !H) return;
    const mobile = W < 505,
      L = mobile ? 6 : 9,
      R = mobile ? 56 : 69,
      T = 15,
      B = 32;
    const X = W - R,
      Y = H - B,
      width = X - L,
      height = Y - T;
    const vec = a.flatMap((row) => row.values).filter(valid);
    if (!vec.length) {
      art.innerHTML = '<div class="empty">Kurser saknas i intervallet.</div>';
      hit.hidden = true;
      geo = null;
      return;
    }
    hit.hidden = false;
    const inRange = trades.filter((t) => t.date >= a[0].d && t.date <= a.at(-1).d && valid(t.price));
    if (valid(gav)) vec.push(gav);
    inRange.forEach((t) => vec.push(t.price));
    let min = Math.min(...vec),
      max = Math.max(...vec);
    const delta = max - min || Math.abs(max) * 0.02 || 0.01;
    min -= delta * 0.08;
    max += delta * 0.08;
    const step0 = (max - min) / (height > 345 ? 7 : 5.7),
      scale = 10 ** Math.floor(Math.log10(step0));
    const step = ([1, 1.5, 2, 2.5, 4, 5, 7.5, 10].find((v) => v * scale >= step0) || 10) * scale;
    const x = (i) => (a.length === 1 ? (L + X) * 0.5 : L + (i * width) / (a.length - 1));
    const y = (v) => Y - ((v - min) / (max - min)) * height;
    geo = { a, x, y, L, X, W, H, T, Y, width };
    const id = cfg.record ? 'history-fill' : expanded ? 'zoom-fill' : 'base-fill';
    let svg =
      '<svg width="' +
      W +
      '" height="' +
      H +
      '" aria-hidden="true" viewBox="0 0 ' +
      W +
      ' ' +
      H +
      '">' +
      '<defs><linearGradient id="' +
      id +
      '" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#278bff" stop-opacity=".29"/><stop offset="1" stop-color="#278bff" stop-opacity=".012"/></linearGradient></defs>';
    function line(x1, y1, x2, y2, c, extra = '') {
      return '<path d="M' + x1 + ' ' + y1 + 'L' + x2 + ' ' + y2 + '" stroke="' + c + '" ' + extra + '/>';
    }
    const last = a.at(-1).values,
      tags = last
        .map((v, i) => ({ i, v, ty: y(v) }))
        .filter((t) => valid(t.v))
        .sort((a, b) => a.ty - b.ty);
    if (tags.length === 2 && tags[1].ty - tags[0].ty < 25) {
      const m = Math.min(Y - 10, Math.max(T + 10, (tags[0].ty + tags[1].ty) / 2));
      tags[0].ty = m - 12;
      tags[1].ty = m + 12;
    }
    const decimals = instrument ? (step < 1 ? 2 : step % 1 ? 1 : 0) : step >= 0.01 ? 0 : step >= 0.001 ? 1 : 2;
    for (let n = Math.ceil(min / step); n <= Math.floor(max / step); n++) {
      const v = n * step,
        ty = y(v);
      const zero = n === 0 && !instrument;
      const str = instrument ? fmt(v, decimals) : fmt(v * 100, decimals, 0) + ' %';
      svg += line(
        L,
        ty,
        X,
        ty,
        zero ? '#46566f' : '#293749',
        zero ? 'stroke-dasharray="4 4"' : 'stroke-dasharray="2 4"',
      );
      if (zero) svg += '<text x="' + (L + 4) + '" y="' + (ty - 10) + '">0 %</text>';
      else if (!tags.some((t) => Math.abs(t.ty - ty) < 18))
        svg += '<text x="' + (W - 2) + '" y="' + (ty + 4) + '" text-anchor="end">' + str + '</text>';
    }
    const count = Math.max(2, Math.min(a.length, Math.floor(width / (mobile ? 63 : 92)) + 1, 8));
    let prev = -200;
    for (let j = 0; j < count; j++) {
      const k = Math.round((j * (a.length - 1)) / (count - 1)),
        p = a[k];
      const tx = x(k);
      const label =
        mode === '5y' ||
        mode === '3y' ||
        (mode === 'max' && instrument) ||
        (a.at(-1).d.slice(0, 4) !== a[0].d.slice(0, 4) && !p.time)
          ? new Date(p.d)
              .toLocaleDateString('sv-SE', { month: 'short', year: '2-digit', timeZone: 'UTC' })
              .replace('.', '')
          : date(p.d);
      if (
        tx - prev < (mobile ? 41 : 55) ||
        (j > 0 && p.d === a[Math.round(((j - 1) * (a.length - 1)) / (count - 1))].d)
      )
        continue;
      if (j > 0 && j < count - 1 && X - tx > 52)
        svg += line(tx, T, tx, Y, '#26344880', 'stroke-dasharray="2 5"');
      svg +=
        '<text x="' +
        (j === 0 ? 0 : tx) +
        '" y="' +
        (H - 6) +
        '" text-anchor="' +
        (j === 0 ? 'start' : 'middle') +
        '">' +
        label +
        '</text>';
      prev = tx;
    }
    if (valid(gav)) svg += line(L, y(gav), X, y(gav), '#e7b674', 'stroke-dasharray="5 5"');
    // Keep discontinuities, use straight segments, never invent intermediate prices.
    for (const i of [1, 0]) {
      if (!cfg.series[i]) continue;
      let seg = [];
      function plotSegment() {
        if (!seg.length) return;
        const d = 'M' + seg.map((pt) => pt.join(' ')).join('L');
        if (!i && !cfg.paired)
          svg +=
            '<path d="' + d + 'L' + seg.at(-1)[0] + ' ' + Y + 'H' + seg[0][0] + 'Z" fill="url(#' + id + ')"/>';
        if (seg.length === 1)
          svg += '<circle cx="' + seg[0][0] + '" cy="' + seg[0][1] + '" r="3" fill="' + colors[i] + '"/>';
        else
          svg +=
            '<path d="' +
            d +
            '" stroke="' +
            colors[i] +
            '" stroke-width="' +
            (cfg.paired ? 2.3 : i ? 1.9 : instrument ? 1.85 : 2.65) +
            '" stroke-linecap="round" stroke-linejoin="round" fill="none" ' +
            (cfg.paired ? (i ? 'stroke-dasharray="8 4"' : 'stroke-dasharray="3 3"') : i ? 'stroke-dasharray="5 5"' : '') +
            '/>';
        seg = [];
      }
      a.forEach((p, k) => {
        if (valid(p.values[i])) seg.push([x(k).toFixed(2), y(p.values[i]).toFixed(2)]);
        else plotSegment();
      });
      plotSegment();
    }
    for (const t of tags) {
      const px = x(a.length - 1),
        py = y(t.v),
        color = colors[t.i];
      svg +=
        '<circle cx="' +
        px +
        '" cy="' +
        py +
        '" r="8" fill="' +
        color +
        '" opacity=".14"/><circle cx="' +
        px +
        '" cy="' +
        py +
        '" r="3.8" fill="' +
        color +
        '" stroke="#0f1826" stroke-width="1.5"/>';
      const label = vtext(t.v, false).replace(/\s/g, '');
      const left = X + (mobile ? 5 : 7),
        tw = W - left;
      svg +=
        '<rect x="' +
        left +
        '" y="' +
        (t.ty - 10.5) +
        '" width="' +
        tw +
        '" height="21" rx="5" fill="' +
        color +
        '" fill-opacity=".16"/><text class="edge" x="' +
        (left + tw / 2) +
        '" y="' +
        (t.ty + 4) +
        '" style="fill:' +
        color +
        '" text-anchor="middle" ' +
        (label.length > 7 ? 'textLength="' + (tw - 5) + '" lengthAdjust="spacingAndGlyphs"' : '') +
        '>' +
        label +
        '</text>';
    }
    art.innerHTML = svg + '</svg>';
    plot.querySelectorAll('.fill-marker').forEach((el) => el.remove());
    const marks = [];
    for (const t of inRange) {
      let k = a.findIndex((p) => p.d === t.date);
      if (k < 0) continue;
      if (a[k].time && valid(t.ts)) {
        if (t.ts < a[0].ms || t.ts > a.at(-1).ms + 1799999) continue;
        while (k + 1 < a.length && a[k + 1].ms <= t.ts) k++;
      }
      const px = x(k),
        py = y(t.price);
      const nearby = marks.find((m) => Math.abs(px - m.x) < 38 && Math.abs(py - m.y) < 36);
      if (nearby) nearby.trades.push(t);
      else marks.push({ x: px, y: py, trades: [t] });
    }
    for (const m of marks) {
      const t = m.trades[0],
        buy = t.side === 'buy';
      const b = document.createElement('button');
      b.className = 'fill-marker ' + (buy ? 'buy' : 'sell');
      b.innerHTML = '<span>' + (m.trades.length > 1 ? m.trades.length : buy ? 'K' : 'S') + '</span>';
      b.setAttribute(
        'aria-label',
        m.trades.length > 1
          ? m.trades.length + ' affärer'
          : (buy ? 'Köp ' : 'Sälj ') + date(t.date) + ' ' + fmt(t.price),
      );
      b.style.left = (100 * m.x) / W + '%';
      b.style.top = (100 * m.y) / H + '%';
      b.onclick = () => cfg.onTrade(m.trades);
      plot.appendChild(b);
    }
    hit.setAttribute('aria-valuemax', a.length);
    if (cursor >= 0) inspect(Math.min(cursor, a.length - 1));
    else setAria(a.length - 1);
    if (frame) {
      handles[0].value = lo;
      handles[1].value = hi;
      frame.style.setProperty('--first', (100 * lo) / (all.length - 1 || 1) + '%');
      frame.style.setProperty('--last', (100 * hi) / (all.length - 1 || 1) + '%');
      root.querySelector('.bounds').textContent = date(a[0].d, true) + ' – ' + date(a.at(-1).d, true);
    }
  }
  function setAria(i) {
    const p = geo.a[i];
    hit.setAttribute('aria-valuenow', i + 1);
    hit.setAttribute(
      'aria-valuetext',
      titleOf(p, i + lo) + ' ' + cfg.series.map((s, k) => s.name + ' ' + vtext(p.values[k])).join(', '),
    );
  }
  function inspect(i) {
    if (!geo || i < 0 || i >= geo.a.length) return;
    const { W, T, Y, a, x, y } = geo;
    cursor = i;
    const p = a[i],
      px = x(i);
    marker.style.cssText = 'height:' + (Y - T) + 'px;top:' + T + 'px;left:' + (100 * px) / W + '%';
    marker.innerHTML = p.values
      .map((val, k) =>
        valid(val) ? '<i style="top:' + (y(val) - T) + 'px;background:' + colors[k] + '"></i>' : '',
      )
      .join('');
    tip.innerHTML =
      '<b>' +
      esc(titleOf(p, i + lo)) +
      '</b>' +
      cfg.series
        .map(
          (s, k) =>
            '<div><span>' +
            esc(s.name) +
            '</span><strong style="color:' +
            colors[k] +
            '">' +
            vtext(p.values[k]) +
            '</strong></div>',
        )
        .join('');
    marker.hidden = false;
    tip.hidden = !!cfg.record;
    const tw = tip.offsetWidth;
    tip.style.left = 'min(' + Math.max(0, Math.min(W - tw, px > W * 0.52 ? px - tw - 14 : px + 14)) + 'px, max(0px, 100% - ' + tw + 'px))';
    tip.style.top =
      (W < 410 && p.values.some((v) => valid(v) && y(v) < Y * 0.45) ? Y - tip.offsetHeight - 3 : 1) + 'px';
    setAria(i);
    if (cfg.record) cfg.record(i + lo);
  }
  function point(e) {
    if (!geo) return;
    const delta = e.clientX - plot.getBoundingClientRect().left - geo.L;
    const idx = Math.round(Math.max(0, Math.min(1, delta / geo.width)) * (geo.a.length - 1));
    if (idx !== cursor) inspect(idx);
  }
  let touch = null;
  hit.onpointerdown = (e) => {
    touch = e.pointerId;
    hit.setPointerCapture(e.pointerId);
    pinned = !!cfg.record || e.pointerType !== 'mouse';
    point(e);
  };
  hit.onpointermove = (e) => {
    if ((e.pointerType === 'mouse' && !pinned) || e.pointerId === touch) point(e);
  };
  hit.onpointerup = () => {
    touch = null;
  };
  hit.onpointercancel = () => {
    touch = null;
    unpin();
  };
  hit.onpointerleave = () => {
    if (!pinned) hide();
  };
  hit.onblur = unpin;
  hit.onkeydown = (e) => {
    const n = geo?.a.length;
    if (!n) return;
    let v = cursor < 0 ? n - 1 : cursor;
    if (e.key === 'Escape') {
      unpin();
      return;
    }
    const k = { ArrowRight: v + 1, ArrowUp: v + 1, ArrowLeft: v - 1, ArrowDown: v - 1, Home: 0, End: n - 1 }[
      e.key
    ];
    if (k == null) return;
    e.preventDefault();
    pinned = true;
    inspect(Math.max(0, Math.min(n - 1, k)));
  };
  const away = (e) => {
    if (!hit.contains(e.target)) unpin();
  };
  document.addEventListener('pointerdown', away);
  ranges.forEach((b) => (b.onclick = () => choose(b.dataset.range)));
  if (frame) {
    handles[0].oninput = () => {
      lo = Math.max(0, Math.min(+handles[0].value, hi - 1));
      unpin();
      draw();
    };
    handles[1].oninput = () => {
      hi = Math.min(all.length - 1, Math.max(+handles[1].value, lo + 1));
      unpin();
      draw();
    };
    root.querySelector('[data-reset]').onclick = () => choose(mode);
    let pan = null;
    frame.onpointerdown = (e) => {
      if (e.target.tagName === 'INPUT') return;
      pan = [e.clientX, lo, hi];
      frame.setPointerCapture(e.pointerId);
    };
    frame.onpointermove = (e) => {
      if (!pan) return;
      const n = Math.round(((e.clientX - pan[0]) * (all.length - 1)) / frame.clientWidth);
      const d = Math.min(all.length - 1 - pan[2], Math.max(-pan[1], n));
      if (lo !== pan[1] + d) {
        lo = pan[1] + d;
        hi = pan[2] + d;
        draw();
      }
    };
    frame.onpointercancel = frame.onpointerup = () => {
      pan = null;
    };
  }
  choose(mode);
  const observer = new ResizeObserver(() => draw());
  observer.observe(plot);
  return {
    state,
    inspect: (i) => {
      pinned = true;
      inspect(i);
    },
    rows: () => all.slice(lo, hi + 1),
    reset: choose,
    destroy() {
      observer.disconnect();
      document.removeEventListener('pointerdown', away);
    },
  };
}
