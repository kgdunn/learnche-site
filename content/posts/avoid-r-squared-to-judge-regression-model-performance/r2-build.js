// What R² is made of, one layer at a time, on data the reader can change: drag a point, or click
// to add one. R² is on show from the first layer, before any line is drawn, because it needs only
// the data. Until the reader touches it, the layers build by themselves whenever it is on screen.

import { clamp, drag, fit, frame, redrawOn, scales } from "/site-assets/js/plot.js";

const X = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5], Y = [8, 7, 8, 9, 8, 10, 7, 4, 11, 5, 6];  // the article's data
const LAYERS = ["Data", "Average", "Line", "Errors", "Interval"], RANGE = { x: [0, 18], y: [0, 14] };
const NOTES = [
  "No line yet, and R² is already known: it needs only the data.",
  "Total variation: each point's distance from the average of y, squared and added up.",
  "The line explains part of it: the distance from the average to the line.",
  "The rest stays in the errors, from the line to each point. Their spread is the standard error.",
  "The band where a new observation is expected, 95% of the time: in the units of y.",
];

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Scatter plot of the data. The layers add the average, the fitted line, the errors and the prediction interval."></canvas>
    <div class="split" aria-hidden="true"><span class="explained"></span><span class="errors"></span></div>
    <div class="controls" role="group" aria-label="Layers">
      ${LAYERS.map((name, i) => `<button type="button" data-layer="${i}">${i + 1}. ${name}</button>`).join("")}
      <button type="button" class="quiet" data-reset>Reset</button>
    </div>
    <div class="readout" aria-live="off">
      <span>R² = <b class="r2"></b></span><span class="line-text"></span><span class="se-text"></span>
    </div>
    <p class="note"></p>`;
  const canvas = box.querySelector("canvas"), find = (selector) => box.querySelector(selector);
  let x = [...X], y = [...Y], layer = still ? 4 : 0, timer = 0, touched = false;

  function draw() {
    const m = fit(x, y), f = frame(canvas, { ...RANGE, xTicks: [0, 5, 10, 15], yTicks: [0, 5, 10], xLabel: "x", yLabel: "y" });
    const ends = RANGE.x, steps = Array.from({ length: 41 }, (_, i) => ends[0] + (i * (ends[1] - ends[0])) / 40);
    if (layer >= 4) f.area([...steps.map((v) => [v, m.at(v) + m.prediction(v)]), ...[...steps].reverse().map((v) => [v, m.at(v) - m.prediction(v)])], f.c.soft);
    if (layer >= 1) f.line([[ends[0], m.my], [ends[1], m.my]], f.c.muted, 1, [5, 4]);
    if (layer >= 2) f.line(ends.map((v) => [v, m.at(v)]), f.c.accent);
    x.forEach((v, i) => {
      // One point's distance from the average, whole at first, then split at the line.
      const shift = (pixels) => f.ix(f.px(v) + pixels);
      if (layer === 1) f.line([[v, m.my], [v, y[i]]], f.c.muted, 2);
      if (layer >= 2) f.line([[shift(-2), m.my], [shift(-2), m.at(v)]], f.c.accent, 3);
      if (layer === 2) f.line([[shift(2), m.at(v)], [shift(2), y[i]]], f.c.muted, 1);
      if (layer >= 3) f.line([[shift(2), m.at(v)], [shift(2), y[i]]], f.c.ochre, 3);
      f.dot(v, y[i]);
    });

    const [explained, errors] = [find(".explained"), find(".errors")];
    find(".split").hidden = layer < 1;
    explained.style.flexGrow = layer >= 2 ? m.regss : m.tss;
    explained.textContent = layer >= 2 ? `Explained ${m.regss.toFixed(1)}` : `Total variation ${m.tss.toFixed(1)}`;
    explained.classList.toggle("total", layer < 2);
    errors.style.flexGrow = m.rss;
    errors.textContent = `Errors ${m.rss.toFixed(1)}`;
    errors.hidden = layer < 2;
    errors.classList.toggle("pending", layer === 2);

    find(".r2").textContent = m.r2.toFixed(3);
    find(".line-text").innerHTML = layer >= 2 ? `Line: y = <b>${m.intercept.toFixed(2)}</b> + <b>${m.slope.toFixed(2)}</b>x` : "";
    find(".se-text").innerHTML = layer >= 3 ? `Standard error = <b>${m.se.toFixed(2)}</b>` : "";
    find(".note").textContent = NOTES[layer];
    box.querySelectorAll("[data-layer]").forEach((button, i) => (button.ariaPressed = i <= layer));
  }

  function touch() {
    touched = true;
    clearInterval(timer);
    find(".readout").ariaLive = "polite";  // quiet while it builds by itself
  }
  const place = (px, py) => { const s = scales(canvas, RANGE); return [clamp(s.ix(px), 0.3, 17.7), clamp(s.iy(py), 0.3, 13.7)]; };
  drag(canvas, {
    grab(px, py) {  // the nearest point, if the pointer is on it
      const s = scales(canvas, RANGE), far = x.map((v, i) => Math.hypot(s.px(v) - px, s.py(y[i]) - py));
      const i = far.indexOf(Math.min(...far));
      return far[i] < 22 ? i : null;
    },
    move(i, px, py) { touch(); [x[i], y[i]] = place(px, py); draw(); },
    tap(px, py) {
      touch();
      if (x.length < 40) { const [a, b] = place(px, py); x.push(a); y.push(b); }
      draw();
    },
  });
  box.querySelector(".controls").addEventListener("click", ({ target }) => {
    if (!target.closest("button")) return;
    touch();
    if (target.dataset.reset !== undefined) [x, y] = [[...X], [...Y]];
    else layer = Number(target.dataset.layer);
    draw();
  });
  redrawOn(canvas, draw);
  draw();
  return {
    start() {  // build again, from the data alone, each time it comes back on screen
      if (touched || still) return;
      layer = 0; draw();
      clearInterval(timer);
      timer = setInterval(() => { layer < 4 ? (layer += 1, draw()) : clearInterval(timer); }, 2400);
    },
    stop: () => clearInterval(timer),
  };
}
