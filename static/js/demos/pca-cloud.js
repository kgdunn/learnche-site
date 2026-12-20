// The home page's moving picture: a cloud of correlated data that slowly turns and stretches,
// with its principal components recomputed every frame. The long axis (PC1) and the 95 %
// ellipse follow the data, which is what a PCA model does.

const N = 150;

// Small seeded generator, so the cloud is the same on every visit.
function normals(seed, n) {
  let s = seed;
  const uniform = () => ((s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296);
  return Array.from({ length: n }, () => {
    const r = Math.sqrt(-2 * Math.log(uniform() + 1e-12));
    const a = 2 * Math.PI * uniform();
    return [r * Math.cos(a), r * Math.sin(a), uniform() * 2 * Math.PI];
  });
}

// Eigen-decomposition of the 2 x 2 covariance matrix [[a, b], [b, c]], in closed form.
function pca(points) {
  const mx = points.reduce((s, p) => s + p[0], 0) / points.length;
  const my = points.reduce((s, p) => s + p[1], 0) / points.length;
  let a = 0, b = 0, c = 0;
  for (const [x, y] of points) { a += (x - mx) ** 2; b += (x - mx) * (y - my); c += (y - my) ** 2; }
  [a, b, c] = [a, b, c].map((v) => v / (points.length - 1));
  const half = Math.hypot((a - c) / 2, b);
  const l1 = (a + c) / 2 + half, l2 = (a + c) / 2 - half;
  const angle = Math.atan2(l1 - a, b);  // direction of the first eigenvector
  return { mx, my, l1, l2, angle };
}

export default function (canvas, { still }) {
  const ctx = canvas.getContext("2d");
  const z = normals(7, N);
  let frame = 0, t = 0, last = 0;

  function draw(now = 0) {
    t += Math.min(50, now - last || 16) / 1000;
    last = now;
    const css = getComputedStyle(document.documentElement);
    const [fg, accent, ochre] = ["--muted", "--accent", "--ochre"].map((v) => css.getPropertyValue(v).trim());
    const ratio = devicePixelRatio || 1;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * ratio)) { canvas.width = w * ratio; canvas.height = h * ratio; }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // Rotate and stretch the standard normal cloud: x = R(theta) * diag(s1, s2) * z, plus a wobble.
    const theta = 0.5 + 0.35 * Math.sin(t * 0.15), s1 = 1 + 0.25 * Math.sin(t * 0.23), s2 = 0.32;
    const unit = Math.min(w, h) / 6.5;
    const pts = z.map(([u, v, phase]) => {
      const x = s1 * u + 0.05 * Math.sin(t + phase), y = s2 * v + 0.05 * Math.cos(t * 1.3 + phase);
      return [w / 2 + unit * (x * Math.cos(theta) - y * Math.sin(theta)),
              h / 2 - unit * (x * Math.sin(theta) + y * Math.cos(theta))];
    });
    const m = pca(pts);
    const r1 = 2.45 * Math.sqrt(m.l1), r2 = 2.45 * Math.sqrt(m.l2);  // 95 % ellipse: chi-square(2) = 6.0

    ctx.lineWidth = 1.5;
    ctx.strokeStyle = accent;
    ctx.globalAlpha = 0.35;
    ctx.beginPath();
    ctx.ellipse(m.mx, m.my, r1, r2, m.angle, 0, 2 * Math.PI);
    ctx.stroke();
    ctx.globalAlpha = 1;
    for (const [x, y] of pts) {
      ctx.beginPath();
      ctx.arc(x, y, 2.6, 0, 2 * Math.PI);
      ctx.fillStyle = fg;
      ctx.fill();
    }
    const axis = (length, angle, colour) => {
      ctx.beginPath();
      ctx.moveTo(m.mx - length * Math.cos(angle), m.my - length * Math.sin(angle));
      ctx.lineTo(m.mx + length * Math.cos(angle), m.my + length * Math.sin(angle));
      ctx.strokeStyle = colour;
      ctx.lineWidth = 2.5;
      ctx.stroke();
    };
    axis(r1 * 1.15, m.angle, accent);
    axis(r2 * 1.4, m.angle + Math.PI / 2, ochre);
    if (frame) frame = requestAnimationFrame(draw);
  }

  draw();
  return {
    start() { if (!frame && !still) { last = performance.now(); frame = requestAnimationFrame(draw); } },
    stop() { cancelAnimationFrame(frame); frame = 0; },
  };
}
