// Where two texts meet, topic by topic. Each row is a topic of the chapter's map. The bar's length
// is the number of terms the chapter has on it, and the filled part is the number that the textbook
// defines as the chapter does. The reader taps a topic to read what only the chapter has on it.
// Until touched, the topics take turns.
//
// map.json holds the topics and the counts: make_data.py makes it.

const TURN = 4200;  // ms on each topic, while they take turns

export default async function (box, { still }) {
  const map = await fetch(new URL("map.json", import.meta.url)).then((r) => r.json());
  const { topics } = map, most = Math.max(...topics.map((t) => t.terms));
  const row = (t, i) => `
    <button type="button" aria-pressed="false" data-topic="${i}">
      <span>${t.name}</span><i style="--terms: ${(t.terms / most).toFixed(3)}; --same: ${(t.same / t.terms).toFixed(3)}"></i><b>${t.same} of ${t.terms}</b>
    </button>`;
  box.innerHTML = `<div class="bars">${topics.map(row).join("")}</div><p class="note"></p>`;
  const note = box.querySelector(".note"), rows = [...box.querySelectorAll("button")];
  let touched = still, timer = 0, turn = -1;
  const overall = `The textbook defines ${map.same} of the chapter's ${map.terms} terms as the chapter does. Of the ${map.links} links between the terms, the two textbooks state ${map.backed}. Tap a topic.`;

  function choose(i) {
    rows.forEach((button, k) => button.setAttribute("aria-pressed", k === i));
    if (i === null) return void (note.textContent = overall);
    const t = topics[i];
    note.textContent = `${t.long}: the textbook defines ${t.same} of the ${t.terms} terms as the chapter does. `
      + (t.only.length ? `Only in the chapter, or said differently there: ${t.only.join(", ")}.` : "Nothing here is the chapter's alone.");
  }
  rows.forEach((button, i) => button.addEventListener("click", () => {
    touched = true;
    clearInterval(timer);
    note.setAttribute("aria-live", "polite");
    choose(i);
  }));
  choose(null);
  return {
    start() { clearInterval(timer); if (!touched) timer = setInterval(() => { turn = (turn + 1) % topics.length; choose(turn); }, TURN); },
    stop() { clearInterval(timer); },
  };
}
