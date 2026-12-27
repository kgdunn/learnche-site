// The fourth experiment of the baking example, as a prediction the reader makes first. Three
// experiments are known: the baseline, more butter, and regular flour. The reader drags the open
// circle (or moves the slider) to where the fourth will land, then bakes it. Adding the two
// effects gives 21 minutes; the oven says 25. Until it is touched, the open circle drifts.

import { clamp, drag, frame, redrawOn, scales } from "/site-assets/js/plot.js";

const WHOLE_WHEAT = [15, 16], REGULAR = [20, 25];  // browning time [minutes] with 200 g and 240 g butter
const ADDED = REGULAR[0] + WHOLE_WHEAT[1] - WHOLE_WHEAT[0];  // 21: the butter effect on top of the flour effect
const RANGE = { x: [-0.3, 1.9], y: [10, 30] }, minutes = (value) => `${Number(value.toFixed(1))} minutes`;

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Interaction plot of browning time against butter, one line for each flour. The fourth experiment, regular flour with 240 g butter, is an open circle."></canvas>
    <div class="controls">
      <label for="guess-fourth">Your prediction: regular flour, 240 g butter</label>
      <input id="guess-fourth" type="range" min="10" max="30" step="0.5" value="${ADDED}" data-hint="Moves the open circle to the browning time you expect for the fourth experiment.">
      <output for="guess-fourth"></output>
      <button type="button">Bake it</button>
    </div>
    <p class="note" aria-live="polite">Three experiments are done. Drag the open circle to where you expect the fourth, then bake it.</p>`;
  const canvas = box.querySelector("canvas"), slider = box.querySelector("input"), button = box.querySelector("button");
  const note = box.querySelector(".note");
  let baked = 0, frameId = 0, touched = false, began = 0;  // baked runs from 0 to 1 as the result comes out

  function draw() {
    const guess = Number(slider.value);
    const f = frame(canvas, { ...RANGE, xTicks: [[0, "200 g butter"], [1, "240 g butter"]], yTicks: [10, 15, 20, 25, 30], yLabel: "Browning time [minutes]" });
    box.querySelector("output").textContent = minutes(guess);
    f.line([[0, WHOLE_WHEAT[0]], [1, WHOLE_WHEAT[1]]], f.c.muted);
    f.text(1, WHOLE_WHEAT[1], `${WHOLE_WHEAT[1]}  whole-wheat`, f.c.muted);
    f.line([[0, REGULAR[0]], [1, guess]], f.c.accent, 1.5, [5, 4]);
    if (baked) {
      // The result arrives along its line; then the gap to the two effects added is the interaction.
      f.line([[0, REGULAR[0]], [baked, REGULAR[0] + baked * (REGULAR[1] - REGULAR[0])]], f.c.accent, 2.5);
      if (baked === 1) {
        f.line([[0, REGULAR[0]], [1, ADDED]], f.c.muted, 1, [2, 3]);
        f.line([[1, ADDED], [1, REGULAR[1]]], f.c.ochre, 4);
        f.text(1, (ADDED + REGULAR[1]) / 2, `interaction: ${REGULAR[1] - ADDED} min`, f.c.ochre, "left", [14, 4]);
        f.dot(1, REGULAR[1], f.c.accent, 5);
        f.text(1, REGULAR[1], `${REGULAR[1]}  regular flour`, f.c.accent, "left", [8, -6]);
      }
    }
    f.ring(1, guess, f.c.accent);
    if (baked < 1) f.text(1, guess, "?  regular flour", f.c.accent, "left", [12, 4]);
    for (const [times, colour] of [[WHOLE_WHEAT, f.c.muted], [REGULAR, f.c.accent]]) f.dot(0, times[0], colour, 5);
    f.dot(1, WHOLE_WHEAT[1], f.c.muted, 5);
    f.text(0, WHOLE_WHEAT[0], WHOLE_WHEAT[0], f.c.muted, "right", [-9, 4]);
    f.text(0, REGULAR[0], REGULAR[0], f.c.accent, "right", [-9, 4]);
  }

  function verdict() {
    const guess = Number(slider.value), off = guess - ADDED;
    const reading = Math.abs(off) < 0.75 ? "the two effects simply added: parallel lines"
      : off > 0 ? "more than the two effects added: you expected them to reinforce each other"
        : "less than the two effects added: you expected them to work against each other";
    note.textContent = `You said ${minutes(guess)}, ${reading}. Butter alone added ${WHOLE_WHEAT[1] - WHOLE_WHEAT[0]} minute and `
      + `regular flour alone added ${REGULAR[0] - WHOLE_WHEAT[0]}, which makes ${ADDED}. The oven says ${REGULAR[1]}: `
      + `${REGULAR[1] - ADDED} minutes that neither experiment could show on its own.`;
  }

  function touch() { touched = true; cancelAnimationFrame(frameId); frameId = 0; }
  function bake() {
    touch();
    if (baked) {  // guess again
      baked = 0; button.textContent = "Bake it"; slider.disabled = false;
      note.textContent = "Drag the open circle to where you expect the fourth experiment, then bake it.";
      return draw();
    }
    button.textContent = "Guess again"; slider.disabled = true;
    const start = performance.now();
    const rise = (now) => {
      baked = still ? 1 : Math.min(1, (now - start) / 900);
      draw();
      if (baked < 1) frameId = requestAnimationFrame(rise);
      else verdict();
    };
    rise(start);
  }

  function drift(now) {  // the open circle wanders, to show that it can be moved
    slider.value = ADDED + 3 * Math.sin((now - began) / 900);
    draw();
    frameId = requestAnimationFrame(drift);
  }
  drag(canvas, {
    grab(px, py) {
      const s = scales(canvas, RANGE);
      return !baked && Math.hypot(s.px(1) - px, s.py(Number(slider.value)) - py) < 30 ? s : null;
    },
    move(s, px, py) { touch(); slider.value = clamp(s.iy(py), 10, 30); draw(); },
  });
  slider.addEventListener("input", () => { touch(); draw(); });
  button.addEventListener("click", bake);
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !touched && !still) { began = performance.now(); frameId = requestAnimationFrame(drift); } },
    stop() { if (!touched) { cancelAnimationFrame(frameId); frameId = 0; } },
  };
}
