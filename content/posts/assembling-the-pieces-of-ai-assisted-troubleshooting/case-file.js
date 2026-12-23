// Years of shift logs, searched twice: as the words were written, and with the terms unified. One
// event, a fermenter that foams over, was written down seven times in seven ways; two other entries
// share some of its words. Searched as written, a phrase finds the one entry that used it. With the
// terms unified, each entry carries the equipment and the event it is about, whatever it called them,
// and the search finds all seven: with the fixes that were tried, also those that did not work.
// Below it, three first hypotheses: for each, the entry that argues against it, and the cheapest
// check that could rule it out. The log is made up. Until touched, three ways to say the one event
// take turns in the search box, as written: each finds one entry, and never the same one.

const TURN = 3600;  // ms on each search, while they take turns
const EQUIPMENT = { "FV-02": ["fv-02", "fermenter 2", "fermentor 2", "fermentor #2", "f2"], "FV-03": ["fv-03", "fermenter 3"] };
const EVENT = {
  "foam-over": ["overflow", "foaming", "foam-over", "foamed over", "foam", "schuimvorming", "product in the exhaust line"],
  "seal leak": ["seal leak"],
};
const LOG = [
  { day: "14 March 2021", from: "Shift log", text: "FV-02 overflow at 03:10, about 400 L lost.", about: ["FV-02", "foam-over"], fix: "Lowered the fill level", worked: false },
  { day: "2 September 2021", from: "Incident report", text: "Foaming on fermenter 2 during the fed-batch phase.", about: ["FV-02", "foam-over"], fix: "Doubled the antifoam dose", worked: false },
  { day: "19 January 2022", from: "Shift log", text: "Foam-over F2, vent filter wet.", about: ["FV-02", "foam-over"], fix: "Replaced the vent filter", worked: false },
  { day: "5 May 2022", from: "Shift log", text: "FV-03 overflow of the cleaning tank during rinsing.", about: ["FV-03", "tank overflow"], fix: "Closed a valve left open", worked: true },
  { day: "7 June 2022", from: "Maintenance note", text: "Fermentor #2: product in the exhaust line.", about: ["FV-02", "foam-over"], fix: "Cleaned the exhaust line", worked: false },
  { day: "23 November 2022", from: "Shift log", text: "Schuimvorming fermentor 2, nachtploeg.", about: ["FV-02", "foam-over"], fix: "Cut the air flow by 20%: no foam, but less yield", worked: false },
  { day: "12 February 2023", from: "Maintenance note", text: "Fermenter 2 agitator seal leak.", about: ["FV-02", "seal leak"], fix: "Replaced the seal", worked: true },
  { day: "11 April 2023", from: "Incident report", text: "FV-02 high-level alarm, foam in the vent.", about: ["FV-02", "foam-over"], fix: "Cleaned the antifoam probe: it was coated", worked: true },
  { day: "30 August 2024", from: "Shift log", text: "F2 foamed over again, after a change of yeast extract lot.", about: ["FV-02", "foam-over"], fix: "Cleaned the antifoam probe again, and noted the lot", worked: true },
];
const SEARCHES = ["FV-02 overflow", "foaming on fermenter 2", "foam-over F2"];
const THE_EVENT = ["FV-02", "foam-over"], TIMES = LOG.filter(({ about }) => THE_EVENT.every((term) => about.includes(term))).length;
const HYPOTHESES = [
  { name: "It needs more antifoam", against: "2 September 2021: the antifoam dose was doubled, and in January it foamed over again.", check: "look at the antifoam probe. A coated probe never asks for antifoam, whatever the dose. Ten minutes, and no downtime." },
  { name: "The air flow is too high", against: "23 November 2022: 20% less air stopped the foam, and cost yield. That treats the symptom.", check: "one query to the historian: the air flow in the hour before each of the seven events, beside seven good batches." },
  { name: "The fermenter is too full", against: "14 March 2021: the fill level was lowered, and in September it foamed over again.", check: "one query to the historian: the level at the start of each of the seven events." },
];

const words = (text) => text.toLowerCase().split(/[^a-z0-9#-]+/).filter(Boolean);
// As written: an entry is found when it holds every word of the search.
const asWritten = (query) => LOG.filter(({ text }) => { const held = words(text); return words(query).length > 0 && words(query).every((word) => held.includes(word)); });
// Unified: the search is first read as equipment and events, whatever name it uses for them.
function meant(query) {
  const said = ` ${query.toLowerCase()} `, named = (names) => names.some((name) => said.includes(name));
  return [...Object.entries(EQUIPMENT), ...Object.entries(EVENT)].filter(([, names]) => named(names)).map(([term]) => term);
}
// A search that names nothing known, or finds nothing that way, is done on its words.
function unified(query) {
  const terms = meant(query), found = LOG.filter(({ about }) => terms.every((term) => about.includes(term)));
  return terms.length && found.length ? { found, terms } : { found: asWritten(query), terms: [] };
}

export default function (box, { still }) {
  box.innerHTML = `
    <div class="controls search"><label for="case-search">Search the log</label><input id="case-search" type="search" value="${SEARCHES[0]}" autocomplete="off"></div>
    <div class="controls tries"><span>Or try:</span>${SEARCHES.map((text) => `<button type="button" class="quiet try">${text}</button>`).join("")}</div>
    <div class="controls tries"><button type="button" aria-pressed="true" data-how="written">As written</button><button type="button" aria-pressed="false" class="hint" data-how="unified">Terms unified</button></div>
    <p class="ask"></p>
    <ol class="log"></ol>
    <div class="controls doubt"><span>Your first hypothesis:</span>${HYPOTHESES.map(({ name }) => `<button type="button" aria-pressed="false">${name}</button>`).join("")}</div>
    <p class="note"></p>`;
  const input = box.querySelector("input"), list = box.querySelector(".log"), ask = box.querySelector(".ask"), note = box.querySelector(".note");
  const [written, joined] = box.querySelectorAll("[data-how]"), doubts = [...box.querySelectorAll(".doubt button")];
  let how = still ? "unified" : "written", touched = still, timer = 0, turn = 0;

  function show() {
    const query = input.value.trim(), { found, terms } = how === "unified" ? unified(query) : { found: asWritten(query), terms: [] };
    const right = found.filter(({ about }) => THE_EVENT.every((term) => about.includes(term))).length, other = found.length - right;
    written.setAttribute("aria-pressed", how === "written");
    joined.setAttribute("aria-pressed", how === "unified");
    list.replaceChildren(...found.map(({ day, from, text, fix, worked }) => {
      const item = document.createElement("li");
      item.innerHTML = `<small></small><q></q><span class="${worked ? "worked" : "failed"}"></span>`;
      const [when, said, tried] = item.children;
      when.textContent = `${day} · ${from}`; said.textContent = text; tried.textContent = `${fix}. ${worked ? "It worked." : "It did not last."}`;
      return item;
    }));
    const read = terms.length ? ` Read as: ${terms.join(" + ")}.` : "";
    // While the figure plays, the list never gets shorter: the text under the figure stays where it is.
    list.style.minHeight = touched ? "" : `${Math.max(parseFloat(list.style.minHeight) || 0, Math.ceil(list.getBoundingClientRect().height))}px`;
    ask.textContent = !query ? "Type what you are looking for."
      : `Found ${right} of the ${TIMES} times that fermenter 2 foamed over${other ? `, and ${other} ${other === 1 ? "entry" : "entries"} about something else` : ""}.${read}`
        + (right === TIMES ? " Of the seven fixes tried, two worked, and both were the antifoam probe: pull its data first." : "");
  }
  function doubt(k) {
    doubts.forEach((button, i) => button.setAttribute("aria-pressed", i === k));
    const { against, check } = HYPOTHESES[k];
    note.textContent = `The log argues against it. ${against} The cheapest check that could rule it out: ${check}`;
  }
  function touch() { touched = true; clearInterval(timer); joined.classList.remove("hint"); ask.setAttribute("aria-live", "polite"); note.setAttribute("aria-live", "polite"); }

  input.addEventListener("input", () => { touch(); show(); });
  box.querySelectorAll(".try").forEach((button) => button.addEventListener("click", () => { touch(); input.value = button.textContent; show(); }));
  written.addEventListener("click", () => { touch(); how = "written"; show(); });
  joined.addEventListener("click", () => { touch(); how = "unified"; show(); });
  doubts.forEach((button, k) => button.addEventListener("click", () => { touch(); doubt(k); }));
  show();
  if (still) doubt(0);
  else note.textContent = "Name a first hypothesis, and the log answers.";
  return {
    start() { clearInterval(timer); if (!touched) timer = setInterval(() => { turn = (turn + 1) % SEARCHES.length; input.value = SEARCHES[turn]; show(); }, TURN); },
    stop() { clearInterval(timer); },
  };
}
