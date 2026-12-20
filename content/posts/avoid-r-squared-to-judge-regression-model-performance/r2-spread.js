// R² measures the spread of x as much as the fit. The same 24 points scatter about the same line,
// y = 3 + 0.4x, with the same noise (standard deviation 1); the slider sets only how far apart the
// x values lie. R² climbs towards 1 while the standard error, the typical prediction error, does not move.
// Until the reader touches the slider it sweeps by itself, slowly, whenever it is on screen.

const N = 24, CENTRE = 10, X = [-12, 32], Y = [-5, 19];

function seeded(seed) {
  let s = seed;
  return () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
}

// Positions in [-1, 1], centred, and noise with mean 0 and standard deviation exactly 1. The noise
// is made uncorrelated with the positions, so the fitted line is the true line at every spread.
const uniform = seeded(11);
const sum = (values) => values.reduce((a, b) => a + b, 0);
let positions = Array.from({ length: N }, (_, i) => -1 + (2 * (i + uniform())) / N);
positions = positions.map((u) => u - sum(positions) / N);
let noise = Array.from({ length: N }, () => Math.sqrt(-2 * Math.log(uniform() + 1e-12)) * Math.cos(2 * Math.PI * uniform()));
noise = noise.map((e) => e - sum(noise) / N);
const along = sum(noise.map((e, i) => e * positions[i])) / sum(positions.map((u) => u * u));
noise = noise.map((e, i) => e - along * positions[i]);
const sd = Math.sqrt(sum(noise.map((e) => e * e)) / (N - 1));
noise = noise.map((e) => e / sd);

function fit(spread) {
  const x = positions.map((u) => CENTRE + spread * u);
  const y = x.map((xi, i) => 3 + 0.4 * xi + noise[i]);
  const mx = x.reduce((a, b) => a + b) / N, my = y.reduce((a, b) => a + b) / N;
  const sxx = x.reduce((a, xi) => a + (xi - mx) ** 2, 0);
  const slope = x.reduce((a, xi, i) => a + (xi - mx) * (y[i] - my), 0) / sxx;
  const intercept = my - slope * mx;
  const rss = y.reduce((a, yi, i) => a + (yi - intercept - slope * x[i]) ** 2, 0);
  const tss = y.reduce((a, yi) => a + (yi - my) ** 2, 0);
  return { x, y, slope, intercept, r2: 1 - rss / tss, se: Math.sqrt(rss / (N - 2)) };
}

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Scatter plot of the data with the fitted line and a band of two standard errors"></canvas>
    <div class="controls">
      <label for="r2-spread">Range of x in the data</label>
      <input id="r2-spread" type="range" min="0.5" max="20" step="0.1" value="10">
      <output for="r2-spread"></output>
    </div>
    <div class="readout" aria-live="off"><span>R² = <b class="r2"></b></span><span>Standard error = <b class="se"></b></span></div>`;
  const canvas = box.querySelector("canvas"), slider = box.querySelector("input"), ctx = canvas.getContext("2d");
  const [range, r2Text, seText] = ["output", ".r2", ".se"].map((s) => box.querySelector(s));
  let frame = 0, touched = false, t = 3, last = 0;  // the sweep starts from the middle, where the slider is

  function draw() {
    const spread = Number(slider.value), m = fit(spread);
    range.textContent = `${(CENTRE - spread).toFixed(1)} to ${(CENTRE + spread).toFixed(1)}`;
    r2Text.textContent = m.r2.toFixed(2);
    seText.textContent = m.se.toFixed(2);

    const css = getComputedStyle(document.documentElement);
    const [fg, muted, accent, soft, line] = ["--fg", "--muted", "--accent", "--accent-soft", "--line"].map((v) =>
      css.getPropertyValue(v).trim());
    const ratio = devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * ratio)) { canvas.width = w * ratio; canvas.height = h * ratio; }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const pad = { left: 34, right: 10, top: 10, bottom: 26 };
    const px = (x) => pad.left + ((x - X[0]) / (X[1] - X[0])) * (w - pad.left - pad.right);
    const py = (y) => h - pad.bottom - ((y - Y[0]) / (Y[1] - Y[0])) * (h - pad.top - pad.bottom);

    ctx.font = "12px system-ui, sans-serif";
    ctx.fillStyle = muted;
    ctx.strokeStyle = line;
    ctx.lineWidth = 1;
    for (const x of [-10, 0, 10, 20, 30]) {
      ctx.beginPath(); ctx.moveTo(px(x), py(Y[0])); ctx.lineTo(px(x), py(Y[1])); ctx.stroke();
      ctx.textAlign = "center"; ctx.fillText(x, px(x), h - 8);
    }
    for (const y of [0, 5, 10, 15]) {
      ctx.beginPath(); ctx.moveTo(px(X[0]), py(y)); ctx.lineTo(px(X[1]), py(y)); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(y, pad.left - 6, py(y) + 4);
    }

    // The fitted line, with the band of two standard errors where most new points will fall.
    const ends = X.map((x) => m.intercept + m.slope * x);
    ctx.beginPath();
    ctx.moveTo(px(X[0]), py(ends[0] + 2 * m.se)); ctx.lineTo(px(X[1]), py(ends[1] + 2 * m.se));
    ctx.lineTo(px(X[1]), py(ends[1] - 2 * m.se)); ctx.lineTo(px(X[0]), py(ends[0] - 2 * m.se));
    ctx.fillStyle = soft; ctx.fill();
    ctx.beginPath(); ctx.moveTo(px(X[0]), py(ends[0])); ctx.lineTo(px(X[1]), py(ends[1]));
    ctx.strokeStyle = accent; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = fg;
    m.x.forEach((x, i) => { ctx.beginPath(); ctx.arc(px(x), py(m.y[i]), 3.2, 0, 2 * Math.PI); ctx.fill(); });
  }

  function sweep(now) {  // spread from 0.5 to 20 and back, every 12 s
    t += Math.min(50, now - last || 16) / 1000;
    last = now;
    slider.value = (0.5 + 19.5 * (0.5 - 0.5 * Math.cos((2 * Math.PI * t) / 12))).toFixed(1);
    draw();
    frame = requestAnimationFrame(sweep);
  }

  const stop = () => { cancelAnimationFrame(frame); frame = 0; };
  slider.addEventListener("input", () => {
    touched = true;
    box.querySelector(".readout").ariaLive = "polite";  // quiet while it sweeps by itself
    stop();
    draw();
  });
  new ResizeObserver(draw).observe(canvas);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);
  draw();
  return {
    start() { if (!frame && !touched && !still) { last = performance.now(); frame = requestAnimationFrame(sweep); } },
    stop,
  };
}
