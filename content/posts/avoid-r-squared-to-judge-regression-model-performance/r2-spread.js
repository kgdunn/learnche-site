// R² measures the spread of x as much as the fit. The same 24 points scatter about the same line,
// y = 3 + 0.4x, with the same noise (standard deviation 1); the slider sets only how far apart the
// x values lie. R² climbs towards 1 while the standard error, the typical prediction error, does not move.
// Until the reader touches the slider it sweeps by itself, slowly, whenever it is on screen.

import { fit, frame, normal, redrawOn, seeded, sum } from "/site-assets/js/plot.js";

const N = 24, CENTRE = 10, RANGE = { x: [-12, 32], y: [-5, 19] };

// Positions in [-1, 1], centred, and noise with mean 0 and standard deviation exactly 1. The noise
// is made uncorrelated with the positions, so the fitted line is the true line at every spread.
const uniform = seeded(11);
let positions = Array.from({ length: N }, (_, i) => -1 + (2 * (i + uniform())) / N);
positions = positions.map((u) => u - sum(positions) / N);
let noise = Array.from({ length: N }, () => normal(uniform));
noise = noise.map((e) => e - sum(noise) / N);
const along = sum(noise.map((e, i) => e * positions[i])) / sum(positions.map((u) => u * u));
noise = noise.map((e, i) => e - along * positions[i]);
const sd = Math.sqrt(sum(noise.map((e) => e * e)) / (N - 1));
noise = noise.map((e) => e / sd);

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Scatter plot of the data with the fitted line and a band of two standard errors"></canvas>
    <div class="controls">
      <label for="r2-spread">Range of x in the data</label>
      <input id="r2-spread" type="range" min="0.5" max="20" step="0.1" value="10" data-hint="Moves the same 24 points further apart in x. The line and the noise stay as they are.">
      <output for="r2-spread"></output>
    </div>
    <div class="readout" aria-live="off"><span>R² = <b class="r2"></b></span><span>Standard error = <b class="se"></b></span></div>`;
  const canvas = box.querySelector("canvas"), slider = box.querySelector("input");
  const [range, r2Text, seText] = ["output", ".r2", ".se"].map((s) => box.querySelector(s));
  let frameId = 0, touched = false, t = 3, last = 0;  // the sweep starts from the middle, where the slider is

  function draw() {
    const spread = Number(slider.value), x = positions.map((u) => CENTRE + spread * u);
    const y = x.map((v, i) => 3 + 0.4 * v + noise[i]), m = fit(x, y);
    range.textContent = `${(CENTRE - spread).toFixed(1)} to ${(CENTRE + spread).toFixed(1)}`;
    r2Text.textContent = m.r2.toFixed(2);
    seText.textContent = m.se.toFixed(2);

    const f = frame(canvas, { ...RANGE, xTicks: [-10, 0, 10, 20, 30], yTicks: [0, 5, 10, 15] });
    // The fitted line, with the band of two standard errors where most new points will fall.
    const [left, right] = RANGE.x.map((v) => [v, m.at(v)]), up = ([a, b], by) => [a, b + by];
    f.area([up(left, 2 * m.se), up(right, 2 * m.se), up(right, -2 * m.se), up(left, -2 * m.se)], f.c.soft);
    f.line([left, right], f.c.accent);
    x.forEach((v, i) => f.dot(v, y[i], f.c.fg, 3.2));
  }

  function sweep(now) {  // spread from 0.5 to 20 and back, every 12 s
    t += Math.min(50, now - last || 16) / 1000;
    last = now;
    slider.value = (0.5 + 19.5 * (0.5 - 0.5 * Math.cos((2 * Math.PI * t) / 12))).toFixed(1);
    draw();
    frameId = requestAnimationFrame(sweep);
  }

  const stop = () => { cancelAnimationFrame(frameId); frameId = 0; };
  slider.addEventListener("input", () => {
    touched = true;
    box.querySelector(".readout").ariaLive = "polite";  // quiet while it sweeps by itself
    stop();
    draw();
  });
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !touched && !still) { last = performance.now(); frameId = requestAnimationFrame(sweep); } },
    stop,
  };
}
