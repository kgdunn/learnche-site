// Plan a designed experiment in plain words, and see it become Python code. The reader names the
// factors (what can be changed) with a low and a high value, and says how often to repeat the run
// at the middle. The figure answers three ways: the plan as a sentence, a run sheet, and the code
// that makes the same plan with process-improve. That code is written into the article's runnable
// block, so the Run button there runs what the reader typed.
// Nothing changes by itself: until touched, the first button only pulses.

import { seeded } from "/site-assets/js/plot.js";

const START = [["Temperature", 160, 180, "°C"], ["Time", 10, 14, "min"], ["Butter", 200, 240, "g"]];
const MORE = ["Sugar", 100, 140, "g"];  // the factor that "Add a factor" adds
const FEWEST = 2, MOST = 4, MIDDLE = 4;  // factors, and the most runs at the middle
const FIELDS = [["name", "Name", "text"], ["low", "Low value", "number"], ["high", "High value", "number"], ["unit", "Unit", "text"]];

// The plan as the code that makes it. A name goes in as a Python string: JSON writes one the same way.
function pythonCode({ factors, middle, runs }) {
  const text = JSON.stringify;
  return [
    "from process_improve.experiments import Factor, generate_design",
    "",
    "factors = [",
    ...factors.map((f) => `    Factor(name=${text(f.name)}, low=${f.low}, high=${f.high}, units=${text(f.unit)}),`),
    "]",
    `design = generate_design(factors, design_type="full_factorial", n_center_points=${middle}, random_state=1)`,
    "print(design.design_actual)",
    `print(design.n_runs)  # ${runs}`,
    "",
  ].join("\n");
}

// The code in the colours of the article's other code: comments, strings, numbers and a few words.
function coloured(code) {
  const parts = [], kinds = ["c1", "s2", "mi", "kn", "nb"];
  const token = /(#[^\n]*)|("(?:[^"\\]|\\.)*")|(\b\d+(?:\.\d+)?(?:e[+-]?\d+)?\b)|\b(from|import)\b|\b(print)\b/g;
  let at = 0;
  for (const found of code.matchAll(token)) {
    parts.push(code.slice(at, found.index));
    parts.push(Object.assign(document.createElement("span"), { className: kinds[found.slice(1).findIndex(Boolean)], textContent: found[0] }));
    at = found.index + found[0].length;
  }
  return [...parts, code.slice(at)];
}

export default function (box) {
  const row = (k) => FIELDS.map(([field, label, type]) =>
    `<input type="${type}"${type === "number" ? ' step="any"' : ""} data-field="${field}" aria-label="${label} of factor ${k + 1}">`).join("");
  box.innerHTML = `
    <div class="factors"><p>What you can change</p><p>Low</p><p>High</p><p>Unit</p></div>
    <div class="controls">
      <button type="button" class="hint" data-do="add">Add a factor</button><button type="button" class="quiet" data-do="remove">Remove one</button>
      <label for="plan-middle">Runs at the middle</label><input id="plan-middle" type="number" min="0" max="${MIDDLE}" value="2">
    </div>
    <p class="note" aria-live="polite"></p>
    <p class="ask"></p>
    <table class="sheet"><thead></thead><tbody></tbody></table>`;
  const grid = box.querySelector(".factors"), middle = box.querySelector("#plan-middle");
  const [add, remove] = box.querySelectorAll("button"), ask = box.querySelector(".ask"), note = box.querySelector(".note");
  const block = box.parentElement.querySelector(".run-python");  // the article's runnable block

  function addRow([name, low, high, unit]) {
    grid.insertAdjacentHTML("beforeend", row(grid.querySelectorAll("[data-field=name]").length));
    const inputs = [...grid.querySelectorAll("input")].slice(-FIELDS.length);
    [name, low, high, unit].forEach((value, i) => { inputs[i].value = value; });
  }
  function read() {
    const inputs = [...grid.querySelectorAll("input")], factors = [];
    for (let k = 0; k < inputs.length; k += FIELDS.length) {
      const [name, low, high, unit] = inputs.slice(k, k + FIELDS.length).map((input) => input.value.trim());
      factors.push({ name, low: low === "" ? NaN : Number(low), high: high === "" ? NaN : Number(high), unit });
    }
    const repeats = Math.round(Number(middle.value));
    return { factors, middle: repeats, runs: 2 ** factors.length + repeats };
  }
  // What stops a plan, in words the reader can act on; nothing when the plan can be made.
  function trouble({ factors, middle: repeats }) {
    const names = factors.map((f) => f.name.toLowerCase());
    for (const [k, f] of factors.entries()) {
      if (!f.name) return `Give factor ${k + 1} a name.`;
      if (names.indexOf(names[k]) !== k) return `Two factors are called "${f.name}". Give each its own name.`;
      if (!Number.isFinite(f.low) || !Number.isFinite(f.high)) return `Give ${f.name} a low and a high value, as numbers.`;
      if (f.low >= f.high) return `Give ${f.name} a low value below its high value.`;
    }
    return Number.isInteger(repeats) && repeats >= 0 && repeats <= MIDDLE ? "" : `Runs at the middle: a whole number from 0 to ${MIDDLE}.`;
  }

  function show() {
    const plan = read(), stopped = trouble(plan), count = plan.factors.length;
    add.disabled = count >= MOST;
    remove.disabled = count <= FEWEST;
    note.classList.toggle("fix", Boolean(stopped));
    if (stopped) return void (note.textContent = stopped);
    const { factors, middle: repeats, runs } = plan, corners = 2 ** count;
    ask.textContent = `This plan has ${runs} runs: all ${corners} combinations of low and high for the ${count} factors`
      + (repeats ? `, and ${repeats} more at the middle of every range. The runs at the middle show how much the result varies when nothing is changed.` : ".")
      + " Do the runs in a random order, such as this one.";
    // Every combination, then the runs at the middle, shuffled with a fixed seed: the same plan gives the same sheet.
    const sheet = Array.from({ length: corners }, (_, run) => factors.map((f, j) => ((run >> j) & 1 ? f.high : f.low)));
    for (let k = 0; k < repeats; k++) sheet.push(factors.map((f) => (f.low + f.high) / 2));
    const random = seeded(7);
    for (let k = sheet.length - 1; k > 0; k--) { const j = Math.floor(random() * (k + 1)); [sheet[k], sheet[j]] = [sheet[j], sheet[k]]; }
    const cell = (tag, value) => Object.assign(document.createElement(tag), { textContent: value });
    const line = (cells) => { const tr = document.createElement("tr"); tr.append(...cells); return tr; };
    box.querySelector("thead").replaceChildren(line([cell("th", "Run"), ...factors.map((f) => cell("th", f.unit ? `${f.name} [${f.unit}]` : f.name))]));
    box.querySelector("tbody").replaceChildren(...sheet.map((values, k) => line([cell("th", k + 1), ...values.map((v) => cell("td", Number(v.toFixed(4))))])));
    note.textContent = block ? "The article's Python code now makes this plan." : "";
    return plan;
  }
  function changed() {
    add.classList.remove("hint");
    const plan = show();
    if (!plan || !block) return;
    block.querySelector("code").replaceChildren(...coloured(pythonCode(plan)));
    const status = block.querySelector(".run-status");
    if (status) status.textContent = "The code changed with the plan. Run it to make the run sheet.";
  }

  START.forEach(addRow);
  add.addEventListener("click", () => { addRow(MORE); changed(); });
  remove.addEventListener("click", () => { [...grid.querySelectorAll("input")].slice(-FIELDS.length).forEach((input) => input.remove()); changed(); });
  box.addEventListener("input", changed);
  show();
  note.textContent = "Change a name or a value, or add a factor.";
  return { start() {}, stop() {} };
}
