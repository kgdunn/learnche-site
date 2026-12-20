// The article's design families in three factors, where the runs can be drawn: a cube of 27 points
// with a run at some of them. The reader picks a family, turns the cube, and taps a point to add or
// remove a run. Two numbers follow: the variance of a prediction in real units, and the D-efficiency,
// which is per run. Until the reader takes it, the cube turns and steps through the families.
//
// The model is the article's, for three factors: an intercept, three linear terms and three squares.

import { clamp, frame, redrawOn, sum } from "/site-assets/js/plot.js";

const POWERS = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [2, 0, 0], [0, 2, 0], [0, 0, 2]];  // 1, A, B, C, A², B², C²
const model = (point) => POWERS.map((powers) => powers.reduce((value, power, k) => value * point[k] ** power, 1));
// The average over the cube of each product of two terms: an odd power of a factor averages to 0, an even power k to 1/(k+1).
const MOMENT = POWERS.map((a) => POWERS.map((b) => a.reduce((value, power, k) => value * ((power + b[k]) % 2 ? 0 : 1 / (power + b[k] + 1)), 1)));

const LEVELS = [-1, 0, 1], LATTICE = LEVELS.flatMap((a) => LEVELS.flatMap((b) => LEVELS.map((c) => [a, b, c])));
const zeros = (point) => point.filter((level) => level === 0).length;  // 0: a corner; 1: the middle of an edge; 2: of a face; 3: the centre
const EDGES = LATTICE.flatMap((a, i) => LATTICE.flatMap((b, j) =>  // a line of the cube joins two corners that differ in one factor
  (i < j && zeros(a) + zeros(b) === 0 && sum(a.map((level, k) => Math.abs(level - b[k]))) === 2 ? [[i, j]] : [])));
// The 13-run definitive screening design that process-improve generates for three factors.
const SCREENING = "0++ 0-- -0- +0+ -++ +-- -+- +-+ ++- --+ ++0 --0 000".split(" ");
const PRESETS = {
  Factorial: (point) => zeros(point) === 0,
  Composite: (point) => zeros(point) !== 1,       // the factorial, the middle of each face, and the centre
  "Box-Behnken": (point) => zeros(point) % 2 === 1,  // the middle of each edge, and the centre
  Screening: (point) => SCREENING.includes(point.map((level) => "-0+"[level + 1]).join("")),
};

// Gauss-Jordan on a square matrix: how many of its columns are independent, its determinant and its inverse.
function reduce(matrix) {
  const n = matrix.length, rows = matrix.map((row, i) => [...row, ...row.map((_, j) => +(i === j))]);
  let rank = 0, det = 1;
  for (let col = 0; col < n; col++) {
    const pivot = rows.slice(rank).reduce((best, row) => (Math.abs(row[col]) > Math.abs(best[col]) ? row : best), rows[rank]);
    const scale = pivot?.[col] ?? 0;
    if (Math.abs(scale) < 1e-9) continue;  // this term is a mix of the terms before it
    rows[rows.indexOf(pivot)] = rows[rank];
    rows[rank] = pivot.map((value) => value / scale);
    rows.forEach((row, i) => { if (i !== rank) { const times = row[col]; rows[i] = row.map((value, k) => value - times * rows[rank][k]); } });
    det *= scale; rank++;
  }
  return { rank, det: Math.abs(det), inverse: rows.map((row) => row.slice(n)) };
}

// What a design can do: the terms it can tell apart, the average variance of a prediction over the cube
// (in units of the noise variance), and the D-efficiency (per run, as a percentage).
function judge(points) {
  const terms = points.map(model);
  const information = POWERS.map((_, i) => POWERS.map((_, j) => sum(terms.map((row) => row[i] * row[j]))));
  const { rank, det, inverse } = reduce(information);
  if (rank < POWERS.length) return { rank };
  return {
    rank,
    variance: sum(inverse.map((row, i) => sum(row.map((value, j) => value * MOMENT[i][j])))),
    efficiency: (100 * det ** (1 / POWERS.length)) / points.length,
  };
}

// Turn a point about the upright axis, then tip the top of the cube towards the reader.
function project([a, b, c], turn) {
  const tip = 0.42, near = c * Math.cos(turn) - a * Math.sin(turn);
  return { x: a * Math.cos(turn) + c * Math.sin(turn), y: b * Math.cos(tip) - near * Math.sin(tip), depth: b * Math.sin(tip) + near * Math.cos(tip) };
}

export default function (box, { still }) {
  const names = Object.keys(PRESETS);
  box.innerHTML = `
    <div class="controls">${names.map((name) => `<button type="button" aria-pressed="false">${name}</button>`).join("")}</div>
    <canvas class="cube" role="img" aria-label="A cube of 27 points, with a run of the design at the filled ones"></canvas>
    <div class="controls"><label for="cube-turn">Turn the cube</label><input id="cube-turn" type="range" min="0" max="360" value="35"></div>
    <div class="gauges" aria-live="off">
      <span>Runs</span><span></span><b></b>
      <span>Terms it can fit</span><span></span><b></b>
      <span>Variance, real units</span><div class="track"><i></i></div><b></b>
      <span>Efficiency, per run</span><div class="track"><i></i></div><b></b>
    </div>
    <p class="note"></p>`;
  const canvas = box.querySelector("canvas"), turn = box.querySelector("input"), buttons = [...box.querySelectorAll("button")];
  const values = box.querySelectorAll(".gauges b"), knobs = box.querySelectorAll(".track i"), note = box.querySelector(".note");
  let runs = [], places = [], frameId = 0, touched = false, began = 0, held = null;
  const choose = (name) => { runs = LATTICE.map(PRESETS[name]); };
  const chosen = (name) => LATTICE.every((point, i) => runs[i] === PRESETS[name](point));

  function draw() {
    const { ctx, c, w, h } = frame(canvas, { x: [0, 1], y: [0, 1] }), size = Math.min(w, h) / 3.5;
    const place = (point) => { const p = project(point, (turn.value * Math.PI) / 180); return { x: w / 2 + size * p.x, y: h / 2 - size * p.y, depth: p.depth }; };
    places = LATTICE.map(place);
    ctx.strokeStyle = c.line; ctx.lineWidth = 1.5;
    for (const [i, j] of EDGES) { ctx.beginPath(); ctx.moveTo(places[i].x, places[i].y); ctx.lineTo(places[j].x, places[j].y); ctx.stroke(); }
    places.map((p, i) => ({ ...p, run: runs[i] })).sort((a, b) => a.depth - b.depth).forEach(({ x, y, depth, run }) => {  // far points first
      ctx.globalAlpha = 0.72 + 0.16 * depth;  // a point at the back is fainter and smaller
      ctx.beginPath(); ctx.arc(x, y, run ? 7 + 1.6 * depth : 3, 0, 2 * Math.PI);
      ctx.fillStyle = run ? c.accent : c.card; ctx.fill();
      ctx.strokeStyle = run ? c.card : c.muted; ctx.lineWidth = 1.5; ctx.stroke();
    });
    ctx.globalAlpha = 1;

    const { rank, variance, efficiency } = judge(LATTICE.filter((_, i) => runs[i])), fits = rank === POWERS.length;
    values[0].textContent = runs.filter(Boolean).length;
    values[1].textContent = `${rank} of ${POWERS.length}`;
    values[2].textContent = fits ? variance.toFixed(2) : "none";
    values[3].textContent = fits ? `${efficiency.toFixed(1)}%` : "none";
    knobs.forEach((knob, k) => { knob.hidden = !fits; knob.style.left = `${100 * clamp(k ? efficiency / 60 : variance, 0, 1)}%`; });
    buttons.forEach((button) => { button.ariaPressed = chosen(button.textContent); });
    const corners = runs.every((run, i) => !run || zeros(LATTICE[i]) === 0);
    note.textContent = fits
      ? "It fits all 7 terms. Tap an empty point to add a run, or a filled one to remove it: every added run lowers the variance."
      : `It cannot fit the model: it tells ${rank} of the 7 terms apart. ${corners ? "At a corner every squared term equals 1. Tap the centre of the cube." : "Tap the middle of a face, then of another."}`;
  }

  function touch() {
    touched = true;
    cancelAnimationFrame(frameId); frameId = 0;
    box.querySelector(".gauges").ariaLive = "polite";  // quiet while the cube plays by itself
  }
  function play(now) {  // a turn every 18 s, and the next family every 3.5 s
    const name = names[Math.floor((now - began) / 3500) % names.length];
    turn.value = (35 + (now - began) * 0.02) % 360;
    if (!chosen(name)) choose(name);
    draw();
    frameId = requestAnimationFrame(play);
  }
  function tap(x, y) {  // the point under the pointer; of points that overlap, the one in front
    const near = places.map((p, i) => ({ i, depth: p.depth, far: Math.hypot(p.x - x, p.y - y) })).filter((p) => p.far < 24);
    if (!near.length) return;
    const closest = Math.min(...near.map((p) => p.far));
    const { i } = near.filter((p) => p.far < closest + 6).sort((a, b) => b.depth - a.depth)[0];
    runs[i] = !runs[i];
    touch(); draw();
  }
  // A sideways drag turns the cube and a tap changes a run. The stylesheet leaves an up-and-down swipe to the page.
  canvas.addEventListener("pointerdown", (event) => { held = { x: event.clientX, turn: +turn.value, dragged: false }; canvas.setPointerCapture(event.pointerId); });
  canvas.addEventListener("pointermove", (event) => {
    const moved = held ? event.clientX - held.x : 0;
    if (!held || (!held.dragged && Math.abs(moved) < 8)) return;
    held.dragged = true;
    turn.value = (((held.turn + 0.6 * moved) % 360) + 360) % 360;
    touch(); draw();
  });
  canvas.addEventListener("pointerup", (event) => {
    const rect = canvas.getBoundingClientRect();
    if (held && !held.dragged) tap(event.clientX - rect.left, event.clientY - rect.top);
    held = null;
  });
  canvas.addEventListener("pointercancel", () => { held = null; });
  turn.addEventListener("input", () => { touch(); draw(); });
  buttons.forEach((button) => button.addEventListener("click", () => { choose(button.textContent); touch(); draw(); }));

  choose(still ? "Composite" : names[0]);
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !touched && !still) { began = performance.now(); frameId = requestAnimationFrame(play); } },
    stop() { cancelAnimationFrame(frameId); frameId = 0; },
  };
}
