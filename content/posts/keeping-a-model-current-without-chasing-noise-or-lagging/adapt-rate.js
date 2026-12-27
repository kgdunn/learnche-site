// "Not too fast, not too slow", in one variable. A level drifts slowly, and each measurement of it
// adds noise. The model here is only a running average that forgets: each new measurement moves
// it a fraction of the way there, and that fraction is the adaptation rate. The reader turns the
// rate while the data stream past. Too slow and the model lags the drift; too fast and it chases
// the noise; the small chart below shows the prediction error at every rate, lowest in between.
// Until the reader touches the slider, the rate sweeps by itself.

import { frame, normal, redrawOn, seeded, sum } from "/site-assets/js/plot.js";

const LENGTH = 3000, WINDOW = 260, SLOWEST = 0.003;
const uniform = seeded(3);
let walk = 0;
const steps = Array.from({ length: LENGTH }, () => (walk += 0.07 * normal(uniform)));
// A slow wave and a random walk, made to end where it began, so the stream can go round for ever.
const LEVEL = steps.map((value, t) => 4 * Math.sin((2 * Math.PI * t) / 750) + value - (walk * t) / LENGTH);
const MEASURED = LEVEL.map((level) => level + normal(uniform));
const rateAt = (position) => SLOWEST * (1 / SLOWEST) ** (position / 100);  // slider 0 to 100: rate 0.003 to 1

// The model's prediction of each measurement, made just before that measurement arrives.
function predictions(rate) {
  let model = MEASURED[0], predicted = [];
  for (let lap = 0; lap < 2; lap += 1) {  // twice round, so that the start has a history too
    predicted = MEASURED.map((measured) => { const before = model; model += rate * (measured - model); return before; });
  }
  return predicted;
}
const errorOf = (predicted) => Math.sqrt(sum(predicted.map((value, t) => (MEASURED[t] - value) ** 2)) / LENGTH);
const CURVE = Array.from({ length: 51 }, (_, i) => [2 * i, errorOf(predictions(rateAt(2 * i)))]);
const BEST = CURVE.reduce((a, b) => (b[1] < a[1] ? b : a));

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="A stream of noisy measurements of a slowly drifting level, with the model's prediction"></canvas>
    <canvas class="mini" role="img" aria-label="Prediction error against adaptation rate: high at both ends, lowest in between"></canvas>
    <div class="controls">
      <label for="adapt-rate">Adaptation rate</label>
      <input id="adapt-rate" type="range" min="0" max="100" step="1" value="${BEST[0]}" data-hint="How fast the model follows new data: to the left it lags the drift, to the right it chases the noise.">
      <output for="adapt-rate"></output>
    </div>
    <div class="readout" aria-live="off"><span>Prediction error = <b class="error"></b></span><span>Lowest possible = <b>${BEST[1].toFixed(2)}</b></span></div>`;
  const [canvas, mini] = box.querySelectorAll("canvas"), slider = box.querySelector("input");
  let frameId = 0, touched = false, now = WINDOW, last = 0, sweep = 0;

  function draw() {
    const position = Number(slider.value), predicted = predictions(rateAt(position));
    const ratio = rateAt(position) / rateAt(BEST[0]);
    box.querySelector("output").textContent = ratio < 1 / 3 ? "too slow: it lags the drift" : ratio > 3 ? "too fast: it chases the noise" : "about right";
    box.querySelector(".error").textContent = errorOf(predicted).toFixed(2);

    const f = frame(canvas, { x: [0, WINDOW], y: [-9, 11], yTicks: [-5, 0, 5, 10], xLabel: "time", yLabel: "measured, and predicted" });
    const at = (offset) => (Math.floor(now) - WINDOW + offset + LENGTH) % LENGTH, span = Array.from({ length: WINDOW }, (_, i) => i);
    span.forEach((i) => f.dot(i, MEASURED[at(i)], f.c.muted, 1.8));
    f.line(span.map((i) => [i, LEVEL[at(i)]]), f.c.ochre, 1.5, [2, 3]);
    f.line(span.map((i) => [i, predicted[at(i)]]), f.c.accent, 2);

    const g = frame(mini, { x: [-2, 102], y: [0.8, 3.3], xTicks: [[0, "slow"], [100, "fast"]] });
    g.text(100, 3.3, "prediction error at each rate", g.c.muted, "right", [0, 12]);
    g.line(CURVE, g.c.muted, 1.5);
    g.dot(BEST[0], BEST[1], g.c.muted, 3);
    g.dot(position, errorOf(predicted), g.c.accent, 6);
  }

  function run(time) {  // 30 measurements a second; the rate goes from slow to fast and back in 20 s
    const elapsed = Math.min(0.05, (time - last) / 1000 || 0);
    last = time;
    now = (now + 30 * elapsed) % LENGTH;
    if (!touched) { sweep += elapsed; slider.value = 50 - 46 * Math.cos((2 * Math.PI * sweep) / 20 + Math.acos((50 - BEST[0]) / 46)); }
    draw();
    frameId = requestAnimationFrame(run);
  }
  slider.addEventListener("input", () => {
    touched = true;
    box.querySelector(".readout").ariaLive = "polite";  // quiet while the rate sweeps by itself
    draw();
  });
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !still) { last = performance.now(); frameId = requestAnimationFrame(run); } },
    stop() { cancelAnimationFrame(frameId); frameId = 0; },
  };
}
