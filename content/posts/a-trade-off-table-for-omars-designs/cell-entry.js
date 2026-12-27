// What should a cell of the trade-off table say? One column of it, three factors, with a row for each
// run count. The reader picks a candidate for the number in the cell, and the column fills with what
// that candidate would print: as a bar, a number, and the reason it fails or works. The values are the
// best that any OMARS design of each size reaches. Until touched, the candidates take turns.
//
// omars.json holds the numbers: make_data.py makes it.

const TERMS = ["main effect", "interaction", "quadratic"], TURN = 5500;  // ms for each candidate

export default async function (box, { still }) {
  const { column, table } = await fetch(new URL("omars.json", import.meta.url)).then((r) => r.json());
  const { runs, sizes } = column, marks = Object.fromEntries(table.rows.map((row) => [row.runs, row.cells[0]?.mark]));
  const one = (make) => runs.map((n, i) => [make(n, i)]);
  const range = (values, digits) => `${Math.min(...values).toFixed(digits)} to ${Math.max(...values).toFixed(digits)}`;
  const largest = (values) => Math.max(...values);
  const rises = column.entangled.flatMap((r, i, all) => (i && r > all[i - 1] ? [i] : []));  // worse than with 2 runs fewer
  let size = sizes.indexOf(1), current = still ? 3 : 0, touched = still, timer = 0;

  const CANDIDATES = [
    {
      name: "Resolution", heads: ["The largest correlation between a main effect and any other term"],
      rows: () => one(() => ({ share: 0, text: "0" })),
      verdict: () => "Every cell says the same. In an OMARS design the main effects are clear of each other and of every second-order term, at every size, so resolution has nothing to tell apart.",
    }, {
      name: "D-optimality", heads: ["D: how precisely the coefficients are known together. Higher is better"],
      rows: () => one((n, i) => ({ share: column.D[i] / largest(column.D), text: column.D[i].toFixed(1), extra: `÷ ${n} runs = ${(column.D[i] / n).toFixed(2)}` })),
      verdict: () => `It grows with every run. Divide it by the run count, and every cell says ${range(column.D.map((d, i) => d / runs[i]), 2)}: the number mostly restates the run count.`,
    }, {
      name: "I-optimality", heads: ["I: the average variance of a prediction. Lower is better"],
      rows: () => one((n, i) => ({ share: column.I[i] / largest(column.I), text: column.I[i].toFixed(2), extra: `× ${n} runs = ${(column.I[i] * n).toFixed(1)}` })),
      verdict: () => `It shrinks with every run. Multiply it by the run count, and every cell says ${range(column.I.map((v, i) => v * runs[i]), 1)}: again, mostly the run count.`,
    }, {
      name: "Entanglement", heads: ["The largest correlation between two second-order terms. Lower is better"],
      rows: () => one((n, i) => ({ share: column.entangled[i], text: column.entangled[i].toFixed(2), flag: rises.includes(i) })),
      verdict: () => `More runs can make it worse: ${rises.map((i) => `from ${runs[i - 1]} to ${runs[i]} runs it rises from ${column.entangled[i - 1].toFixed(2)} to ${column.entangled[i].toFixed(2)}`).join(", and ")}.`,
    }, {
      name: "Power", heads: ["Main effect", "Interaction", "Quadratic"],
      rows: () => runs.map((n, i) => TERMS.map((term) => {
        const power = column.power[term][size][i];
        return power === null ? { share: 0, text: "no fit" } : { share: power, text: power.toFixed(2) };
      })),
      verdict: () => `Three numbers for each cell, and all three change with the effect you hope to find: here ${sizes[size]} times the noise, tested at the 5% level. The two smallest sizes cannot fit the interactions at all.`,
    }, {
      name: "Fit and spare runs", heads: ["The largest model the runs can fit, and the runs left over to test it"],
      rows: () => one((n, i) => ({ share: column.fit[i].spare / largest(column.fit.map((f) => f.spare)), text: `${column.fit[i].tag} ${column.fit[i].spare}`, kind: column.fit[i].tag })),
      verdict: () => "This is what the table prints. Quad fits the main effects and the quadratics, and Full fits every two-factor interaction as well. The fit never gets worse as runs are added, and within one fit the spare runs only grow.",
    },
  ];

  const meter = '<td><div class="meter"><span><i></i></span><b></b><small></small></div></td>';
  box.innerHTML = `
    <div class="controls">${CANDIDATES.map(({ name }) => `<button type="button" aria-pressed="false">${name}</button>`).join("")}</div>
    <table class="cells">
      <thead><tr></tr></thead>
      <tbody>${runs.map((n) => `<tr><th scope="row">${n}${marks[n] ? ` <small>${marks[n]}</small>` : ""}</th>${meter.repeat(TERMS.length)}</tr>`).join("")}</tbody>
    </table>
    <div class="controls" hidden>
      <label for="cell-entry-size">Effect to find</label>
      <input id="cell-entry-size" type="range" min="0" max="${sizes.length - 1}" step="1" value="${size}" data-hint="The size of the effect you hope to find, as a multiple of the noise. Every number in the column follows it.">
      <output for="cell-entry-size"></output>
    </div>
    <p class="note"></p>`;
  const buttons = [...box.querySelectorAll(".controls button")], head = box.querySelector("thead tr"), note = box.querySelector(".note");
  const rowsOf = [...box.querySelectorAll("tbody tr")], slider = box.querySelector("input"), sizeBox = slider.parentElement;

  function show(index) {
    current = index;
    const candidate = CANDIDATES[index], values = candidate.rows(), single = candidate.heads.length === 1;
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", i === index));
    head.innerHTML = `<th scope="col">Runs</th>${candidate.heads.map((text) => `<th scope="col"${single ? ` colspan="${TERMS.length}"` : ""}>${text}</th>`).join("")}`;
    rowsOf.forEach((row, i) => {
      row.classList.toggle("worse", Boolean(values[i][0].flag));
      [...row.querySelectorAll("td")].forEach((cell, j) => {
        const value = values[i][j];
        cell.hidden = !value;
        cell.colSpan = single ? TERMS.length : 1;
        if (!value) return;
        cell.dataset.kind = value.kind ?? "";
        cell.querySelector("i").style.width = `${100 * value.share}%`;
        cell.querySelector("b").textContent = value.text;
        cell.querySelector("small").textContent = value.extra ?? (value.flag ? "worse" : "");
      });
    });
    sizeBox.hidden = candidate.name !== "Power";
    box.querySelector("output").textContent = `${sizes[size]} × the noise`;
    note.textContent = candidate.verdict();
  }

  function touch() { touched = true; clearInterval(timer); note.setAttribute("aria-live", "polite"); }
  buttons.forEach((button, i) => button.addEventListener("click", () => { touch(); show(i); }));
  slider.addEventListener("input", () => { touch(); size = Number(slider.value); show(current); });
  show(current);
  return {
    start() { clearInterval(timer); if (!touched) timer = setInterval(() => show((current + 1) % CANDIDATES.length), TURN); },
    stop() { clearInterval(timer); },
  };
}
