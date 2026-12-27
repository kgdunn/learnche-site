// Walking the null space of the book's cheddar-cheese model. The plot is the model's score space:
// each dot is a cheese, and each line joins the scores that predict one taste. The reader moves
// the handle: along the ochre line the three inputs change and the predicted taste stays at 20.9;
// across it, the taste changes. Until the reader takes it, the handle walks the line by itself.
//
// The numbers are the model of the book's section on model inversion: PLS, two components, fitted
// to cheeses 5 to 30 of https://openmv.net/file/cheddar-cheese.csv with process-improve.
// Inputs = BASE + PER_SCORE x scores; taste = TASTE.base + TASTE.perScore . scores.

import { clamp, drag, frame, redrawOn, scales } from "/site-assets/js/plot.js";

const SCORES = [[-2.297, -0.422], [-0.106, -0.203], [0.791, -0.314], [1.693, 0.079], [-1.492, -0.173], [-0.534, 0.137],
  [0.667, 0.192], [2.218, 0.563], [-2.554, -0.438], [-0.866, -0.054], [0.87, 0.581], [2.337, -0.019], [-1.824, -0.317],
  [-0.415, 0.22], [0.171, -0.462], [1.914, -1.131], [-1.716, -0.92], [-0.672, -0.06], [0.885, -1.071], [2.619, -0.92],
  [-1.123, 0.498], [-0.4, 1.502], [1.585, 0.891], [-1.199, 0.384], [-0.315, 0.211], [-0.238, 1.245]];
const INPUTS = [  // name, value at the model's centre, change for one unit of each score, range in the 26 cheeses
  { name: "Acetic acid", base: 5.5428, perScore: [0.3177, 0.4765], range: [4.477, 6.458] },
  { name: "Hydrogen sulfide", base: 6.0439, perScore: [1.3128, -1.231], range: [2.996, 10.199] },
  { name: "Lactic acid", base: 1.4415, perScore: [0.1726, -0.0114], range: [0.99, 2.0] },
];
const TASTE = { base: 23.6888, perScore: [8.9543, -4.2977] }, TARGET = 20.9;
const DESIGN = [-0.2531, 0.1215], ALONG = [0.4327, 0.9015], ACROSS = [0.9015, -0.4327];  // unit steps from the design
const RANGE = { x: [-3.2, 3.2], y: [-2.2, 2.2] }, dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const tasteAt = (scores) => TASTE.base + dot(TASTE.perScore, scores);

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Score plot of the cheeses, with lines of equal predicted taste and a handle on the line for a taste of 20.9"></canvas>
    <div class="controls">
      <label for="null-along">Along the line</label>
      <input id="null-along" type="range" min="-2" max="2" step="0.05" value="0" data-hint="Along the line the three inputs change together, and the predicted taste stays the same.">
      <label for="null-across">Across it</label>
      <input id="null-across" type="range" min="-1.5" max="1.5" step="0.05" value="0" data-hint="Across the line the predicted taste changes.">
    </div>
    <div class="gauges" aria-live="off">
      ${INPUTS.map(({ name }) => `<span>${name}</span><div class="track"><i></i></div><b></b>`).join("")}
      <span>Predicted taste</span><span></span><b class="taste"></b>
    </div>`;
  const canvas = box.querySelector("canvas"), [along, across] = box.querySelectorAll("input");
  const values = box.querySelectorAll(".gauges b"), knobs = box.querySelectorAll(".track i");
  let frameId = 0, touched = false, began = 0;
  const handle = () => [0, 1].map((k) => DESIGN[k] + along.value * ALONG[k] + across.value * ACROSS[k]);

  function draw() {
    const scores = handle(), f = frame(canvas, { ...RANGE, xTicks: [-2, 0, 2], yTicks: [-2, 0, 2], xLabel: "first score", yLabel: "second score" });
    f.ctx.save();
    f.ctx.beginPath(); f.ctx.rect(f.px(RANGE.x[0]), f.py(RANGE.y[1]), f.px(RANGE.x[1]) - f.px(RANGE.x[0]), f.py(RANGE.y[0]) - f.py(RANGE.y[1]));
    f.ctx.clip();
    for (const taste of [0, 10, 30, 40, 50, TARGET]) {  // a line of equal taste: one point on it, then both ways along
      const foot = TASTE.perScore.map((g) => ((taste - TASTE.base) * g) / dot(TASTE.perScore, TASTE.perScore));
      const ends = [-6, 6].map((far) => [foot[0] + far * ALONG[0], foot[1] + far * ALONG[1]]);
      f.line(ends, taste === TARGET ? f.c.ochre : f.c.line, taste === TARGET ? 2.5 : 1);
      const at = (t1) => [t1, foot[1] + ((t1 - foot[0]) / ALONG[0]) * ALONG[1]];  // the point of the line at this first score
      const top = foot[0] + ((1.9 - foot[1]) / ALONG[1]) * ALONG[0];
      // The label sits at the top of the line, or at a side where the top is off the plot or under the axis label.
      f.text(...at(top < -1.3 ? -3 : top > 2.9 ? 2.75 : top), taste, taste === TARGET ? f.c.ochre : f.c.muted, "left", [5, 4]);
    }
    f.ctx.restore();
    SCORES.forEach(([t1, t2]) => f.dot(t1, t2, f.c.muted, 3));
    f.ring(...scores, f.c.accent, 8);

    INPUTS.forEach(({ base, perScore, range }, i) => {
      const value = base + dot(perScore, scores);
      values[i].textContent = value.toFixed(2);
      knobs[i].style.left = `${100 * clamp((value - range[0]) / (range[1] - range[0]), 0, 1)}%`;
    });
    box.querySelector(".taste").textContent = tasteAt(scores).toFixed(1);
  }

  function touch() {
    touched = true;
    cancelAnimationFrame(frameId); frameId = 0;
    box.querySelector(".gauges").ariaLive = "polite";  // quiet while the handle walks by itself
  }
  function walk(now) {  // along the line and back, every 8 s; the taste does not move
    along.value = 1.5 * Math.sin((2 * Math.PI * (now - began)) / 8000);
    draw();
    frameId = requestAnimationFrame(walk);
  }
  drag(canvas, {
    grab(px, py) {
      const s = scales(canvas, RANGE), [t1, t2] = handle();
      return Math.hypot(s.px(t1) - px, s.py(t2) - py) < 30 ? s : null;
    },
    move(s, px, py) {
      const from = [s.ix(px) - DESIGN[0], s.iy(py) - DESIGN[1]];
      touch();
      along.value = dot(from, ALONG); across.value = dot(from, ACROSS);
      draw();
    },
  });
  for (const slider of [along, across]) slider.addEventListener("input", () => { touch(); draw(); });
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !touched && !still) { began = performance.now(); frameId = requestAnimationFrame(walk); } },
    stop() { cancelAnimationFrame(frameId); frameId = 0; },
  };
}
