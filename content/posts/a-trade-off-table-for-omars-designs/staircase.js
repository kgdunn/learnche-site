// The OMARS trade-off table, cell by cell. Runs go down the side and factors across; each cell says
// the largest model that the runs can fit, and the runs left over to test it. The reader taps a cell,
// and under the table its runs appear as dots: mirror pairs and a centre run. The pairs fold onto each
// other, because a run and its mirror image look the same to every second-order term; what is left is
// the number of terms that the runs can tell apart. Until touched, the figure walks down one column.
//
// omars.json holds the table: make_data.py makes it.

const WALK = [15, 17, 21, 25, 27, 9, 13], WALKED = 4, TURN = 5500;  // run counts, in the column of 4 factors; ms each
const TOP = 12, MIRROR = 34, SLOTS = 62;  // heights in the drawing: a run, its mirror image, the terms

export default async function (box, { still }) {
  const { table } = await fetch(new URL("omars.json", import.meta.url)).then((r) => r.json());
  const { factors, rows } = table;
  const first = factors.map((_, j) => rows.findIndex(({ cells }) => cells[j]?.tag === "Full"));  // the frontier
  const cellButton = (cell, i, j) => `
    <td><button type="button" aria-pressed="false" class="${cell.tag.toLowerCase()}${first[j] === i ? " frontier" : ""}" data-at="${i},${j}"
      aria-label="${rows[i].runs} runs, ${factors[j]} factors: ${cell.tag}, ${cell.spare} spare">${cell.tag} ${cell.spare}${cell.mark ? `<small>${cell.mark}</small>` : ""}</button></td>`;
  box.innerHTML = `
    <table class="staircase">
      <thead><tr><th scope="col">Runs</th>${factors.map((k, j) => `<th scope="col">${k}${j ? "" : " factors"}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(({ runs, cells }, i) => `<tr><th scope="row">${runs}</th>${cells.map((cell, j) => (cell ? cellButton(cell, i, j) : "<td></td>")).join("")}</tr>`).join("")}</tbody>
    </table>
    <svg class="fold" viewBox="0 0 360 92" role="img"></svg>
    <p class="note"></p>`;
  const svg = box.querySelector("svg"), note = box.querySelector(".note"), buttons = [...box.querySelectorAll("tbody button")];
  let touched = still, timer = 0, folding = 0, turn = 0;

  // A foldover of n runs in k factors: its mirror pairs, and the terms that its distinct rows can tell apart.
  function count(n, k) {
    const centre = n % 2 ? 1 : 2, pairs = (n - centre) / 2, quadratic = 1 + k, interactions = (k * (k - 1)) / 2;
    return { centre, pairs, distinct: pairs + 1, quadratic, interactions, second: quadratic + interactions, all: quadratic + interactions + k };
  }

  function draw(n, k) {
    const { centre, pairs, distinct, quadratic, second } = count(n, k);
    const step = Math.min(22, 340 / Math.max(distinct, second)), x = (i) => 10 + step * (i + 0.5);
    const radius = Math.min(6.5, step * 0.36), side = Math.min(14, step * 0.74);
    const dot = (i, mirror, kind = "") => `<circle class="run${kind}${mirror ? " mirror" : ""}" cx="${x(i)}" cy="${mirror ? MIRROR : TOP}" r="${radius}"/>`;
    const dots = Array.from({ length: pairs }, (_, i) => dot(i, false) + dot(i, true));
    dots.push(dot(pairs, false, " centre"), centre === 2 ? dot(pairs, true, " centre") : "");
    const slots = Array.from({ length: second }, (_, i) =>
      `<rect class="${i < distinct ? "paid" : "missing"}" x="${x(i) - side / 2}" y="${SLOTS - side / 2}" width="${side}" height="${side}" rx="2"/>`);
    const edges = [1, quadratic].map((i) => `<path d="M${x(i) - step / 2} ${SLOTS - 11}v22"/>`);
    const label = (from, to, text) => `<text x="${(x(from) + x(to)) / 2}" y="${SLOTS + 24}">${text}</text>`;
    svg.innerHTML = [...dots, ...slots, ...edges, label(1, k, "quadratics"), label(quadratic, second - 1, "interactions")].join("");
    svg.setAttribute("aria-label", `${n} runs as dots: ${pairs} mirror pairs and ${centre} at the centre. Below them a square for each of ${second} terms, of which ${Math.min(distinct, second)} are filled.`);
  }

  function words(n, k, cell) {
    const { centre, pairs, distinct, quadratic, interactions, second, all } = count(n, k);
    const open = `${n} runs in ${k} factors, as ${pairs} mirror pairs and ${centre === 1 ? "a centre run" : "2 centre runs"}. The two runs of a pair look the same to every second-order term, so ${distinct} distinct rows are left.`;
    const known = { DSD: " The definitive screening design has this many runs.", BBD: " The Box-Behnken design has this many runs." }[cell.mark] ?? "";
    if (cell.tag === "Full") return `${open} That is enough for all ${second}: the intercept, ${k} quadratics and ${interactions} interactions. Full, with ${cell.spare} spare runs.${known}`;
    if (cell.tag === "Satd") return `${open} The intercept and the ${k} quadratics take them all. Satd: main effects and quadratics, with no spare run to test them. Full needs ${cell.full} runs.${known}`;
    const still15 = n >= all ? ` That is ${n === all ? "as many runs as" : "more runs than"} the ${all} terms of the full model, and still it cannot be fitted.` : "";
    return `${open} The intercept and the ${k} quadratics take ${quadratic}, which leaves ${distinct - quadratic} of the ${interactions} interactions.${still15} Quad: main effects and quadratics, with ${cell.spare} spare runs. Full needs ${cell.full} runs.${known}`;
  }

  function choose(i, j) {
    const cell = rows[i].cells[j], n = rows[i].runs, k = factors[j];
    buttons.forEach((button) => button.setAttribute("aria-pressed", button.dataset.at === `${i},${j}`));
    clearTimeout(folding);
    svg.classList.toggle("folded", still);
    draw(n, k);
    if (!still) folding = setTimeout(() => svg.classList.add("folded"), 900);  // first the runs, then the fold
    note.textContent = words(n, k, cell);
  }
  const walk = () => choose(rows.findIndex(({ runs }) => runs === WALK[turn]), factors.indexOf(WALKED));

  buttons.forEach((button) => button.addEventListener("click", () => {
    touched = true;
    clearInterval(timer);
    note.setAttribute("aria-live", "polite");
    choose(...button.dataset.at.split(",").map(Number));
  }));
  walk();
  return {
    start() { clearInterval(timer); if (!touched) timer = setInterval(() => { turn = (turn + 1) % WALK.length; walk(); }, TURN); },
    stop() { clearInterval(timer); },
  };
}
