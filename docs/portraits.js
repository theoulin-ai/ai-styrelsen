/* Seven deterministic mesh portraits. They encode role identity, never a rating or live activity.
   Rasterize once at high density for reuse on the table and in the transcript. */
const Portraits = (() => {
  const cache = new Map(),
    pi = Math.PI,
    tau = 2 * pi;
  const { sin, cos, pow, sqrt, abs } = Math;
  const schemes = [
    ['#114071', '#20c8cf', '#acfff0'],
    ['#12389b', '#3399ff', '#a6f2ff'],
    ['#4320a7', '#9e74ff', '#e1baff'],
    ['#035648', '#31d7a5', '#c1ffdf'],
    ['#912348', '#ff6f80', '#ffd0a1'],
    ['#963c0d', '#fda645', '#fff1b1'],
    ['#173dbe', '#539fff', '#d9f9ff'],
    ['#205595', '#6aa6be', '#ddf1ff'],
  ];
  function build(id) {
    const c = document.createElement('canvas'),
      s = 252;
    c.width = c.height = s;
    const g = c.getContext('2d'),
      [dark, mid, light] = schemes[id];
    g.translate(126, 126);
    let halo = g.createRadialGradient(0, 0, 45, 0, 0, 121);
    for (const [x, a] of [
      [0, '35'],
      [0.56, '27'],
      [1, '00'],
    ])
      halo.addColorStop(x, mid + a);
    g.fillStyle = halo;
    g.fillRect(-126, -126, 252, 252);
    const ball = g.createRadialGradient(-26, -52, 3, 6, 0, 101);
    ball.addColorStop(0, dark);
    ball.addColorStop(0.8, '#081530');
    ball.addColorStop(1, dark);
    g.beginPath();
    g.arc(0, 0, 94, 0, tau);
    g.fillStyle = ball;
    g.fill();
    g.clip();
    g.globalCompositeOperation = 'lighter';
    function point(u, v) {
      let x, y, z;
      if (id === 0) {
        // concentric radar wave
        let r = 0.74 + 0.25 * cos(v);
        x = r * cos(u);
        y = r * sin(u);
        z = 0.23 * sin(v) + 0.27 * sin(3 * u + v * 0.5);
      } else if (id === 1) {
        // woven lattice
        x = cos(v) * cos(u);
        y = sin(v);
        z = cos(v) * sin(u);
        let a = 1.35 * y;
        [x, z] = [x * cos(a) - z * sin(a), x * sin(a) + z * cos(a)];
      } else if (id === 2) {
        let t = 3 * u + 0.9 * cos(v),
          r = 0.62 + 0.28 * cos(t + v) + 0.1 * sin(v);
        x = r * cos(u);
        y = r * sin(u);
        z = 0.39 * sin(t + v) + 0.35 * cos(v);
      } else if (id === 3 || id === 4) {
        let r = 0.74 + 0.24 * cos(v);
        x = r * cos(u);
        y = r * sin(u);
        z = sin(v) * 0.36 + 0.44 * cos(2 * u + (id === 3 ? 1 : -1) * 0.86 * v);
        if (id === 4) {
          x = -x;
          y += 0.2 * sin(4 * u) * cos(v);
        }
      } else if (id === 5) {
        const sp = (t) => Math.sign(t) * pow(abs(t), 0.64);
        x = sp(cos(u) * cos(v)) * 0.83;
        y = sp(sin(u) * cos(v)) * 0.83;
        z = sp(sin(v)) * 0.83;
      } else {
        let r = 0.73 + 0.26 * cos(v + 2 * u);
        x = r * cos(u);
        y = r * sin(u);
        z = 0.4 * sin(v + 2 * u) + 0.25 * cos(3 * u + v);
      }
      let a = [0.75, 0.28, 0.59, 1.1, 0.81, 0.94, 0.88, 0.4][id],
        b = [-0.56, -0.52, -0.65, -0.66, 0.47, -0.5, -0.4, 0.4][id];
      let h = y * cos(a) - z * sin(a),
        d = y * sin(a) + z * cos(a);
      return [(x * cos(b) - h * sin(b)) * 94, (x * sin(b) + h * cos(b)) * 94, d];
    }
    const grid = id === 5 || id === 1;
    const traces = grid ? 71 : 110;
    for (let i = 0; i < traces; i++) {
      const v = (i / traces) * tau;
      g.beginPath();
      for (let j = 0; j <= 148; j++) {
        let [x, y, z] = point((j / 148) * tau, v);
        if (j === 0) g.moveTo(x, y);
        else g.lineTo(x, y);
        if (j % 3 === 0 && i % 2 === 0) {
          g.globalAlpha = Math.max(0.12, 0.43 + z * 0.37);
          g.fillStyle = light;
          g.fillRect(x, y, 1.55, 1.55);
        }
      }
      g.strokeStyle = i % 8 === 1 ? light : mid;
      g.lineWidth = i % 8 === 1 ? 1.32 : 0.93;
      g.globalAlpha = (i % 8 === 1 ? 0.4 : 0.145) * (1 + 0.37 * cos(v));
      g.stroke();
    }
    for (let i = 0; i < 36; i++) {
      const u = (i / 36) * tau;
      g.beginPath();
      for (let j = 0; j <= 110; j++) {
        const [x, y] = point(u, (j / 110) * tau);
        if (j === 0) g.moveTo(x, y);
        else g.lineTo(x, y);
      }
      g.strokeStyle = light;
      g.lineWidth = 0.9;
      g.globalAlpha = grid ? 0.27 : 0.115;
      g.stroke();
    }
    const rim = g.createRadialGradient(0, 0, 54, 0, 0, 96);
    rim.addColorStop(0, mid + '00');
    rim.addColorStop(0.75, mid + '18');
    rim.addColorStop(1, mid + '65');
    g.globalAlpha = 1;
    g.fillStyle = rim;
    g.fillRect(-96, -96, 192, 192);
    g.strokeStyle = light;
    g.lineWidth = 1.8;
    g.globalAlpha = 0.78;
    g.beginPath();
    g.arc(0, 0, 93, 0, tau);
    g.stroke();
    return c;
  }
  function paint(root) {
    root.querySelectorAll('canvas[data-mesh]').forEach((c) => {
      const id = Number(c.dataset.mesh);
      if (!cache.has(id)) cache.set(id, build(id));
      c.width = c.height = 252;
      c.getContext('2d').drawImage(cache.get(id), 0, 0);
    });
  }
  return { paint };
})();
