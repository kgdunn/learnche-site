// Plan the spaced version of a 3-day course. Two lanes on one time axis: the 3 days in a row, and
// the same course as sessions of 3 hours with a task in each gap and a deliverable at the end.
// The reader sets the sessions, the gap and the wait for the assessment; the bars glide to the new
// plan, and the figure writes the request to send to the trainer, ready to copy.
// Until the reader takes it, the figure steps through a few plans by itself.

const COURSE = 21, SESSION = 3;  // hours of class in the 3-day course, and in one spaced session
const SLIDERS = [  // name, lowest, highest, where it starts, and what it says while the reader holds it
  ["Sessions of 3 hours", 3, 6, 5, "The hours in class. The rest of the 21 hours becomes tasks between the sessions."],
  ["Weeks apart", 1, 4, 1, "The gap between two sessions: the time for a task on your own cases."],
  ["Weeks to the assessment", 2, 16, 6, "How long after the last session each person hands in the deliverable."],
];
const PLANS = [[5, 1, 6], [5, 2, 6], [6, 1, 8], [4, 2, 4]];  // what the figure shows by itself: sessions, weeks apart, weeks to the assessment
const weeks = (count) => (count === 1 ? "week" : `${count} weeks`);

// The request to the trainer: the article's three changes, with the reader's numbers.
function request(sessions, apart, wait) {
  return `Please run this course as ${sessions} sessions of ${SESSION} hours, one every ${weeks(apart)}: `
    + `${SESSION * sessions} hours of contact in place of ${COURSE}. `
    + `Set a task between the sessions, on our own cases, for the other ${COURSE - SESSION * sessions} hours. `
    + `Assess each person on a deliverable ${weeks(wait)} after the last session, not with a questionnaire on the day.`;
}

export default function (box, { still }) {
  const most = SLIDERS[0][2], ticks = [...Array(21).keys()].map((k) => 2 * k);  // week 0, 2, ... 40
  box.innerHTML = `
    <div class="plan${still ? "" : " glide"}" role="img" aria-label="Two timelines in weeks: three days in a row, and the same course as spaced sessions">
      <span>3 days in a row, then a questionnaire</span>
      <div class="lane">${"<i></i>".repeat(3)}<b></b></div>
      <span>Spaced: a session, a task in the gap, and a deliverable at the end</span>
      <div class="lane">${"<u></u>".repeat(most - 1)}${"<i></i>".repeat(most)}<b></b></div>
      <div class="weeks">${ticks.map((week) => `<span>${week || "week 0"}</span>`).join("")}</div>
    </div>
    <div class="gauges">
      ${SLIDERS.map(([name, low, high, value, hint], k) => `<label for="plan-${k}">${name}</label><input id="plan-${k}" type="range" min="${low}" max="${high}" value="${value}" data-hint="${hint}"><b></b>`).join("")}
    </div>
    <p class="ask" aria-live="off"></p>
    <div class="controls"><button type="button">Copy the request</button></div>`;
  const [massed, spaced] = box.querySelectorAll(".lane"), sliders = [...box.querySelectorAll("input")], values = box.querySelectorAll(".gauges b");
  const ask = box.querySelector(".ask"), copy = box.querySelector("button"), labels = box.querySelectorAll(".weeks span");
  let timer = 0, touched = false, shown = 0;

  function draw() {
    const [sessions, apart, wait] = sliders.map((slider) => +slider.value), last = (sessions - 1) * apart, span = last + wait;
    const at = (element, week, width) => { element.style.left = `${(100 * week) / span}%`; if (width) element.style.width = `${(100 * width) / span}%`; };
    massed.querySelectorAll("i").forEach((day, k) => at(day, k / 5));  // Monday, Tuesday, Wednesday of week 0
    at(massed.querySelector("b"), 3 / 5);
    spaced.querySelectorAll("i").forEach((session, k) => { session.hidden = k >= sessions; at(session, Math.min(k, sessions - 1) * apart); });
    spaced.querySelectorAll("u").forEach((gap, k) => { gap.hidden = k >= sessions - 1; at(gap, Math.min(k, sessions - 2) * apart, apart); });
    at(spaced.querySelector("b"), span);
    const every = span <= 12 ? 2 : span <= 24 ? 4 : 8;
    labels.forEach((label, k) => { label.hidden = ticks[k] % every > 0 || ticks[k] > span; at(label, Math.min(ticks[k], span)); });
    sliders.forEach((slider, k) => { values[k].textContent = slider.value; });
    ask.textContent = request(sessions, apart, wait);
  }
  function touch() {
    touched = true;
    clearInterval(timer); timer = 0;
    ask.ariaLive = "polite";  // quiet while the figure plays by itself
  }
  sliders.forEach((slider) => slider.addEventListener("input", () => { touch(); draw(); }));
  copy.addEventListener("click", async () => {
    touch();
    try { await navigator.clipboard.writeText(ask.textContent); copy.textContent = "Copied"; }
    catch { getSelection().selectAllChildren(ask); copy.textContent = "Selected: copy it from here"; }  // no clipboard: leave the text selected
    setTimeout(() => { copy.textContent = "Copy the request"; }, 2000);
  });
  draw();
  return {
    start() {
      if (timer || touched || still) return;
      timer = setInterval(() => { shown = (shown + 1) % PLANS.length; PLANS[shown].forEach((value, k) => { sliders[k].value = value; }); draw(); }, 2600);
    },
    stop() { clearInterval(timer); timer = 0; },
  };
}
