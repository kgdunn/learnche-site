// Match the target colour curve with four dials. The reader picks a candidate compound and moves
// the dials, or lets the model run backwards: the dials glide to settings that bring the curve as
// close to the target as that compound can get. Press again and they glide to other settings,
// while the curve stays where it is. Until the reader takes it, the figure does this by itself.
//
// The curves are the ground truth of the book's case study, without measurement noise: a common
// rise to a plateau, a late drift that belongs to each compound, and a height the dials set.
// figures/doe/colour_case_study.py holds the same numbers.

import { clamp, frame, redrawOn, seeded, sum } from "/site-assets/js/plot.js";

const TIMES = [...Array(10).keys()];
const RISE = TIMES.map((t) => (1 - Math.exp(-t / 2)) / (1 - Math.exp(-4.5)));  // the target: compound A, a fast rise to 1
const TAIL = TIMES.map((t) => Math.max(t - 4, 0) / 5);  // the late drift: 0 until time 4, then up to 1
const NOISE = 0.03;  // standard deviation of one colour measurement
const DIALS = [  // easy to change, then hard to change
  { name: "Concentration", low: 2, high: 8, unit: " µmol/L", decimals: 1, hint: "Raises the whole curve, by the same amount for every candidate." },
  { name: "pH", low: 4, high: 7, unit: "", decimals: 2, hint: "A higher pH lowers the curve. By how much depends on the candidate." },
  { name: "Co-solvent", low: 5, high: 25, unit: "%", decimals: 1, hint: "More co-solvent lowers the curve. By how much depends on the candidate." },
  { name: "Temperature", low: 15, high: 35, unit: " °C", decimals: 1, hint: "Moves the curve a little: up for four of the candidates, down for one." },
];
// For each candidate: its late drift, and how far a dial, moved from its middle to its end, raises the curve.
const CANDIDATES = {
  B: { drift: 0.05, effects: [0.35, -0.10, -0.08, 0.03] },
  C: { drift: 0.20, effects: [0.35, -0.28, -0.20, 0.12] },
  D: { drift: 0.30, effects: [0.35, -0.30, -0.25, 0.14] },
  E: { drift: 0.35, effects: [0.35, -0.08, -0.10, 0.05] },
  F: { drift: -0.10, effects: [0.35, -0.22, -0.15, -0.10] },
};
const BASELINE = [-0.6, 0.5, 0.5, -0.5];  // where the dials start, each from -1 (its low end) to 1 (its high end)
const dot = (a, b) => sum(a.map((value, k) => value * b[k]));
const shape = ({ drift }) => RISE.map((rise, t) => Math.max(rise + drift * TAIL[t], 0));
const height = ({ effects }, dials) => Math.max(1 + dot(effects, dials), 0.05);
// How far a curve is from the target: the root mean square difference once the colour has developed (time 1 onwards).
const gap = (curve) => Math.sqrt(sum(curve.slice(1).map((value, t) => (value - RISE[t + 1]) ** 2)) / 9);
// The height that brings a candidate closest to the target, by least squares, and how close that is.
const bestHeight = (candidate) => dot(shape(candidate).slice(1), RISE.slice(1)) / dot(shape(candidate).slice(1), shape(candidate).slice(1));
const closest = (candidate) => gap(shape(candidate).map((value) => bestHeight(candidate) * value));

export default function (box, { still }) {
  const names = Object.keys(CANDIDATES), uniform = seeded(11);
  box.innerHTML = `
    <div class="controls">
      <span>Candidate</span>
      ${names.map((name) => `<button type="button" aria-pressed="false">${name}</button>`).join("")}
      <button type="button" class="solve">Run the model backwards</button>
    </div>
    <canvas role="img" aria-label="Color depth over time: the target curve, and the curve of the candidate at the settings of the four dials"></canvas>
    <div class="gauges" aria-live="off">
      ${DIALS.map(({ name, hint }, k) => `<label for="dial-${k}">${name}</label><input id="dial-${k}" type="range" min="-1" max="1" step="0.01" data-hint="${hint}"><b></b>`).join("")}
      <span>Gap to target</span><div class="track"><b></b><i></i></div><b class="taste"></b>
    </div>
    <p class="note"></p>`;
  const canvas = box.querySelector("canvas"), sliders = [...box.querySelectorAll("input")], picks = [...box.querySelectorAll("button[aria-pressed]")];
  const values = box.querySelectorAll(".gauges > b"), knob = box.querySelector(".track i"), mark = box.querySelector(".track b"), note = box.querySelector(".note");
  let name = "B", dials = [...BASELINE], glide = null, playing = false, touched = false, began = 0, step = -1, frameId = 0;

  // Settings that give the candidate its best height: three dials anywhere, and the concentration to make up the rest.
  function recipe() {
    const candidate = CANDIDATES[name], [perUnit, ...effects] = candidate.effects;
    for (;;) {
      const others = effects.map(() => 2 * uniform() - 1), concentration = (bestHeight(candidate) - 1 - dot(effects, others)) / perUnit;
      if (Math.abs(concentration) <= 1) return [concentration, ...others];
    }
  }
  function draw() {
    const candidate = CANDIDATES[name], curve = shape(candidate).map((value) => height(candidate, dials) * value), above = curve[9] >= 1;
    const f = frame(canvas, { x: [0, 9.6], y: [0, 1.6], xTicks: [0, 3, 6, 9], yTicks: [0, 0.5, 1, 1.5], xLabel: "time", yLabel: "color depth" });
    f.ctx.globalAlpha = 0.25;
    f.area([...TIMES.map((t) => [t, RISE[t]]), ...TIMES.map((t) => [t, Math.min(curve[t], 1.6)]).reverse()], f.c.ochre);
    f.ctx.globalAlpha = 1;
    f.line(TIMES.map((t) => [t, RISE[t]]), f.c.fg, 2, [6, 5]);
    f.ctx.save();  // a curve that is too high leaves the plot at its top edge
    f.ctx.beginPath(); f.ctx.rect(0, f.py(1.6), f.w, f.h); f.ctx.clip();
    f.line(TIMES.map((t) => [t, curve[t]]), f.c.accent, 2.5);
    TIMES.forEach((t) => f.dot(t, curve[t], f.c.accent, 3));
    f.ctx.restore();
    f.text(9, 1, "target", f.c.fg, "right", [0, above ? 18 : -9]);
    f.text(9, Math.min(curve[9], 1.5), name, f.c.accent, "right", [0, above ? -9 : 18]);

    const now = gap(curve), least = closest(candidate);
    sliders.forEach((slider, k) => {
      const { low, high, unit, decimals } = DIALS[k];
      slider.value = dials[k];
      values[k].textContent = `${(low + ((dials[k] + 1) / 2) * (high - low)).toFixed(decimals)}${unit}`;
    });
    values[4].textContent = now.toFixed(3);
    knob.style.left = `${100 * clamp(now / 0.3, 0, 1)}%`; mark.style.left = `${100 * least / 0.3}%`;
    picks.forEach((pick) => { pick.ariaPressed = pick.textContent === name; });
    note.textContent = now < least + 0.0015
      ? `As close as ${name} gets: ${least.toFixed(3)}, or ${(least / NOISE).toFixed(1)} times the measurement noise. The dials set the height of the curve, not its tail. Press again: other settings give the same curve.`
      : "Move the dials to bring the curve onto the target, or let the model find the settings. The mark on the bar is as close as this candidate can get.";
  }

  // One loop for both kinds of motion: the dials gliding to new settings, and the figure playing by itself.
  function tick(now) {
    frameId = 0;
    if (playing && Math.floor((now - began) / 2600) !== step) {  // a second to look, three sets of settings, then the next candidate
      step = Math.floor((now - began) / 2600);
      if (step % 4 === 0) name = names[(names.indexOf(name) + 1) % names.length];
      else glide = { from: [...dials], to: recipe(), began: now };
    }
    if (glide) {
      const part = clamp((now - glide.began) / 700, 0, 1), eased = part * part * (3 - 2 * part);
      dials = glide.from.map((from, k) => from + eased * (glide.to[k] - from));
      if (part === 1) glide = null;
    }
    draw();
    if (playing || glide) frameId = requestAnimationFrame(tick);
  }
  function touch() {
    touched = true; playing = false;
    box.querySelector(".gauges").ariaLive = "polite";  // quiet while the figure plays by itself
  }
  box.querySelector(".solve").addEventListener("click", () => {
    touch();
    if (still) { dials = recipe(); return draw(); }
    glide = { from: [...dials], to: recipe(), began: performance.now() };
    frameId ||= requestAnimationFrame(tick);
  });
  picks.forEach((pick) => pick.addEventListener("click", () => { touch(); glide = null; name = pick.textContent; draw(); }));
  sliders.forEach((slider, k) => slider.addEventListener("input", () => { touch(); glide = null; dials[k] = +slider.value; draw(); }));

  if (still) dials = recipe();
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!touched && !still && !playing) { playing = true; began = performance.now() - 1600; step = 0; frameId ||= requestAnimationFrame(tick); } },
    stop() { playing = false; },
  };
}
