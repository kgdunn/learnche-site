// Product development as a game. A product's weight depends on two settings, through a surface the
// reader cannot see. Each tap on the square is one experiment: it returns one measured weight,
// with noise. The aim is 7.0 g, give or take 0.2 g, in as few experiments as possible. "Reveal"
// then shows what was hidden: a whole band of settings meets the specification, and the surface
// bends. Until the reader taps, a trial-and-error experimenter plays by itself.

import { drag, frame, redrawOn, scales } from "/site-assets/js/plot.js";

const TARGET = 7, TOLERANCE = 0.2, NOISE = 0.12, RANGE = { x: [0, 1], y: [0, 20] };
// The weight [g] for a fraction of material A and a mixing time, each scaled from 0 to 1.
const surface = (a, b) => 2 + 7 * a + 3 * b - 6 * a * b + 4 * (b - 0.4) ** 2;
// Eight products from one surface: the settings swapped, and either one reversed.
const product = (k) => (a, b) => {
  const [u, v] = k & 1 ? [b, a] : [a, b];
  return surface(k & 2 ? 1 - u : u, k & 4 ? 1 - v : v);
};
const noise = () => NOISE * Math.sqrt(-2 * Math.log(Math.random() + 1e-12)) * Math.cos(2 * Math.PI * Math.random());
const within = (weight) => Math.abs(weight - TARGET) <= TOLERANCE;

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="A square of settings: fraction of material A across, mixing time up. Each experiment is a dot with its measured weight."></canvas>
    <div class="controls">
      <button type="button" data-reveal>Reveal the surface</button>
      <button type="button" class="quiet" data-again>New product</button>
    </div>
    <div class="readout" aria-live="polite"><span>Experiments: <b class="count">0</b></span><span>Closest so far: <b class="closest">none</b></span><span>Target: ${TARGET.toFixed(1)} ± ${TOLERANCE} g</span></div>
    <p class="note">Tap the square to run an experiment at those settings.</p>`;
  const canvas = box.querySelector("canvas"), find = (selector) => box.querySelector(selector);
  let weightOf = product(0), runs = [], revealed = false, touched = false, timer = 0, products = 0;

  function draw() {
    const f = frame(canvas, { ...RANGE, xTicks: [0, 0.5, 1], yTicks: [0, 10, 20], xLabel: "Fraction of material A", yLabel: "Mixing time [minutes]" });
    if (revealed) {
      // The hidden surface: darker further from the target, and the band that meets the specification.
      const cells = 80, edges = Array.from({ length: cells + 1 }, (_, i) => i / cells);
      const [across, up] = [edges.map((e) => Math.round(f.px(e))), edges.map((e) => Math.round(f.py(20 * e)))];  // whole pixels: no seams
      for (let i = 0; i < cells; i += 1) for (let j = 0; j < cells; j += 1) {
        const weight = weightOf((i + 0.5) / cells, (j + 0.5) / cells);
        f.ctx.globalAlpha = within(weight) ? 0.75 : Math.min(0.45, 0.09 * Math.abs(weight - TARGET));
        f.ctx.fillStyle = within(weight) ? f.c.accent : f.c.muted;
        f.ctx.fillRect(across[i], up[j + 1], across[i + 1] - across[i], up[j] - up[j + 1]);
      }
      f.ctx.globalAlpha = 1;
    }
    runs.forEach(({ a, minutes, weight }) => {
      const colour = within(weight) ? f.c.accent : f.c.fg;
      within(weight) ? f.ring(a, minutes, colour, 7) : f.dot(a, minutes, colour, 4);
      f.text(a, minutes, weight.toFixed(1), colour, a > 0.85 ? "right" : "left", a > 0.85 ? [-10, 4] : [10, 4]);
    });
    const closest = runs.reduce((best, run) => (!best || Math.abs(run.weight - TARGET) < Math.abs(best.weight - TARGET) ? run : best), null);
    find(".count").textContent = runs.length;
    find(".closest").textContent = closest ? `${closest.weight.toFixed(1)} g` : "none";
  }

  function experiment(a, minutes) {
    const weight = weightOf(a, minutes / 20) + noise(), first = !runs.some((run) => within(run.weight));
    runs.push({ a, minutes, weight });
    if (touched && within(weight) && first) {
      find(".note").textContent = `In specification after ${runs.length} experiment${runs.length > 1 ? "s" : ""}. Now repeat it: `
        + "tap the same spot again. The next measurement differs a little, and may fall outside.";
    } else if (touched && !revealed && first) {
      find(".note").textContent = weight > TARGET ? "Too heavy. Where next?" : "Too light. Where next?";
    }
    draw();
  }

  function reset(next) {
    weightOf = product(next); runs = []; revealed = false;
    find("[data-reveal]").textContent = "Reveal the surface";
    find(".note").textContent = "Tap the square to run an experiment at those settings.";
    draw();
  }
  function touch() {  // the reader takes over from the experimenter that plays by itself
    if (touched) return;
    touched = true;
    clearInterval(timer);
    reset(0);
  }
  drag(canvas, {
    grab: () => null,
    tap(px, py) {
      const s = scales(canvas, RANGE), [a, minutes] = [s.ix(px), s.iy(py)];
      if (a < 0 || a > 1 || minutes < 0 || minutes > 20) return;
      touch();
      experiment(a, minutes);
    },
  });
  find("[data-reveal]").addEventListener("click", () => {
    touch();
    revealed = !revealed;
    find("[data-reveal]").textContent = revealed ? "Hide the surface" : "Reveal the surface";
    if (revealed) {
      find(".note").textContent = "Every setting on the coloured band meets the specification: many answers, not one. "
        + "And the surface bends, so the same step in a setting does not always change the weight by the same amount.";
    }
    draw();
  });
  find("[data-again]").addEventListener("click", () => { touch(); products += 1; reset(products % 8); });
  redrawOn(canvas, draw);
  draw();
  return {
    start() {  // trial and error: a random experiment every 1.2 s, seven of them, and again
      if (touched || still) return;
      clearInterval(timer);
      timer = setInterval(() => { if (runs.length >= 7) runs = []; experiment(Math.random(), 20 * Math.random()); }, 1200);
    },
    stop: () => clearInterval(timer),
  };
}
