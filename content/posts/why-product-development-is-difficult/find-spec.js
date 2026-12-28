// Product development as a game. A product's weight depends on two settings, through a surface the
// reader cannot see. Each tap on the square is one experiment: it returns one measured weight,
// with noise. The aim is 7.0 g, give or take 0.2 g, in as few experiments as possible. "Reveal"
// then shows what was hidden: a whole band of settings meets the specification, and the surface
// bends.
//
// Two players show two ways to play, on the same product: trial and error, and a player that fits
// a model after each experiment. The slider steps through their experiments one at a time, and
// the model's own idea of the band (a strip) moves as its results come in. (Stepping through the
// iterations of a search, and then comparing strategies, is how "Exploring Bayesian Optimization",
// Agnihotri and Batra, distill.pub, 2020, teaches it.) Until the reader joins, the two play by
// themselves, one product after another.

import { clamp, drag, frame, normal, redrawOn, scales, seeded } from "/site-assets/js/plot.js";

const TARGET = 7, TOLERANCE = 0.2, NOISE = 0.12, MOST = 30, RANGE = { x: [0, 1], y: [0, 20] };
// The weight [g] for a fraction of material A and a mixing time, each scaled from 0 to 1.
const surface = (a, b) => 2 + 7 * a + 3 * b - 6 * a * b + 4 * (b - 0.4) ** 2;
// Eight products from one surface: the settings swapped, and either one reversed.
const product = (k) => (a, b) => {
  const [u, v] = k & 1 ? [b, a] : [a, b];
  return surface(k & 2 ? 1 - u : u, k & 4 ? 1 - v : v);
};
const miss = (run) => Math.abs(run.weight - TARGET);
const within = (run) => miss(run) <= TOLERANCE;
const closest = (runs) => runs.reduce((best, run) => (miss(run) < miss(best) ? run : best));

// Least squares: the coefficients c of y = X c, from the normal equations. A trace on the diagonal keeps them
// solvable when the results cannot tell two terms apart (all at a = 0 or 1, where a * a is a).
function leastSquares(X, y) {
  const p = X[0].length, dot = (u, v) => u.reduce((total, value, n) => total + value * v[n], 0), column = (j) => X.map((row) => row[j]);
  const A = Array.from({ length: p }, (_, i) => [...Array.from({ length: p }, (__, j) => dot(column(i), column(j)) + (i === j) * 1e-8), dot(column(i), y)]);
  for (let i = 0; i < p; i += 1) {
    const pivot = A.reduce((best, row, k) => (k > i && Math.abs(row[i]) > Math.abs(A[best][i]) ? k : best), i);
    [A[i], A[pivot]] = [A[pivot], A[i]];
    for (let k = i + 1; k < p; k += 1) { const by = A[k][i] / A[i][i]; A[k] = A[k].map((value, j) => value - by * A[i][j]); }
  }
  const c = [];
  for (let i = p - 1; i >= 0; i -= 1) c[i] = (A[i][p] - dot(A[i].slice(i + 1, p), c.slice(i + 1))) / A[i][i];
  return c;
}
// The model that a player's results can support: two straight lines and their interaction from 4 results,
// and curvature in both settings from 6.
function model(runs) {
  const terms = (a, b) => (runs.length < 6 ? [1, a, b, a * b] : [1, a, b, a * b, a * a, b * b]);
  const [c, ca, cb, cab, caa = 0, cbb = 0] = leastSquares(runs.map((run) => terms(run.a, run.b)), runs.map((run) => run.weight));
  return (a, b) => c + ca * a + cb * b + cab * a * b + caa * a * a + cbb * b * b;
}

// The two players: each says where the next experiment goes, given the results so far.
const CORNERS = [[0, 0], [1, 0], [0, 1], [1, 1]], PLACES = Array.from({ length: 41 * 41 }, (_, k) => [(k % 41) / 40, Math.floor(k / 41) / 40]);
// Trial and error: near the closest result so far, and nearer the smaller its miss.
function byTrial(runs, random) {
  if (!runs.length) return [random(), random()];
  const best = closest(runs), step = clamp(0.15 * miss(best), 0.04, 0.4);
  return [best.a, best.b].map((value) => clamp(value + step * normal(random), 0, 1));
}
// With a model: the four corners first. Then where the model predicts the target, as near the closest result
// so far as that allows.
function byModel(runs) {
  if (runs.length < CORNERS.length) return CORNERS[runs.length];
  const predict = model(runs), best = closest(runs);
  let place = null, least = Infinity;
  for (const [a, b] of PLACES) {
    const off = Math.abs(predict(a, b) - TARGET) + 0.05 * Math.hypot(a - best.a, b - best.b);
    if (off < least) [least, place] = [off, [a, b]];
  }
  return place;
}
// One game: experiments until one meets the specification, or until MOST of them.
function play(weightOf, next, random) {
  const runs = [];
  while (runs.length < MOST && !(runs.length && within(runs.at(-1)))) {
    const [a, b] = next(runs, random);
    runs.push({ a, b, weight: weightOf(a, b) + NOISE * normal(random) });
  }
  return runs;
}
// What 400 games of each player need, over the eight products: the number of experiments within which half of
// the games end, and nine in ten of them. typical() counts them, which takes a slow phone half a second, so the
// page uses the numbers it gave, and a test checks that it still gives them.
const TYPICAL = { trial: [5, 17], model: [6, 8] };
export function typical(games = 400) {
  const random = seeded(1), at = (counts, fraction) => counts[Math.floor(fraction * (games - 1))];
  const count = (next) => Array.from({ length: games }, (_, game) => play(product(game % 8), next, random).length).sort((a, b) => a - b);
  return Object.fromEntries([["trial", byTrial], ["model", byModel]].map(([name, next]) => { const counts = count(next); return [name, [at(counts, 0.5), at(counts, 0.9)]]; }));
}

const TAP = "Tap the square to run an experiment at those settings.";
const BAND = "Every setting on the coloured band meets the specification: many answers, not one. "
  + "And the surface bends, so the same step in a setting does not always change the weight by the same amount.";
const PLAYERS = "<b>Squares</b>: trial and error, which tries again near its closest result so far. "
  + "<b>Circles</b>: a player that starts at the four corners, fits a model to all its results, and runs the next experiment "
  + `where that model predicts ${TARGET.toFixed(1)} g (the shaded strip). Half of 400 games end within ${TYPICAL.trial[0]} experiments by trial and error `
  + `and within ${TYPICAL.model[0]} with a model. Nine in ten end within ${TYPICAL.trial[1]}, and within ${TYPICAL.model[1]}.`;
const STRIP = " The shaded strip is where the second player's model expects that band.";

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="A square of settings: fraction of material A across, mixing time up. Each experiment is a marker with its measured weight."></canvas>
    <div class="controls replay">
      <button type="button" data-step="-1" aria-label="One experiment back">&#8249;</button>
      <input type="range" min="0" max="0" value="0" aria-label="Experiments shown" data-hint="Steps through the experiments in the order they were run.">
      <button type="button" data-step="1" aria-label="One experiment further">&#8250;</button>
    </div>
    <div class="controls">
      <button type="button" data-watch aria-pressed="true">Watch two players</button>
      <button type="button" data-surface aria-pressed="false">Reveal the surface</button>
      <button type="button" class="quiet" data-again>New product</button>
    </div>
    <div class="readout lines"><span></span><span></span><span></span></div>
    <p class="note"></p>`;
  const canvas = box.querySelector("canvas"), find = (selector) => box.querySelector(selector);
  const slider = find("input"), note = find(".note"), random = still ? seeded(3) : Math.random;  // on paper: the same game each time
  // own: the reader's experiments. trial, guided: those of the two players, on the same product.
  let weightOf, own, trial, guided, verdict, products = 0, shown = 0, watching = true, revealed = false, touched = false, timer = 0, rest = 0;
  const tracks = () => (watching ? [trial, guided] : [own]);
  const most = () => Math.max(...tracks().map((runs) => runs.length));
  // Short words: each player's line fits a phone's width. A line that wrapped now and then made the figure taller as it played.
  const progress = (seen) => (!seen.length ? "none yet" : within(seen.at(-1)) ? `on target after ${seen.length}`
    : seen.length === MOST ? `not on target in ${MOST}` : `${seen.length}, closest ${closest(seen).weight.toFixed(1)} g`);
  const LONGEST = `not on target in ${MOST}`;

  function draw() {
    const f = frame(canvas, { ...RANGE, xTicks: [0, 0.5, 1], yTicks: [0, 10, 20], xLabel: "Fraction of material A", yLabel: "Mixing time [minutes]" });
    const seen = tracks().map((runs) => runs.slice(0, shown)), { ctx } = f;
    // Shade the square by a weight at each place: where it meets the specification, and faintly by how far off it is elsewhere.
    const shade = (weightAt, colour, strength, elsewhere) => {
      const cells = 80, edges = Array.from({ length: cells + 1 }, (_, i) => i / cells);
      const [across, up] = [edges.map((e) => Math.round(f.px(e))), edges.map((e) => Math.round(f.py(20 * e)))];  // whole pixels: no seams
      for (let i = 0; i < cells; i += 1) for (let j = 0; j < cells; j += 1) {
        const off = Math.abs(weightAt((i + 0.5) / cells, (j + 0.5) / cells) - TARGET);
        if (off > TOLERANCE && !elsewhere) continue;
        ctx.globalAlpha = off <= TOLERANCE ? strength : Math.min(0.45, 0.09 * off);
        ctx.fillStyle = off <= TOLERANCE ? colour : f.c.muted;
        ctx.fillRect(across[i], up[j + 1], across[i + 1] - across[i], up[j] - up[j + 1]);
      }
      ctx.globalAlpha = 1;
    };
    if (revealed) shade(weightOf, f.c.accent, 0.75, true);  // the hidden surface, and the band that meets the specification
    if (watching && seen[1].length >= CORNERS.length) shade(model(seen[1]), f.c.ochre, 0.4, false);  // the band as the model now expects it
    const mark = (run, colour, square, labelled) => {
      const [x, y] = [f.px(run.a), f.py(20 * run.b)], hit = within(run);
      if (!square) hit ? f.ring(run.a, 20 * run.b, colour, 7) : f.dot(run.a, 20 * run.b, colour, 4);
      else if (!hit) { ctx.fillStyle = colour; ctx.fillRect(x - 4, y - 4, 8, 8); }
      else { ctx.fillStyle = f.c.card; ctx.strokeStyle = colour; ctx.lineWidth = 2; ctx.fillRect(x - 6, y - 6, 12, 12); ctx.strokeRect(x - 6, y - 6, 12, 12); }
      if (labelled) f.text(run.a, 20 * run.b, run.weight.toFixed(1), colour, run.a > 0.85 ? "right" : "left", run.a > 0.85 ? [-11, 4] : [11, 4]);
    };
    // The reader's own experiments all carry their weight. Of a player's, only the newest does: two players fill the square.
    if (watching) seen.forEach((runs, k) => runs.forEach((run, n) => mark(run, k ? f.c.ochre : f.c.fg, !k, n === runs.length - 1)));
    else seen[0].forEach((run) => mark(run, within(run) ? f.c.accent : f.c.fg, false, true));

    slider.max = most();
    slider.value = shown;
    slider.disabled = !most();
    find("[data-watch]").setAttribute("aria-pressed", watching);
    find("[data-surface]").setAttribute("aria-pressed", revealed);
    const readout = find(".readout"), [first, second, third] = readout.children, target = `Target: ${TARGET.toFixed(1)} ± ${TOLERANCE} g`;
    // The readout keeps the room of its longest lines, as the note below does: nothing moves when the words change.
    if (readout.dataset.width !== String(readout.clientWidth)) {
      readout.dataset.width = readout.clientWidth;
      readout.style.minHeight = "";
      first.innerHTML = `<i class="square"></i>Trial and error: <b>${LONGEST}</b>`;
      second.innerHTML = `<i class="round"></i>With a model: <b>${LONGEST}</b>`;
      third.innerHTML = `You: <b>${LONGEST}</b>`;
      readout.style.minHeight = `${readout.getBoundingClientRect().height}px`;
    }
    first.innerHTML = watching ? `<i class="square"></i>Trial and error: <b>${progress(seen[0])}</b>` : `Experiments: <b class="count">${seen[0].length}</b>`;
    second.innerHTML = watching ? `<i class="round"></i>With a model: <b>${progress(seen[1])}</b>`
      : `Closest so far: <b class="closest">${seen[0].length ? `${closest(seen[0]).weight.toFixed(1)} g` : "none"}</b>`;
    third.innerHTML = watching && own.length ? `You: <b>${progress(own)}</b>` : target;
    // The longest note keeps its room, so that nothing under the figure moves when the words change.
    if (note.dataset.width !== String(note.clientWidth)) {
      note.dataset.width = note.clientWidth;
      note.style.minHeight = "";
      note.innerHTML = PLAYERS.length > BAND.length + STRIP.length ? PLAYERS : BAND + STRIP;
      note.style.minHeight = `${note.getBoundingClientRect().height}px`;
    }
    note.innerHTML = revealed ? BAND + (watching ? STRIP : "") : watching ? PLAYERS : verdict;
  }
  const show = (count) => { shown = clamp(count, 0, most()); draw(); };

  function reset(next) {  // another product: a new game for each of the two players, and none yet for the reader
    weightOf = product(next);
    [own, trial, guided, verdict, revealed] = [[], play(weightOf, byTrial, random), play(weightOf, byModel, random), TAP, false];
    show(touched || still ? MOST : 0);  // the players' whole games for a reader who asked, and on paper
  }
  function join() {  // the reader takes over from the two players that play by themselves
    if (touched) return;
    touched = true;
    clearInterval(timer);
    find(".readout").setAttribute("aria-live", "polite");
  }
  function experiment(a, b) {
    const before = own.some(within), run = { a, b, weight: weightOf(a, b) + NOISE * normal(Math.random) };
    own.push(run);
    if (within(run) && !before) {
      verdict = `In specification after ${own.length} experiment${own.length > 1 ? "s" : ""}. Now repeat it: `
        + "tap the same spot again. The next measurement differs a little, and may fall outside. "
        + "Then watch the two players on this same product.";
    } else if (!before) verdict = run.weight > TARGET ? "Too heavy. Where next?" : "Too light. Where next?";
    show(own.length);
  }
  drag(canvas, {
    grab: () => null,
    tap(px, py) {
      const s = scales(canvas, RANGE), [a, minutes] = [s.ix(px), s.iy(py)];
      if (a < 0 || a > 1 || minutes < 0 || minutes > 20) return;
      join();
      watching = false;  // the square is the reader's now, on the product that was showing
      experiment(a, minutes / 20);
    },
  });
  slider.addEventListener("input", () => { join(); show(+slider.value); });
  box.querySelectorAll("[data-step]").forEach((button) => button.addEventListener("click", () => { join(); show(shown + +button.dataset.step); }));
  find("[data-watch]").addEventListener("click", () => { join(); watching = !watching; show(MOST); });
  find("[data-surface]").addEventListener("click", () => { join(); revealed = !revealed; draw(); });
  find("[data-again]").addEventListener("click", () => { join(); products += 1; reset(products % 8); });
  reset(0);
  redrawOn(canvas, draw);
  return {
    start() {  // one more experiment of each player every 1.1 s; the finished game stays a while, then the next product
      if (touched || still) return;
      clearInterval(timer);
      timer = setInterval(() => {
        if (shown < most()) return void show(shown + (rest = 0) + 1);
        if ((rest += 1) < 4) return;
        products += 1;
        reset(products % 8);
      }, 1100);
    },
    stop: () => clearInterval(timer),
  };
}
