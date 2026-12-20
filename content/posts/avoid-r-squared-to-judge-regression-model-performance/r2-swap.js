// R² cannot tell which variable predicts which. The button swaps x and y: the points glide to
// their mirror image, and the fitted line, its errors and its standard error all change, while R²
// stays where it was. R² is the product of the two slopes. Until the reader presses the button,
// the figure swaps by itself, slowly, whenever it is on screen.

import { fit, frame, redrawOn } from "/site-assets/js/plot.js";

const X = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5], Y = [8, 7, 8, 9, 8, 10, 7, 4, 11, 5, 6];  // the article's data
const FITS = [fit(X, Y), fit(Y, X)], NAMES = [["x", "y"], ["y", "x"]], RANGE = { x: [0, 16], y: [0, 16] };
const row = (m, [input, output]) => `<tr><th scope="row">Predict ${output} from ${input}</th>
  <td>${m.slope.toFixed(3)}</td><td>${m.se.toFixed(2)}</td><td>${m.r2.toFixed(3)}</td></tr>`;

export default function (box, { still }) {
  box.innerHTML = `
    <canvas role="img" aria-label="Scatter plot of the data with the fitted line and its errors. Swapping x and y changes the line and the errors."></canvas>
    <div class="controls"><button type="button">Swap x and y</button></div>
    <table>
      <thead><tr><td></td><th scope="col">Slope</th><th scope="col">Standard error</th><th scope="col">R²</th></tr></thead>
      <tbody aria-live="off">${FITS.map((m, i) => row(m, NAMES[i])).join("")}</tbody>
    </table>
    <p class="note">${FITS[0].slope.toFixed(3)} × ${FITS[1].slope.toFixed(3)} = ${(FITS[0].slope * FITS[1].slope).toFixed(3)}:
      R² is the product of the two slopes, so it cannot depend on which way the model points.</p>`;
  const canvas = box.querySelector("canvas"), rows = box.querySelectorAll("tbody tr");
  let side = 0, position = 0, frameId = 0, timer = 0, touched = false;  // position glides from 0 to 1 and back

  function draw() {
    const ease = position * position * (3 - 2 * position), settled = Math.abs(2 * ease - 1);
    const shown = ease < 0.5 ? 0 : 1, m = FITS[shown], [input, output] = shown ? [Y, X] : [X, Y];
    const ticks = [0, 5, 10, 15];
    const f = frame(canvas, { ...RANGE, xTicks: ticks, yTicks: ticks, xLabel: NAMES[shown][0], yLabel: NAMES[shown][1] });
    // The line and its errors belong to one direction: they fade out and the other's fade in.
    f.ctx.globalAlpha = settled ** 3;
    f.line(RANGE.x.map((v) => [v, m.at(v)]), f.c.accent);
    input.forEach((v, i) => f.line([[v, m.at(v)], [v, output[i]]], f.c.ochre, 3));
    f.ctx.globalAlpha = 1;
    X.forEach((v, i) => f.dot(v + ease * (Y[i] - v), Y[i] + ease * (v - Y[i])));
    rows.forEach((tr, i) => tr.classList.toggle("active", i === shown));
  }

  function swap() {
    side = 1 - side;
    cancelAnimationFrame(frameId);
    if (still) { position = side; return draw(); }
    const from = position, began = performance.now();
    const step = (now) => {
      const done = Math.min(1, (now - began) / 1100);
      position = from + (side - from) * done;
      draw();
      if (done < 1) frameId = requestAnimationFrame(step);
    };
    frameId = requestAnimationFrame(step);
  }

  box.querySelector("button").addEventListener("click", () => {
    touched = true;
    clearInterval(timer);
    box.querySelector("tbody").ariaLive = "polite";  // quiet while it swaps by itself
    swap();
  });
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!touched && !still) { clearInterval(timer); timer = setInterval(swap, 4000); } },
    stop() { clearInterval(timer); },
  };
}
