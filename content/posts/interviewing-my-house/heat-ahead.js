// You are the controller. The reader draws when the heat pump makes its heat, hour by hour, with a
// finger across the bars; the room and the floor follow, and the price of the day with them. The
// aim is a comfortable room for less than a thermostat costs. Until touched, the thermostat's day
// flows into the best plan and back.
//
// The model is the one in the article's Python block, which also computes BEST: change them together.

import { clamp, drag, frame, redrawOn, scales } from "/site-assets/js/plot.js";

const HOURS = [...Array(24).keys()], LOW = 19, HIGH = 21, MOST = 4.3;  // °C, °C, kW
const outdoors = HOURS.map((h) => 3.5 + 4.5 * Math.cos((2 * Math.PI * (h - 15)) / 24));
const cop = outdoors.map((t) => (t < 2 ? 1.96 + ((t + 4) * 0.44) / 6 : 2.4 + ((t - 2) * 1.3) / 6));
const price = cop.map((c) => 0.37 / c);  // euro for a kWh of heat
const STEADY = [3.45, 3.41, 3.31, 3.14, 2.91, 2.65, 2.36, 2.07, 1.81, 1.57, 1.39, 1.28,
  1.23, 1.27, 1.37, 1.54, 1.77, 2.03, 2.32, 2.61, 2.87, 3.11, 3.29, 3.4];  // kW in each hour
const BEST = [0, 0, 1.52, 4.3, 3.46, 2.52, 2.53, 1.86, 2.08, 1.21, 1.86, 0.67,
  2.02, 0.25, 4.3, 4.3, 4.3, 4.3, 4.3, 4.3, 4.3, 4.3, 0.13, 0];
const RANGE = { heat: { x: [0, 24], y: [0, 5] }, room: { x: [0, 24], y: [17, 26] } };

// The room and the floor at the end of each hour, once every day is the same.
function temperatures(heat) {
  let floor = 20, room = 20;
  const day = [];
  for (let quarter = 0; quarter < 20 * 96; quarter++) {
    const hour = Math.floor(quarter / 4) % 24, up = 0.95 * (floor - room);
    [floor, room] = [floor + (heat[hour] - up) / 3.42 / 4, room + (up - 0.18 * (room - outdoors[hour]) + 0.45) / 2.6 / 4];
    if (quarter % 4 === 3) day[hour] = { room, floor };
  }
  return day;
}
const cost = (heat) => Math.round(100 * heat.reduce((sum, kw, h) => sum + kw * price[h], 0)) / 100;  // to the cent
const euro = (value) => `€${value.toFixed(2)}`, clock = (h) => `${String(h % 24).padStart(2, "0")}:00`;

export default function (box, { still }) {
  box.innerHTML = `
    <canvas class="bars" role="img" aria-label="Bars: the heat made in each hour of a day, coloured by what a kilowatt-hour of heat costs in that hour."></canvas>
    <canvas class="temps" role="img" aria-label="Lines: the temperature of the room and of the floor over the same day, with the comfortable range from 19 to 21 °C."></canvas>
    <div class="readout"><span>This day <b></b></span><span>Thermostat <b>${euro(cost(STEADY))}</b></span><span>Best plan <b>${euro(cost(BEST))}</b></span></div>
    <p class="note" aria-live="polite">Draw across the bars to choose when the heat pump works.</p>
    <div class="controls">
      <button type="button" aria-pressed="false">Thermostat</button>
      <button type="button" aria-pressed="false">Best plan</button>
    </div>`;
  const [bars, temps] = box.querySelectorAll("canvas"), note = box.querySelector(".note"), today = box.querySelector(".readout b");
  const plans = [...box.querySelectorAll("button")].map((button, i) => [button, [STEADY, BEST][i]]);
  let heat = [...(still ? BEST : STEADY)], frameId = 0, touched = still, began = 0, last = null;

  function draw() {
    const ticks = [0, 6, 12, 18, 24].map((h) => [h, h < 24 ? clock(h) : ""]);
    const day = temperatures(heat), low = Math.min(...price), high = Math.max(...price);
    const b = frame(bars, { ...RANGE.heat, xTicks: ticks, yTicks: [0, 1, 2, 3, 4], yLabel: "Heat made [kW]" });
    HOURS.forEach((h) => {
      const bar = [[h + 0.08, 0], [h + 0.08, heat[h]], [h + 0.92, heat[h]], [h + 0.92, 0]];
      b.area(bar, b.c.accent);  // cheap heat is teal; the dearer the hour, the more ochre on top
      b.ctx.globalAlpha = (price[h] - low) / (high - low);
      b.area(bar, b.c.ochre);
      b.ctx.globalAlpha = 1;
    });
    const t = frame(temps, { ...RANGE.room, xTicks: ticks, yTicks: [17, 19, 21, 23, 25], yLabel: "Temperature [°C]" });
    t.area([[0, LOW], [0, HIGH], [24, HIGH], [24, LOW]], t.c.soft);
    const line = (part) => [[0, day[23][part]], ...HOURS.map((h) => [h + 1, day[h][part]])];
    t.line(line("floor"), t.c.muted, 2, [5, 4]);
    t.line(line("room"), t.c.accent, 2.5);
    t.text(9, day[8].floor, "floor", t.c.muted, "left", [4, -8]);
    t.text(9, day[8].room, "room", t.c.accent, "left", [4, -8]);
    today.textContent = euro(cost(heat));
    plans.forEach(([button, plan]) => button.setAttribute("aria-pressed", heat.every((kw, h) => kw === plan[h])));
    return day;
  }

  function judge(day) {
    const rooms = day.map(({ room }) => room), coldest = Math.min(...rooms), warmest = Math.max(...rooms);
    const when = (value) => clock(rooms.indexOf(value) + 1), saved = cost(STEADY) - cost(heat);
    note.textContent = coldest < LOW - 0.05 ? `Too cold: ${coldest.toFixed(1)} °C at ${when(coldest)}. Make more heat, some hours before then.`
      : warmest > HIGH + 0.05 ? `Too warm: ${warmest.toFixed(1)} °C at ${when(warmest)}. Make less heat, some hours before then.`
        : Math.abs(saved) < 0.005 ? "The thermostat keeps the room at 19 °C all day, and makes most heat when heat is dearest."
          : saved > 0 ? `Comfortable all day, and ${euro(saved)} cheaper than the thermostat.`
            : `Comfortable all day, but ${euro(-saved)} dearer than the thermostat.`;
  }

  function touch() { touched = true; cancelAnimationFrame(frameId); frameId = 0; }
  function set(plan) { touch(); heat = [...plan]; judge(draw()); }

  function flow(now) {  // from the thermostat's day to the best plan and back
    const way = 0.5 - 0.5 * Math.cos((now - began) / 1500);
    heat = HOURS.map((h) => STEADY[h] + way * (BEST[h] - STEADY[h]));
    draw();
    frameId = requestAnimationFrame(flow);
  }

  // The bar under the finger takes its height; a fast stroke also sets the hours it jumped over.
  function paint(s, px, py) {
    const hour = clamp(Math.floor(s.ix(px)), 0, 23), kw = clamp(s.iy(py), 0, MOST), from = last ?? hour;
    for (let h = Math.min(from, hour); h <= Math.max(from, hour); h++) heat[h] = kw;
    last = hour;
    judge(draw());
  }
  drag(bars, {
    grab(px, py) {
      const s = scales(bars, RANGE.heat);
      return px > s.px(0) && px < s.px(24) && py < s.py(0) + 8 ? s : null;
    },
    move(s, px, py) { touch(); paint(s, px, py); },
    drop() { last = null; },
  });
  bars.addEventListener("click", (event) => { touch(); last = null; paint(scales(bars, RANGE.heat), event.offsetX, event.offsetY); last = null; });
  plans.forEach(([button, plan]) => button.addEventListener("click", () => set(plan)));
  redrawOn(bars, draw);
  const day = draw();
  if (still) judge(day);
  return {
    start() { if (!frameId && !touched) { began = performance.now(); frameId = requestAnimationFrame(flow); } },
    stop() { if (!touched) { cancelAnimationFrame(frameId); frameId = 0; } },
  };
}
