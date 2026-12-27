// Who lets the heat out? A lamp moves over six suspects in a drawing of the house. The reader
// accuses one, the lights go on, and a circle on each suspect grows to the heat it lets out. A
// slider then changes the temperature outdoors.
//
// The numbers are the estimates in house.py of https://github.com/kgdunn/heatpi (29 November 2026):
// W/K is area x U-value, summed over the parts of each suspect.

const INDOORS = 19.5, GROUND = 11;
const outdoors = (t) => INDOORS - t, soil = () => INDOORS - GROUND;
const emptyHouse = (t) => 0.6 * (INDOORS - t);  // measured on the wall: 0.4 of the way from outdoors to us
const SUSPECTS = [
  { name: "Shared wall", plain: "the shared wall", wk: 90.9, across: emptyHouse, at: [259, 135], says: "Ten centimetres of brick, with an empty house behind it." },
  { name: "Windows", plain: "the windows", wk: 34.6, across: outdoors, at: [137, 121], says: "New glass, partly in the old frames." },
  { name: "Air unit and ducts", plain: "the ventilation unit and its ducts", wk: 24.5, across: outdoors, at: [122, 48], says: "The unit recovers most of the heat in the air it blows out, but its ducts run bare through a cold cupboard." },
  { name: "Draughts", plain: "the draughts", wk: 15, across: outdoors, at: [223, 98], says: "Cold air that finds its way in around the old window frames." },
  { name: "Floor and soil", plain: "the floor and the soil", wk: 29.5, across: soil, at: [180, 238], says: "The basement floor, and the wall that has soil behind it. The soil stays near 11 °C, whatever the weather." },
  { name: "Front and back walls", plain: "the front and back walls", wk: 15.8, across: outdoors, at: [180, 148], says: "Insulated in the renovation, except in one basement room." },
];
const watts = (suspect, t) => suspect.wk * suspect.across(t);
const spoken = (w) => (w < 995 ? `${Math.round(w / 10) * 10} W` : `${(w / 1000).toFixed(1)} kW`);
const degrees = (t) => `${String(t).replace("-", "−")} °C`;

const pane = (x, y, w, h) => `<rect class="pane" x="${x}" y="${y}" width="${w}" height="${h}"/><path class="thin" d="M${x + w / 2} ${y}v${h}M${x} ${y + h / 3}h${w}"/>`;
const DRAWING = `
  <rect class="ground" x="0" y="204" width="360" height="66"/>
  <path class="far" d="M96 80V28h168v52M14 204V80h82v124M264 204V80h82v124"/>
  <rect class="house" x="96" y="80" width="168" height="144"/>
  <path class="thin" d="M96 164h168M0 204h96M264 204h96"/>
  <path class="duct" d="M122 80V52h40v28"/><rect class="far solid" x="110" y="36" width="24" height="24" rx="3"/>
  ${pane(121, 90, 32, 62)}${pane(207, 90, 32, 62)}${pane(123, 172, 28, 26)}${pane(209, 172, 28, 26)}
  <text x="180" y="20">the flat upstairs</text><text x="55" y="74">neighbour</text><text x="305" y="74">empty house</text>
  <text x="20" y="262" class="left">soil</text>`;

export default function (box, { still }) {
  box.innerHTML = `
    <div class="house-scene">
      <svg viewBox="0 0 360 270" role="img" aria-label="The front of a house of two levels, the lower one partly below the street, between a neighbour and an empty house, with a flat on top.">
        <defs><mask id="house-lamp"><rect width="360" height="270" fill="#fff"/><circle r="40" fill="#000"/></mask></defs>
        ${DRAWING}
        <rect class="dark" width="360" height="270" mask="url(#house-lamp)"/>
        ${SUSPECTS.map(({ at: [x, y] }) => `<g class="heat" transform="translate(${x} ${y})"><circle r="0"/><text y="4"></text></g>`).join("")}
      </svg>
    </div>
    <p class="ask"></p>
    <div class="controls suspects">${SUSPECTS.map(({ name }) => `<button type="button" aria-pressed="false">${name}</button>`).join("")}</div>
    <div class="controls" hidden>
      <label for="house-outdoors">Outdoors</label>
      <input id="house-outdoors" type="range" min="-5" max="15" step="1" value="2" data-hint="The temperature outdoors. Each circle follows the heat that its suspect lets out.">
      <output for="house-outdoors"></output>
      <button type="button" class="quiet">Ask again</button>
    </div>`;
  const ask = box.querySelector(".ask"), scene = box.querySelector(".house-scene"), lamp = box.querySelector("mask circle");
  const buttons = [...box.querySelectorAll(".suspects button")], weather = box.querySelectorAll(".controls")[1];
  const slider = box.querySelector("input"), marks = [...box.querySelectorAll(".heat")];
  let accused = null, asked = false, timer = 0, turn = 0;  // asked: the reader accused, not the PDF

  function shine(i) {  // the lamp on one suspect, while nobody is accused
    [["cx", 0], ["cy", 1]].forEach(([side, k]) => lamp.style.setProperty(side, `${SUSPECTS[i].at[k]}px`));
    ask.innerHTML = `<b>Which of these six lets the most heat out?</b> Accuse one below.<br>${SUSPECTS[i].name}: ${SUSPECTS[i].says}`;
  }

  function verdict() {
    const t = Number(slider.value), heat = SUSPECTS.map((s) => watts(s, t)), most = heat.indexOf(Math.max(...heat));
    box.querySelector("output").textContent = degrees(t);
    marks.forEach((mark, i) => {
      mark.firstElementChild.style.setProperty("r", `${Math.sqrt(heat[i]) * 0.95}px`);  // the area of a circle is its heat
      mark.lastElementChild.textContent = Math.round(heat[i] / 10) * 10;
      mark.classList.toggle("most", i === most);
    });
    buttons.forEach((button, i) => {
      button.textContent = `${SUSPECTS[i].name} ${spoken(heat[i])}`;
      button.setAttribute("aria-pressed", i === accused);
    });
    const total = heat.reduce((a, b) => a + b, 0), one = SUSPECTS[accused];
    const answer = accused === most ? `${asked ? "You found it:" : "It is"} ${one.plain}, with ${spoken(heat[most])}.`
      : `It is ${SUSPECTS[most].plain}, with ${spoken(heat[most])}. You accused ${one.plain}: ${spoken(heat[accused])}.`;
    ask.innerHTML = `<b>${answer}</b> At ${degrees(t)} outdoors all six together let out ${spoken(total)}.<br>${one.name}: ${one.says}`;
  }

  function accuse(i) {
    clearInterval(timer);
    accused = i;
    ask.setAttribute("aria-live", "polite");
    scene.classList.add("lit");
    weather.hidden = false;
    verdict();
  }

  function roam() {
    clearInterval(timer);
    if (accused === null && !still) timer = setInterval(() => shine(turn = (turn + 1) % SUSPECTS.length), 2600);
  }

  function restart() {
    accused = null;
    ask.removeAttribute("aria-live");  // the lamp's lines are not read aloud, one after the other
    scene.classList.remove("lit");
    weather.hidden = true;
    buttons.forEach((button, i) => { button.textContent = SUSPECTS[i].name; button.setAttribute("aria-pressed", false); });
    shine(turn);
    roam();
  }

  buttons.forEach((button, i) => button.addEventListener("click", () => { asked = true; accuse(i); }));
  slider.addEventListener("input", verdict);
  weather.querySelector("button").addEventListener("click", restart);
  shine(0);
  if (still) accuse(0);
  return { start: roam, stop() { clearInterval(timer); } };
}
