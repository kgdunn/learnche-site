// The same idea under two names. On the left, five terms as the chapter names them; on the right,
// what another textbook calls the same five ideas, in another order. The reader taps a term and
// then its other name. A pair that matches lines up on one row. A search for shared words would
// find none of the five: the graph finds them, because it keeps each idea's other names.
// Until touched, a light walks down the terms; it never gives a pair away.
//
// map.json holds the pairs and the counts: make_data.py makes it.

const START = [2, 4, 0, 3, 1];  // the row on which each pair's other name stands at first
const HINT = 1500;  // ms on each term, while the light walks

export default async function (box, { still }) {
  const map = await fetch(new URL("map.json", import.meta.url)).then((r) => r.json());
  const pairs = map.pairs, rows = [...START];  // rows[k]: the row of pair k's other name
  const button = (side, k, text) => `<button type="button" class="${side}" data-pair="${k}" aria-pressed="false">${text}</button>`;
  box.innerHTML = `
    <div class="pairs">
      <p>My chapter says</p><p>The textbook says</p>
      ${pairs.map(([term], k) => button("mine", k, term)).join("")}${pairs.map(([, other], k) => button("theirs", k, other)).join("")}
    </div>
    <p class="note"></p>
    <div class="controls"><button type="button" class="quiet">Show me</button></div>`;
  const mine = [...box.querySelectorAll(".mine")], theirs = [...box.querySelectorAll(".theirs")];
  const note = box.querySelector(".note"), show = box.querySelector(".quiet");
  const matched = new Set();
  let chosen = null, touched = still, timer = 0, lit = 0;

  function draw() {
    mine.forEach((term, k) => {
      term.style.gridRow = k + 2;
      term.setAttribute("aria-pressed", chosen === k);
      term.classList.toggle("found", matched.has(k));
      term.classList.toggle("hint", !touched && lit === k);
      term.disabled = matched.has(k);
    });
    theirs.forEach((other, k) => {
      other.style.gridRow = rows[k] + 2;
      other.classList.toggle("found", matched.has(k));
      other.disabled = matched.has(k);
    });
    show.hidden = matched.size === pairs.length;
  }
  function pair(k) {  // put pair k's other name on the term's row; the name that stood there takes its place
    const there = rows.indexOf(k);
    [rows[k], rows[there]] = [k, rows[k]];
    matched.add(k);
  }
  const done = () => `Five ideas, each under two names: a search for the chapter's own words finds none of them in the textbook. The graph keeps an idea's other names, and ${map.renamed} of the chapter's ${map.terms} terms turned up under one.`;
  function touch() { touched = true; clearInterval(timer); note.setAttribute("aria-live", "polite"); }

  mine.forEach((term, k) => term.addEventListener("click", () => {
    touch();
    chosen = k;
    note.textContent = `"${pairs[k][0]}": which name on the right is the same idea?`;
    draw();
  }));
  theirs.forEach((other, k) => other.addEventListener("click", () => {
    touch();
    if (chosen === null) note.textContent = "First tap a term on the left.";
    else if (chosen !== k) note.textContent = `Not the same idea as "${pairs[chosen][0]}". Try another name.`;
    else {
      pair(k);
      chosen = null;
      note.textContent = matched.size === pairs.length ? done() : `Yes: the chapter's "${pairs[k][0]}" is the textbook's "${pairs[k][1]}". ${pairs.length - matched.size} to go.`;
    }
    draw();
  }));
  show.addEventListener("click", () => {
    touch();
    pairs.forEach((_, k) => { if (!matched.has(k)) pair(k); });
    chosen = null;
    note.textContent = done();
    draw();
  });

  if (still) { pairs.forEach((_, k) => pair(k)); note.textContent = done(); }
  else note.textContent = "Tap a term on the left, then the name on the right that means the same.";
  draw();
  return {
    start() { clearInterval(timer); if (!touched) timer = setInterval(() => { lit = (lit + 1) % pairs.length; draw(); }, HINT); },
    stop() { clearInterval(timer); },
  };
}
