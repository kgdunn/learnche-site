// Two circles, to test the eye. First: make the right one look twice as big as the left. Then: make two
// circles that stand far apart the same size. Only then does the figure measure what the reader made.

const W = 400, H = 170, ROUNDS = [
  { ask: "Make the right circle look twice as big as the left one.", r: 34, at: [120, 262], times: 2, start: 24, dark: false },
  { ask: "Now far apart, and on another background: make the two the same size.", r: 27, at: [46, 354], times: 1, start: 46, dark: true },
];

export default function (box, { still }) {
  box.innerHTML = `<svg class="eye" viewBox="0 0 ${W} ${H}" role="img" aria-label="Two circles. The slider changes the size of the right one.">
      <rect width="${W / 2 + 60}" height="${H}" rx="8"/><circle class="left"/><circle class="right"/><circle class="true under"/><circle class="true"/></svg>
    <div class="controls"><input type="range" min="12" max="78" step="0.25" aria-label="Size of the right circle">
      <button type="button">Measure it</button></div><p class="note" aria-live="polite"></p>`;
  const $ = (selector) => box.querySelector(selector), input = $("input"), button = $("button"), note = $(".note");
  let round = 0, measured = false, touched = false, timer = 0, t = 0;
  const circle = (name, x, r) => box.querySelectorAll(name).forEach((c) => { for (const [key, value] of Object.entries({ cx: x, cy: H / 2, r })) c.setAttribute(key, value); });

  function draw() {
    const { r, at: [left, right], times, dark } = ROUNDS[round];
    circle(".left", left, r);
    circle(".right", right, input.value);
    circle(".true", right, r * Math.sqrt(times));
    box.querySelectorAll(".true").forEach((c) => c.toggleAttribute("hidden", !measured));
    $("rect").toggleAttribute("hidden", !dark);
    $("rect").setAttribute("x", W / 2 - 60);
    button.textContent = !measured ? "Measure it" : round ? "Start again" : "A second test";
  }
  function begin(k) {
    round = k;
    measured = false;
    input.value = ROUNDS[k].start;
    note.textContent = ROUNDS[k].ask;
    draw();
  }
  function measure() {
    const { r, times } = ROUNDS[round], area = (input.value / r) ** 2;
    measured = true;
    note.textContent = round === 0
      ? `Your circle has ${area.toFixed(1)} times the area, and is ${Math.sqrt(area).toFixed(2)} times as wide. The dashed ring has exactly twice the area, and is only 1.41 times as wide.`
      : `Your circle's area is ${Math.abs(area - 1) < .005 ? "the same as" : `${Math.abs(100 * (area - 1)).toFixed(0)}% ${area > 1 ? "larger" : "smaller"} than`} the left one's. The dashed ring is the same size.`;
    draw();
  }
  input.addEventListener("input", () => { touched = true; clearInterval(timer); if (measured) { measured = false; note.textContent = ROUNDS[round].ask; } draw(); });
  button.addEventListener("click", () => { touched = true; clearInterval(timer); measured ? begin(1 - round) : measure(); });

  begin(0);
  if (still) {  // the finished state, for the PDF: the mistake that is easy to make
    input.value = 2 * ROUNDS[0].r;
    measured = true;
    draw();
    note.textContent = "The right circle is twice as wide as the left one, so its area is four times as large. The dashed ring has twice the area, and is only 1.41 times as wide.";
  }
  return {
    start() { clearInterval(timer); if (!touched) timer = setInterval(() => { t += .035; input.value = 44 - 20 * Math.cos(t); draw(); }, 50); },
    stop() { clearInterval(timer); },
  };
}
