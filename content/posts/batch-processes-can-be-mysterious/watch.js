// The reader watches a reactor. A batch of rubber runs, sample by sample, with the forecast of its
// quality; the reader stops it when something looks wrong. Then the rest of the batch appears, with
// the moment at which the monitoring model raised its alarm and what the laboratory found.
// Until touched, one batch follows the other.
//
// batches.json holds the measurements, the alarms and the forecasts: make_data.py makes it.

import { frame, redrawOn } from "/site-assets/js/plot.js";

const LENGTH = 200, SPEED = 18, PAUSE = 6000;  // samples in a batch, samples a second, ms before the next batch
const STORY = {  // what happened, and from which sample; the batches not named here were normal
  34: { from: 100, what: "At sample 100 an impurity came in with the feed" },
  37: { from: 0, what: "The feed carried an impurity from the start" },
};
const PANELS = [
  { key: "Conversion", y: [-3.2, 3], yTicks: [-2, 0, 2], yLabel: "Conversion [percentage points]" },
  { key: "CoolingTemp", y: [-0.35, 0.6], yTicks: [-0.2, 0, 0.2, 0.4], yLabel: "Cooling water [°C]" },
  { key: "forecast", y: [-7.5, 4], yTicks: [-6, -4, -2, 0, 2], yLabel: "Forecast of quality [standard deviations]" },
];
const against = (v) => `${Math.abs(v).toFixed(1)} standard deviations ${v < 0 ? "below" : "above"} normal`;

export default async function (box, { still }) {
  box.innerHTML = `
    ${PANELS.map(({ yLabel }) => `<canvas class="strip" role="img" aria-label="${yLabel} against samples, with the range of the normal batches shaded."></canvas>`).join("")}
    <div class="controls"><button type="button">Stop the batch</button><output></output></div>
    <p class="note"></p>`;
  const canvases = [...box.querySelectorAll("canvas")], button = box.querySelector("button"), clock = box.querySelector("output"), note = box.querySelector(".note");
  const { reactor } = await fetch(new URL("batches.json", import.meta.url)).then((r) => r.json());
  let turn = 0, at = still ? LENGTH : 0, over = still, touched = false, frameId = 0, before = 0, wait = 0;

  function draw() {
    const batch = reactor.batches[turn], seen = Math.max(1, Math.floor(at));
    PANELS.forEach(({ key, ...axes }, i) => {
      const last = i === PANELS.length - 1;
      const f = frame(canvases[i], { x: [0, LENGTH + 8], xTicks: [0, 50, 100, 150, 200], ...axes });
      const usual = reactor[key] ?? { low: Array(LENGTH).fill(-2), high: Array(LENGTH).fill(2) };
      const points = (values) => values.map((v, k) => [k + 1, v]);
      f.area([...points(usual.low), ...points(usual.high).reverse()], f.c.soft);
      if (over) f.line(points(batch[key]), f.c.muted, 1.5, [3, 3]);
      f.line(points(batch[key].slice(0, seen)), f.c.accent, 2.5);
      if (!over) f.dot(seen, batch[key][seen - 1], f.c.accent, 4);
      if (over && batch.alarm) {
        f.line([[batch.alarm, axes.y[0]], [batch.alarm, axes.y[1]]], f.c.ochre, 2);
        if (i === 1) f.text(batch.alarm, axes.y[0], `alarm at ${batch.alarm}`, f.c.ochre, "left", [6, -8]);
      }
      if (over && last) {
        f.dot(LENGTH + 4, batch.laboratory, f.c.ochre, 5);
        f.text(LENGTH + 4, batch.laboratory, "laboratory", f.c.ochre, "right", [-10, batch.laboratory < -4 ? 4 : 16]);
      }
    });
    clock.textContent = `Sample ${seen} of ${LENGTH}`;
    button.textContent = over ? "Next batch" : "Stop the batch";
    if (!over) note.textContent = `Batch ${turn + 1} of ${reactor.batches.length} is running. Zero is the average batch, and the shaded range holds the normal ones. Stop the batch when you no longer trust it.`;
  }

  function verdict() {
    const { id, alarm, laboratory } = reactor.batches[turn], seen = Math.floor(at), story = STORY[id], stopped = seen < LENGTH;
    const found = `The laboratory measured its quality: ${against(laboratory)}.`;
    if (!story) return `${stopped ? `You stopped it at sample ${seen}, but nothing was wrong: a false alarm.` : "Nothing was wrong with this batch."} ${found}`;
    const model = `the model raised its alarm at sample ${alarm}`;
    const you = !stopped ? `${model[0].toUpperCase()}${model.slice(1)}.`
      : seen < story.from ? `You stopped it at sample ${seen}, before anything had happened; ${model}.`
        : seen <= alarm ? `You stopped it at sample ${seen}, and were as fast as the model: ${model}.` : `You stopped it at sample ${seen}, and ${model}.`;
    return `${story.what}. ${you} ${found}`;
  }

  function end() {
    over = true;
    draw();
    note.textContent = verdict();
    if (!touched) wait = setTimeout(next, PAUSE);
  }
  function next() {
    clearTimeout(wait);
    turn = (turn + 1) % reactor.batches.length; at = 0; over = false; before = 0;
    run();
  }
  function step(now) {
    if (before) at = Math.min(LENGTH, at + (SPEED * Math.min(now - before, 100)) / 1000);
    before = now;
    if (at >= LENGTH) { frameId = 0; return end(); }
    draw();
    frameId = requestAnimationFrame(step);
  }
  function run() { if (!frameId && !over) { before = 0; frameId = requestAnimationFrame(step); } }

  button.addEventListener("click", () => {
    touched = true;
    note.setAttribute("aria-live", "polite");
    if (over) return next();
    cancelAnimationFrame(frameId); frameId = 0;
    end();
  });
  canvases.forEach((canvas) => redrawOn(canvas, draw));
  draw();
  if (still) note.textContent = verdict();
  return {
    start() { if (over && !touched && !still) wait = setTimeout(next, PAUSE); run(); },
    stop() { clearTimeout(wait); cancelAnimationFrame(frameId); frameId = 0; },
  };
}
