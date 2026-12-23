// Follow one pipe across four plant drawings, then see the four as one space. Each drawing shows a
// piece of the chilled-water line; where the line leaves the sheet, a flag names the next sheet.
// The reader hops from flag to flag, as an engineer does with paper. The last step puts the four
// pieces in one space, where a fifth drawing's unit turns out to stand next to the first.
// The plant is the made-up chocolate factory of the article's video: its sheet numbers, its 28 m
// of pipe and its 3 m. Until touched, the figure walks the pipe by itself.

const TURN = 3200, REST = 7000;  // ms on each drawing, and on the last view, while it plays by itself

// A point in the plant (x along the building, y towards the viewer, z up, in metres) on the page:
// x runs to the right, depth runs down and to the left, and heights are drawn taller than they are.
const place = (x, y, z = 0) => [58 + x * 8.4 - y * 4.2, 124 + y * 5.6 - z * 12.5];
const corners = (points) => points.map((p) => place(...p).map((v) => v.toFixed(1)).join(",")).join(" ");
const line = (points, kind) => `<polyline class="${kind}" points="${corners(points)}"/>`;
// A unit as a box: the two walls and the roof that one sees.
function box(x, y, long, deep, high, kind = "") {
  const end = [[x + long, y, 0], [x + long, y + deep, 0], [x + long, y + deep, high], [x + long, y, high]];
  const front = [[x, y + deep, 0], [x + long, y + deep, 0], [x + long, y + deep, high], [x, y + deep, high]];
  const roof = [[x, y, high], [x + long, y, high], [x + long, y + deep, high], [x, y + deep, high]];
  return `<g class="unit ${kind}"><polygon points="${corners(end)}"/><polygon points="${corners(front)}"/><polygon class="roof" points="${corners(roof)}"/></g>`;
}
// A name beside the drawing, with a thin line to the thing it names, and the number of its drawing.
function name(text, sheet, px, py, to, kind = "") {
  const [a, b] = place(...to), wide = text.length * 5.2 + 8;
  return `<path class="lead" d="M${px + wide / 2} ${py + (b > py ? 5 : -11)}L${a.toFixed(1)} ${b.toFixed(1)}"/><text class="name ${kind}" x="${px}" y="${py}">${text}</text>
    <g class="sheet-tag"><rect x="${px + wide}" y="${py - 10}" width="19" height="13" rx="2"/><text x="${px + wide + 9.5}" y="${py}">${sheet}</text></g>`;
}
const mark = (text, x, y, z, kind) => { const [a, b] = place(x, y, z); return `<text class="${kind}" x="${a}" y="${b}">${text}</text>`; };

// Drawn from the back of the building to the front, so that what is nearer covers what is behind it.
const SPACE = `
  <polygon class="ground" points="${corners([[0, 0], [34, 0], [34, 10], [0, 10]])}"/>
  <polygon class="outdoors" points="${corners([[0, 0], [8, 0], [8, 10], [0, 10]])}"/>
  ${box(1.5, 1.5, 4, 3, 2.4)}${box(20, 2, 12, 2, 1.5)}
  ${line([[5.5, 3, 0.6], [7, 3, 0.6], [7, 3, 3.2], [29, 3, 3.2], [29, 3, 1.5]], "water")}
  ${line([[15.5, 3, 3.2], [15.5, 7.5, 3.2], [15.5, 7.5, 1.4]], "branch")}${line([[19.5, 3, 3.2], [19.5, 7.5, 3.2], [19.5, 7.5, 1.8]], "branch")}
  ${box(14.5, 6.5, 2, 2, 1.4, "far")}${box(18.5, 6.5, 2, 2, 1.8, "far")}
  <polygon class="wall" points="${corners([[8, 0, 0], [8, 10, 0], [8, 10, 4.2], [8, 0, 4.2]])}"/>
  ${box(9.5, 6, 3, 2.6, 2, "hot")}
  ${line([[11, 7.3, 2], [11, 7.3, 3], [6.8, 7.3, 3]], "duct")}
  <circle class="plume" cx="${place(6, 7.3, 3)[0]}" cy="${place(6, 7.3, 3)[1]}" r="9"/>
  ${line([[5.5, 4.5, 2.4], [6.6, 7.3, 3]], "measure")}${mark("3 m", 0.1, 7.3, 2.3, "hot")}
  ${mark("28 m of pipe", 21.2, 3, 3.55, "blue")}${mark("outdoors", 0.6, 9.4, 0, "far")}${mark("indoors", 27, 9.4, 0, "far")}
  ${name("chiller", 41, 22, 30, [3.5, 3, 2.4])}${name("pipe rack", 37, 118, 30, [12, 3, 3.2])}${name("header", 36, 196, 30, [17.5, 3, 3.2])}
  ${name("cooling tunnel", 22, 248, 62, [26, 3, 1.5])}${name("Roaster 2", "07", 96, 212, [11, 8.6, 0.4], "hot")}`;

// On a drawing: the frame with its title, a flag where a line leaves the sheet, a valve, a reading.
const frame = (number, title) => `<rect class="paper" x="14" y="8" width="332" height="220"/><rect class="title" x="216" y="198" width="130" height="30"/>
  <text class="number" x="226" y="218">${number}</text><text class="name" x="250" y="218">${title}</text>`;
const flag = (x, y, text, go = false) => `<g class="flag${go ? " go" : ""}"><path d="M${x} ${y}h44l9 10l-9 10h-44z"/><text x="${x + 24}" y="${y + 14}">${text}</text></g>`;
const valve = (x, y) => `<path class="valve" d="M${x - 7} ${y - 5}v10l14 -10v10z"/>`;
const reading = (x, y, text) => `<text class="reading" x="${x}" y="${y}">${text}</text>`;

const SHEETS = [
  { number: 22, next: 36, says: "Sheet 22, the cooling tunnel. Its chilled-water valve is fully open, and the bars still leave soft. The water comes in from another drawing, at the flag.",
    draws: `${frame(22, "Cooling tunnel")}
      <rect class="ink" x="50" y="126" width="210" height="42"/><path class="ink" d="M92 126v42M134 126v42M176 126v42M218 126v42M26 147h24M260 147h30"/>
      <path class="water" d="M286 50h-86v76"/>${valve(200, 88)}${reading(212, 92, "TV-601 100 %")}${reading(56, 184, "CT-600")}${flag(286, 40, "from 36", true)}` },
  { number: 36, next: 37, says: "Sheet 36, the chilled-water header. Three units take their water here, and all three valves are open above 90 %. The supply comes from yet another drawing.",
    draws: `${frame(36, "Chilled-water header")}
      <path class="ink" d="M110 70v62M190 70v62"/><path class="water" d="M74 70h196v62"/>
      ${valve(110, 100)}${valve(190, 100)}${valve(270, 100)}${reading(88, 162, "96 %")}${reading(168, 162, "94 %")}${reading(248, 162, "100 %")}
      ${flag(84, 132, "to 19")}${flag(164, 132, "to 24")}${flag(244, 132, "to 22")}${flag(30, 60, "from 37", true)}` },
  { number: 37, next: 41, says: "Sheet 37, the pipe rack. Five lines run side by side, and ours is one of them. On to the next drawing.",
    draws: `${frame(37, "Pipe rack")}
      <path class="ink" d="M84 52h192M84 80h192M84 136h192M84 164h192"/><path class="water" d="M74 108h212"/>
      ${reading(120, 46, "steam")}${reading(120, 74, "warm water")}${reading(120, 102, "chilled water")}${reading(120, 130, "compressed air")}${reading(120, 158, "chocolate")}
      ${flag(286, 98, "to 36")}${flag(30, 98, "from 41", true)}` },
  { number: 41, next: null, says: "Sheet 41, the chiller, outside the building. That is four drawings for one pipe. Now hold all four in your head.",
    draws: `${frame(41, "Air-cooled chiller")}
      <rect class="ink" x="50" y="70" width="120" height="72"/><circle class="ink" cx="76" cy="94" r="14"/><circle class="ink" cx="110" cy="94" r="14"/><circle class="ink" cx="144" cy="94" r="14"/>
      <circle class="ink" cx="214" cy="120" r="11"/><path class="water" d="M170 120h33M225 120h61"/>${reading(56, 160, "CH-900")}${reading(232, 110, "6.0 °C")}${flag(286, 110, "to 37")}` },
];
const LAST = SHEETS.length;  // the step after the last drawing: the four in one space
const TOGETHER = "The same four drawings as one space: 28 m of pipe, from the chiller to the tunnel. And what no drawing shows: Roaster 2, on sheet 07, blows its hot exhaust through the wall 3 m from where the chiller takes in its air.";

export default function (box, { still }) {
  box.innerHTML = `
    <p class="opened"></p>
    <svg class="sheets" viewBox="0 0 360 236" role="img"></svg>
    <div class="controls"><button type="button"></button></div>
    <p class="note"></p>`;
  const svg = box.querySelector("svg"), button = box.querySelector("button"), note = box.querySelector(".note"), opened = box.querySelector(".opened");
  let step = still ? LAST : 0, touched = still, timer = 0;

  function show() {
    const sheet = SHEETS[step], seen = SHEETS.slice(0, step + 1);
    svg.innerHTML = sheet ? sheet.draws : SPACE;
    svg.classList.toggle("space", !sheet);
    svg.setAttribute("aria-label", sheet ? `Plant drawing ${sheet.number}, with the chilled-water line drawn heavier.`
      : "The plant as one space: the chiller outdoors, the pipe through the wall to the cooling tunnel, and Roaster 2 beside the chiller.");
    opened.innerHTML = `Opened ${seen.length} of 44 drawings: ${seen.map(({ number }) => `<b>${number}</b>`).join("")}`;
    button.textContent = !sheet ? "Start again" : sheet.next ? `Follow the pipe to sheet ${sheet.next}` : "See the four as one space";
    note.textContent = sheet ? sheet.says : TOGETHER;
    svg.querySelector(".go")?.addEventListener("click", take);
  }
  const forward = () => { step = (step + 1) % (LAST + 1); show(); };
  function take() {
    touched = true;
    clearTimeout(timer);
    note.setAttribute("aria-live", "polite");
    forward();
  }
  function play() {
    clearTimeout(timer);
    if (!touched) timer = setTimeout(() => { forward(); play(); }, step === LAST ? REST : TURN);
  }

  button.addEventListener("click", take);
  show();
  return { start: play, stop() { clearTimeout(timer); } };
}
