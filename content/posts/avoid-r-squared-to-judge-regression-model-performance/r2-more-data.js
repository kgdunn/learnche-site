// More experiments do not raise R². The points come from one line, y = 3 + 0.4x, with the same
// noise throughout; the slider sets how many of them the model has seen. R² and the standard error
// settle at their values, and the prediction band keeps its width. The confidence interval for the
// slope is what narrows. Until the reader touches the slider, the experiments arrive by themselves.

import { fit, frame, normal, redrawOn, seeded } from "/site-assets/js/plot.js";

const TRUE = { intercept: 3, slope: 0.4, noise: 2 }, MOST = 300, RANGE = { x: [0, 20], y: [-4, 18] };
const SLOPES = [-0.4, 1.2];  // the range of the strip that shows the slope's interval
const uniform = seeded(7);
const X = Array.from({ length: MOST }, () => 20 * uniform());
const Y = X.map((v) => TRUE.intercept + TRUE.slope * v + TRUE.noise * normal(uniform));
const count = (position) => Math.round(6 * (MOST / 6) ** (position / 100));  // slider 0 to 100: 6 to 300 points
const along = (slope) => `${(100 * (Math.min(SLOPES[1], Math.max(SLOPES[0], slope)) - SLOPES[0])) / (SLOPES[1] - SLOPES[0])}%`;

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Scatter plot with the fitted line, its confidence band, and the prediction band"></canvas>
    <div class="controls">
      <label for="r2-count">Experiments</label>
      <input id="r2-count" type="range" min="0" max="100" step="1" value="${still ? 100 : 0}" data-hint="Adds experiments from the same process. Watch which numbers settle, and which interval narrows.">
      <output for="r2-count"></output>
    </div>
    <div class="readout" aria-live="off">
      <span>R² = <b class="r2"></b></span><span>Standard error = <b class="se"></b></span>
      <span>Slope, 95% confidence interval: <b class="slope" style="white-space: nowrap"></b></span>
    </div>
    <div class="interval" aria-hidden="true"><i></i><b style="left: ${along(TRUE.slope)}"></b><span style="left: ${along(TRUE.slope)}">true slope ${TRUE.slope}</span></div>`;
  const canvas = box.querySelector("canvas"), slider = box.querySelector("input"), find = (selector) => box.querySelector(selector);
  let frameId = 0, touched = false, began = 0;

  function draw() {
    const n = count(Number(slider.value)), m = fit(X.slice(0, n), Y.slice(0, n));
    const f = frame(canvas, { ...RANGE, xTicks: [0, 5, 10, 15, 20], yTicks: [0, 5, 10, 15], xLabel: "x", yLabel: "y" });
    const grid = Array.from({ length: 41 }, (_, i) => i / 2);
    const band = (half) => [...grid.map((v) => [v, m.at(v) + half(v)]), ...[...grid].reverse().map((v) => [v, m.at(v) - half(v)])];
    for (const sign of [-1, 1]) f.line(grid.map((v) => [v, m.at(v) + sign * m.prediction(v)]), f.c.muted, 1, [5, 4]);
    f.area(band(m.confidence), f.c.soft);
    for (let i = 0; i < n; i += 1) f.dot(X[i], Y[i], f.c.muted, n > 80 ? 2 : 3);
    f.line(RANGE.x.map((v) => [v, TRUE.intercept + TRUE.slope * v]), f.c.ochre, 1.5, [2, 3]);
    f.line(RANGE.x.map((v) => [v, m.at(v)]), f.c.accent);

    const [low, high] = m.slopeInterval;
    find("output").textContent = n;
    find(".r2").textContent = m.r2.toFixed(2);
    find(".se").textContent = m.se.toFixed(2);
    find(".slope").textContent = `[${low.toFixed(2)}; ${high.toFixed(2)}]`;
    Object.assign(find(".interval i").style, { left: along(low), right: `calc(100% - ${along(high)})` });
  }

  function arrive(now) {  // from 6 to 300 experiments in 9 s, a pause, and again
    const seconds = ((now - began) / 1000) % 12;
    slider.value = Math.min(100, (100 * seconds) / 9);
    draw();
    frameId = requestAnimationFrame(arrive);
  }
  const stop = () => { cancelAnimationFrame(frameId); frameId = 0; };
  slider.addEventListener("input", () => {
    touched = true;
    find(".readout").ariaLive = "polite";  // quiet while the experiments arrive by themselves
    stop();
    draw();
  });
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !touched && !still) { began = performance.now(); frameId = requestAnimationFrame(arrive); } },
    stop,
  };
}
