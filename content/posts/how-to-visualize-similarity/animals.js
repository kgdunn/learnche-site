// The same 100 animals in every figure, shown one way at a time: data-cue on the element names the way.
// The first figures keep the animals in random places, so that shape, color or texture has to do all the
// work. From "proximity" on they stand on the map, where animals with like traits are neighbors.
//
// animals.json holds the traits, the map, the groups, the borders and the tree: make_data.py makes it.
// It also holds what 500 reruns of the groups say: how often each border returns, and how often each
// animal lands with most of its group. The borders and the shading show that doubt.
//
// Two figures go further. The heatmap leaves the map: it shows every pair of animals as a cell of a square, on a
// canvas. And the map of "proximity" can show 60 other runs of t-SNE under its own: runs.json holds them, and it is
// fetched only when the reader asks, because of readers on slow connections.

import { clamp, redrawOn, seeded, sum, turnable } from "/site-assets/js/plot.js";

const W = 400, H = 320, R = 7.5, TAU = 2 * Math.PI;
const FLIES = 4, SWIMS = 5, BIG = 15;  // where these traits stand in the list of 16
const TRAIT_WORDS = { milk: "milk", airborne: "flying", aquatic: "living in water", predator: "hunting", catsize: "size" };
const KINDS = [["mammal", "mammals"], ["bird", "birds"], ["fish", "fish"], ["reptile or amphibian", "reptiles and amphibians"], ["no backbone", "without a backbone"]];
const FILLS = { "": "neither", stripes: "flies", dots: "lives in water", both: "both" };
// The color of each group on the map, by group number: that of its commonest kind.
const TINTS = [1, 0, 0, 2, 4, 3, 4], DEEPER = new Set([2, 6]);  // a second group of the same kind gets a deeper tint
const CLOUD = [[0, .5], [.35, .3], [.7, .09], [1, 0]];  // how strong a cloud of shading is, from its middle to its rim
const NEW = "new";  // in one rerun: a group that the run of this article does not have

const polygon = (points) => `M${points.map(([x, y]) => `${(x * R).toFixed(2)} ${(y * R).toFixed(2)}`).join("L")}Z`;
const plus = [[-.36, -1.05], [.36, -1.05], [.36, -.36], [1.05, -.36], [1.05, .36], [.36, .36], [.36, 1.05], [-.36, 1.05], [-.36, .36], [-1.05, .36], [-1.05, -.36], [-.36, -.36]];
const CIRCLE = `M${-R * .95} 0a${R * .95} ${R * .95} 0 1 0 ${R * 1.9} 0a${R * .95} ${R * .95} 0 1 0 ${-R * 1.9} 0Z`;
// A shape for each kind of animal, in the order of KINDS: a category without an order, which is what a shape can
// show. Until 26 December 2026 the shape gave the number of legs, and the owner saw that a count has an order.
// The three largest kinds have the three shapes that differ most: circle, triangle and plus.
const SHAPES = [
  CIRCLE,
  polygon([[0, -1.1], [1.08, .8], [-1.08, .8]]),
  polygon([[-.86, -.86], [.86, -.86], [.86, .86], [-.86, .86]]),
  polygon([...Array(10)].map((_, k) => { const r = k % 2 ? .52 : 1.25, a = k * TAU / 10 - TAU / 4; return [r * Math.cos(a), r * Math.sin(a)]; })),
  polygon(plus),
];

let zoo;  // one download, for all the figures of the page
const load = () => (zoo ??= fetch(new URL("animals.json", import.meta.url)).then((r) => r.json()).then((data) => {
  // sure: the percentage of the reruns in which the animal lands with most of its group; next and nextSure: the other group it most lands with instead, and how often
  data.animals = data.animals.map(([name, traits, kind, x, y, group, sure, next, nextSure]) => ({ name, traits, kind, x, y, group, sure, next, nextSure }));
  return data;
}));
// A step of a color scale, from 0 to 11, on a marker or on a cell of the scale's bar. More alike is further from the
// background: lighter on a dark page, darker on a light one. The stylesheet picks which of the two colors shows.
const tint = (node, colors, step) => { node.style.setProperty("--on-dark", colors[step]); node.style.setProperty("--on-light", colors[11 - step]); };
const alike = (a, b) => sum([...a.traits].map((v, i) => v === b.traits[i]));
// The other animals, the most alike to animal i first, each as [traits shared, its index].
const closest = (animals, i) => animals.map((a, j) => [alike(a, animals[i]), j]).filter(([, j]) => j !== i).sort((a, b) => b[0] - a[0]);
const fill = (a) => (a.traits[FLIES] === "1" ? (a.traits[SWIMS] === "1" ? "both" : "stripes") : a.traits[SWIMS] === "1" ? "dots" : "");
const list = (words) => (words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`);

// The order of the leaves of a tree that joins, again and again, the two clusters that differ least on average
// (average linkage, as the tree of way 10). Two clusters are joined at their most alike ends.
function clustered(far) {
  const n = far.length, d = far.map((row) => [...row]), groups = far.map((_, i) => [i]), alive = far.map(() => true);
  for (let left = n; left > 1; left -= 1) {
    let best = Infinity, a = 0, b = 0;
    for (let i = 0; i < n; i += 1) if (alive[i]) for (let j = i + 1; j < n; j += 1) if (alive[j] && d[i][j] < best) [best, a, b] = [d[i][j], i, j];
    const [na, nb] = [groups[a].length, groups[b].length];
    for (let k = 0; k < n; k += 1) if (alive[k] && k !== a && k !== b) d[a][k] = d[k][a] = (na * d[a][k] + nb * d[b][k]) / (na + nb);
    const ways = [groups[a], [...groups[a]].reverse()].flatMap((first) => [groups[b], [...groups[b]].reverse()].map((second) => [first, second]));
    groups[a] = ways.reduce((kept, way) => (far[way[0].at(-1)][way[1][0]] < far[kept[0].at(-1)][kept[1][0]] ? way : kept)).flat();
    alive[b] = false;
  }
  return groups[alive.indexOf(true)];
}

// The two textures, drawn over a whole marker and cut to its shape. Not an SVG pattern: a PDF keeps each of those as a picture.
const steps = [-2, -1, 0, 1, 2];
const TEXTURES = {
  stripes: steps.map((k) => `M${-12 + k * 5.9} 12l24 -24h2.4l-24 24Z`).join(""),
  dots: steps.flatMap((i) => steps.map((j) => `M${i * 4.4 - 1.15} ${j * 4.4}a1.15 1.15 0 1 0 2.3 0a1.15 1.15 0 1 0 -2.3 0Z`)).join(""),
};
let figures = 0;  // the cutting shapes of each figure need names of their own
const cutters = (id) => `<defs>${SHAPES.map((d, kind) => `<clipPath id="kind${kind}-${id}"><path d="${d}"/></clipPath>`).join("")}</defs>`;

// One marker. cues is the set of ways in use: without one, that part of the marker says nothing.
function marker(a, cues, id) {
  const shape = cues.has("shape") ? a.kind : 0, texture = cues.has("texture") ? fill(a) : "";  // shape 0 is the circle
  const d = SHAPES[shape];
  const cut = (name) => (texture === name || texture === "both" ? `<path class="cut" d="${TEXTURES[name]}" clip-path="url(#kind${shape}-${id})"/>` : "");
  return `<path class="body" d="${d}"/>${cut("stripes")}${cut("dots")}`;
}
const swatch = (a, cues, id) => `<svg class="swatch${cues.has("color") ? ` k${a.kind}` : ""}" viewBox="-10 -10 20 20" aria-hidden="true">${marker(a, cues, id)}</svg>`;
// The five kinds as the rows of a legend, each drawn in one way: by its shape, or by its color.
const kindKeys = (s, cue) => KINDS.map(([, words], k) => [swatch(s.animals.find((a) => a.kind === k), new Set([cue]), s.id), words]);

// The animals on their sheet, with everything a figure may switch on.
function sheet(box, { animals, borders, regions, doubt }, cues, label) {
  const id = ++figures, random = seeded(11);
  const slots = [...Array(108).keys()].map((k) => [random(), k]).sort((a, b) => a[0] - b[0]).map(([, k]) => k);
  const scattered = animals.map((_, i) => [(slots[i] % 12 + .5) * W / 12 + 8 * (random() - .5), (Math.floor(slots[i] / 12) + .5) * H / 9 + 8 * (random() - .5)]);
  const mapped = animals.map((a) => [a.x, a.y]);
  box.innerHTML = `<div class="zoo">
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}">${cutters(id)}
        <g class="others"></g><g class="shade"></g><g class="trail"></g><path class="border" d="${borders}"/><g class="doubt"></g><g class="rings"></g><g class="lines"></g>
        <g class="markers">${animals.map(() => "<g><g></g></g>").join("")}</g><g class="names"></g><g class="regions"></g></svg>
      <div class="tag" hidden></div></div>
    <div class="keys"></div><div class="controls"></div><p class="note"></p>`;
  const $ = (selector) => box.querySelector(selector), svg = $("svg"), tag = $(".tag");
  let said;  // the note's words now
  const nodes = [...$(".markers").children];
  let spots = scattered, told = null;
  // The three animals most like animal i, as one sentence that wraps: "Most like it: porpoise (16 of 16 traits); seal and
  // sealion (14)." In these data most thirds are tied (the duck shares 15 traits with each of 8 birds), so it also counts
  // the others that are as close as the third. A line breaks between words, not inside a name or a count.
  const kin = (i) => {
    const best = closest(animals, i), top = best.slice(0, 3), third = top[2][0], groups = [];  // [traits shared, names], the closest first
    for (const [n, j] of top) (groups.at(-1)?.[0] === n ? groups.at(-1) : groups[groups.push([n, []]) - 1])[1].push(animals[j].name);
    const more = best.filter(([n]) => n === third).length - groups.at(-1)[1].length;
    if (more) groups.at(-1)[1].push(`${more} more`);
    const said = groups.map(([n, names], k) => `${list(names.map((name) => name.replaceAll(" ", "&nbsp;")))} (${n}${k ? "" : `&nbsp;of&nbsp;${animals[i].traits.length}&nbsp;traits`})`);
    return `<div class="kin"><i>Most like it:</i> ${said.join("; ")}.</div>`;
  };

  const self = {
    id, svg, animals, mapped, scattered, $, cues,
    // The figures' own words, so they may hold a <b>. The tallest note so far keeps its room, until the screen
    // changes width: a figure that grows and shrinks as it plays moves the whole page under the reader. A figure
    // that knows its notes names them (self.notes), and the tallest of them has its room from the start.
    note(words) {
      const note = $(".note"), width = String(note.clientWidth);
      if (words === said && width === note.dataset.width) return;
      const write = (text) => {
        note.innerHTML = text;
        const tall = note.getBoundingClientRect().height;  // to a part of a pixel: a rounded height would cut the room
        if (tall) note.style.minHeight = `${tall}px`;
      };
      if (width !== note.dataset.width) {
        note.style.minHeight = "";
        (self.notes ?? []).forEach(write);
      }
      write(said = words);
      note.dataset.width = width;
    },
    draw(now) {
      self.cues = now;
      nodes.forEach((node, i) => {
        const a = animals[i];
        node.setAttribute("class", now.has("color") ? `k${a.kind}` : "");
        node.firstChild.innerHTML = marker(a, now, id);
        node.firstChild.style.transform = `scale(${now.has("size") ? (a.traits[BIG] === "1" ? 1.45 : .7) : 1})`;
      });
    },
    places: () => spots,
    put(places) { spots = places; nodes.forEach((node, i) => { node.style.transform = `translate(${places[i][0]}px, ${places[i][1]}px)`; node.style.opacity = ""; }); },
    only(test) { nodes.forEach((node, i) => node.classList.toggle("dim", !!test && !test(animals[i], i))); },
    strength(i, colors) {  // color as a scale: the number of traits, from 5 to 16, that each animal shares with animal i
      nodes.forEach((node, j) => {
        if (i !== null) tint(node, colors, clamp(alike(animals[i], animals[j]) - 5, 0, 11));
        node.classList.toggle("scaled", i !== null);
        node.classList.toggle("chosen", j === i);
      });
    },
    // Places in space: x, y, how large a marker looks from here, and how far away it is. The nearest is drawn last.
    view(places) {
      spots = places;
      nodes.forEach((node, i) => {
        const [x, y, scale, far] = places[i];
        node.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
        node.style.opacity = clamp(.72 - far / 260, .3, 1);
      });
      const order = places.map((_, i) => i).sort((a, b) => places[b][3] - places[a][3]);
      if (order.some((i, k) => $(".markers").children[k] !== nodes[i])) $(".markers").append(...order.map((i) => nodes[i]));
      self.follow();
    },
    // The name of one animal, and what its marker says. This is the legend, for one marker at a time. As the way
    // "labels" it also says how alike, in numbers (the owner asked on 28 December 2026: a label that only names an
    // item shows no similarity): the three animals most like this one.
    tell(i) {
      told = i;
      nodes.forEach((node, j) => node.classList.toggle("told", j === i));
      tag.hidden = i === null;
      if (i === null) return;
      const a = animals[i], now = self.cues, rows = [];
      const kind = ["shape", "color"].filter((cue) => now.has(cue));  // both give the kind: one row says it once
      if (kind.length) rows.push([swatch(a, new Set(kind), id), KINDS[a.kind][0]]);
      if (now.has("texture")) rows.push([swatch(a, new Set(["texture"]), id), { "": "on land", both: "flies, and lives in water" }[fill(a)] ?? FILLS[fill(a)]]);
      if (now.has("size")) rows.push(["", a.traits[BIG] === "1" ? "a cat's size or larger" : "smaller than a cat"]);
      tag.innerHTML = `<b>${a.name}</b>${rows.map(([mark, words]) => `<span>${mark}${words}</span>`).join("")}${now.has("labels") ? kin(i) : ""}`;
      self.follow();
    },
    follow() {  // keeps the popup with its marker
      if (told === null) return;
      const { a: sx, d: sy, e, f } = svg.getScreenCTM(), frame = tag.parentNode.getBoundingClientRect();
      self.pin(spots[told][0] * sx + e - frame.left, spots[told][1] * sy + f - frame.top);
    },
    // The popup beside a point of the frame: above it where there is room, else below. Near a side of the frame it flips
    // to the inside of its marker, so that it never leaves the figure.
    pin(x, y) {
      const frame = tag.parentNode.getBoundingClientRect();
      const wide = tag.offsetWidth, half = wide / 2, room = frame.width - wide;
      const left = clamp(x + half > frame.width ? x + 16 - wide : x < half ? x - 16 : x - half, 0, room);
      // In fractions of the map and of the popup itself, so that it stays with its marker in print, on a smaller map.
      tag.style.left = `${100 * x / frame.width}%`;
      tag.style.top = `${100 * y / frame.height}%`;
      // Where neither side has room (a tall popup on a phone's small map), the side on which it leaves the map least.
      const up = tag.offsetHeight + 14 - y, down = y + 14 + tag.offsetHeight - frame.height;
      tag.style.translate = `${100 * (left - x) / wide}% ${up < 0 || (down > 0 && up < down) ? "calc(-100% - 0.8rem)" : "0.9rem"}`;
    },
    nearest(event) {  // the animal under the pointer, or null
      const at = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
      const far = spots.map(([x, y]) => Math.hypot(x - at.x, y - at.y)), i = far.indexOf(Math.min(...far));
      return far[i] < 16 ? i : null;
    },
    names(shown) {
      $(".names").innerHTML = shown.map((i) => `<text x="${spots[i][0]}" y="${spots[i][1]}">${animals[i].name}</text>`).join("");
    },
    // Names beside their markers, as on a printed map. Each takes the place, of eight around its marker and eight further
    // out, that covers the fewest markers, region names and names set before it: the nearest of those. A name that still
    // covers something is left out, unless it must show (`keep`). The owner asked on 28 December 2026: a name that lies
    // on markers hides the picture it explains.
    label(shown, keep = false) {
      const layer = $(".names"), high = 11, hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
      layer.innerHTML = shown.map((i) => `<text>${animals[i].name}</text>`).join("");
      const reach = self.cues.has("shape") ? 1.1 : .95;  // a triangle reaches further from its middle than the circle
      const half = (i) => R * reach * (self.cues.has("size") ? (animals[i].traits[BIG] === "1" ? 1.45 : .7) : 1);
      const taken = spots.map(([x, y], i) => [x - half(i), y - half(i), x + half(i), y + half(i)]);  // where the markers are going
      for (const text of $(".regions").children) { const b = text.getBBox(); taken.push([b.x, b.y, b.x + b.width, b.y + b.height]); }
      [...layer.children].forEach((text, k) => {
        const [x, y] = spots[shown[k]], wide = text.getComputedTextLength(), gap = half(shown[k]) + 2;
        const places = [gap, gap + 9].flatMap((far) => { const near = far * .75; return [[x + far, y - high / 2], [x - far - wide, y - high / 2],
          [x - wide / 2, y - far - high], [x - wide / 2, y + far], [x + near, y - near - high], [x + near, y + near],
          [x - near - wide, y - near - high], [x - near - wide, y + near]]; }).map(([left, top]) => [left, top, left + wide, top + high]);
        const cost = (b) => taken.filter((other) => hit(b, other)).length + (b[0] < 0 || b[1] < 0 || b[2] > W || b[3] > H);
        const best = places.reduce((a, b) => (cost(b) < cost(a) ? b : a));
        if (cost(best) && !keep) return text.remove();
        taken.push([best[0] - 3, best[1], best[2] + 3, best[3]]);  // room beside it, so that two names do not read as one
        text.setAttribute("x", (best[0] + best[2]) / 2);
        text.setAttribute("y", (best[1] + best[3]) / 2);
      });
    },
    regions(on) {
      $(".regions").innerHTML = on ? regions.map(([name, x, y]) => {
        const lines = name.split("\n");
        return `<text y="${y - 7.5 * (lines.length - 1)}">${lines.map((line, k) => `<tspan x="${x}" dy="${k * 15}">${line}</tspan>`).join("")}</text>`;
      }).join("") : "";
    },
    // A soft cloud around each animal, in its group's color: together they shade a region that has no edge.
    // Each is a gradient that fades to nothing, which every browser and the PDF draw alike. (Safari leaves out
    // a CSS blur on a part of an SVG, and showed 100 hard circles.)
    // A cloud is as strong as the fraction of the reruns that put the animal in that group. An animal that lands in
    // another group in a fifth of the reruns or more has a second cloud, in that group's color.
    shade(on) {
      const fade = CLOUD.map(([at, strength]) => `<stop offset="${at}" stop-opacity="${strength}"/>`).join("");
      const clouds = [...new Set(animals.map((a) => a.group))].map((g) =>
        `<radialGradient id="cloud${id}-${g}" class="k${TINTS[g]}${DEEPER.has(g) ? " deeper" : ""}">${fade}</radialGradient>`);
      const cloud = (a, g, percent, also = "") => `<circle${also} data-group="${g}" fill="url(#cloud${id}-${g})" cx="${a.x}" cy="${a.y}" r="44" style="--sure: ${(percent / 100).toFixed(2)}"/>`;
      clouds.push(`<radialGradient id="cloud${id}-${NEW}" class="new">${fade}</radialGradient>`);
      $(".shade").innerHTML = !on ? "" : `<defs>${clouds.join("")}</defs>${animals.map((a) => cloud(a, a.group, a.sure)).join("")}`
        + animals.filter((a) => a.nextSure >= 20).map((a) => cloud(a, a.next, a.nextSure, ' class="also"')).join("");
    },
    // One cloud at full strength in the color of group g, or in gray (NEW): one run puts an animal in one group, as a fact.
    tint(cloud, g) {
      cloud.dataset.group = g;
      cloud.setAttribute("fill", `url(#cloud${id}-${g})`);
      cloud.style.setProperty("--sure", 1);
    },
    // Every edge between two neighbors as a border of its own. --often is the fraction of the reruns that drew it:
    // the larger, the thicker and the darker the stylesheet draws it (the owner asked for both, 27 December 2026).
    doubt() {
      $(".doubt").innerHTML = Object.entries(doubt).map(([percent, d]) => `<path d="${d}" style="--often: ${percent / 100}"/>`).join("");
    },
    // Lines between animals that match on at least `least` traits: the more they match, the thicker. Of one animal, or of all.
    join(least, of = null) {
      const paths = {};
      let count = 0;
      if (least <= 16) animals.forEach((a, i) => animals.slice(0, i).forEach((b, j) => {
        const n = alike(a, b);
        if (n < least || (of !== null && of !== i && of !== j)) return;
        count += 1;
        (paths[n] ??= []).push(`M${a.x} ${a.y}L${b.x} ${b.y}`);
      }));
      $(".lines").innerHTML = Object.entries(paths).map(([n, d]) => `<path d="${d.join("")}" stroke-width="${(.35 * 1.42 ** (n - 10)).toFixed(2)}"/>`).join("");
      return count;
    },
  };
  self.draw(cues);
  self.put(scattered);
  svg.addEventListener("pointermove", (event) => event.pointerType === "mouse" && !self.busy && self.tell(self.nearest(event)));
  svg.addEventListener("pointerleave", (event) => event.pointerType === "mouse" && self.tell(null));
  svg.addEventListener("click", (event) => self.tell(self.nearest(event)));
  return self;
}

// A row of buttons that is also the legend: press one, and the other markers step back.
function legend(s, entries, choose) {
  const keys = s.$(".keys");
  keys.innerHTML = entries.map(([mark, words]) => `<button type="button" aria-pressed="false">${mark}${words}</button>`).join("");
  const buttons = [...keys.children];
  const press = (k) => { buttons.forEach((b, j) => b.setAttribute("aria-pressed", j === k)); choose(k); };
  buttons.forEach((b, k) => b.addEventListener("click", () => press(b.getAttribute("aria-pressed") === "true" ? null : k)));
  return press;
}
function buttons(s, words, press) {
  s.$(".controls").innerHTML = words.map((w) => `<button type="button" aria-pressed="false">${w}</button>`).join("");
  const all = [...s.$(".controls").children];
  all.forEach((b, k) => b.addEventListener("click", () => press(k)));
  return (k) => all.forEach((b, j) => b.setAttribute("aria-pressed", j === k));
}
// hint: what the slider does, said above its thumb for as long as the reader holds it (motion.js).
function slider(s, words, steps, hint, move) {
  s.$(".controls").innerHTML = `<label>${words}</label><input type="range" min="0" max="${steps}" value="0" aria-label="${words}" data-hint="${hint}">`;
  const input = s.$("input");
  input.addEventListener("input", () => move(+input.value));
  return (v) => { input.value = v; move(v); };
}
// The reruns one at a time, in a figure that also draws all of them as one picture. The owner asked for a slider that
// shows the runs one after another, with what the run before drew fading out, so that a fast drag leaves several of
// them (28 December 2026), and then for the same in the shading (29 December 2026). Position 0 is the run of this
// article. What each rerun drew is in `file`, which is fetched when the reader first reaches for the slider.
// `show(many, run, data)` draws all the runs as one picture, or the one run. `line` tells the reader what to do.
function stepper(s, reruns, file, line, show) {
  s.$(".controls").insertAdjacentHTML("beforeend", `<button type="button">One run</button><button type="button">${reruns} runs</button>
    <div class="row"><label>Run</label><input type="range" min="0" max="${reruns}" value="0" aria-label="Run" data-hint="Steps through the ${reruns} runs, one at a time."></div>
    <p class="pace">${line}</p>`);
  const modes = [...s.$(".controls").querySelectorAll("button")], pick = s.$(".row input");
  let asked, data = null, run = 0;
  const set = (many) => { modes.forEach((button, k) => button.setAttribute("aria-pressed", !!k === many)); show(many, run, data); };
  const fetched = () => (asked ??= fetch(new URL(file, import.meta.url)).then((r) => r.json()).then((d) => { data = d; }));
  pick.addEventListener("pointerdown", () => fetched().catch(() => {}));  // on its way before the first move
  pick.addEventListener("input", () => fetched().then(() => { run = +pick.value; set(false); },
    () => { asked = null; s.note("The runs could not be fetched. Move the slider to try again."); }));
  modes.forEach((button, k) => button.addEventListener("click", () => set(!!k)));
  set(true);
}

// What the reader's control of an animation gives, and what its absence costs.
const PACE = {
  true: "Human-controlled: you set the pace with the slider, and can go back to what came before.",
  false: "Uncontrolled: it plays at its own pace, like a video. You must remember what came before.",
};

// Each figure sets itself up in its finished state and returns [the next step of its own play, how long a step lasts].
const FIGURES = {
  shape(s) {
    s.draw(new Set(["shape"]));
    const all = () => s.note("Every marker is one animal, in a random place. Its shape gives the kind of animal. Press a kind.");
    const say = (k) => {
      const found = s.animals.filter((a) => a.kind === k), words = KINDS[k][1];
      s.note(found.length > 10 ? `${found.length} of the 100 animals are ${words}.` : `The ${words}: ${list(found.map((a) => a.name))}.`);
    };
    const press = legend(s, kindKeys(s, "shape"), (k) => {
      s.tell(null);
      s.only(k === null ? null : (a) => a.kind === k);
      k === null ? all() : say(k);
    });
    KINDS.forEach((_, k) => say(k));  // the tallest note takes its room now, so that nothing moves when it comes
    all();
    return [(k) => press([1, 3, 4, null][k % 4]), 2600];
  },

  color(s, { scales }) {
    const kinds = kindKeys(s, "color");
    const find = (name) => s.animals.findIndex((a) => a.name === name);
    const maps = Object.keys(scales), why = {
      batlow: "batlow, by Fabio Crameri: equal steps in the number look like equal steps in color, also in grey and to color-blind readers.",
      viridis: "viridis, the default of matplotlib: built on the same principles, from purple through green to yellow.",
      cividis: "cividis: tuned so that readers with and without color blindness see almost the same picture.",
    };
    let scale = false, map = maps[0], chosen = null;
    s.draw(new Set(["color"]));
    const press = legend(s, kinds, (k) => { if (scale) show(false); s.only(k === null ? null : (a) => a.kind === k); });
    // The scale has a legend of its own: its 12 colors in a row, and a button for each color map. The two legends
    // stand in one place, so that nothing below the figure moves when they change over.
    const keys = s.$(".keys"), both = document.createElement("div");
    both.className = "legends";
    keys.before(both);
    both.append(keys);
    both.insertAdjacentHTML("beforeend", `<div class="ramp"><div class="bar"><span>5 or fewer</span><span class="steps">${"<i></i>".repeat(12)}</span><span>all 16 match</span></div>
      <div class="maps" role="group" aria-label="Color map">${maps.map((m) => `<button type="button">${m}</button>`).join("")}</div></div>`);
    const ramp = s.$(".ramp"), choices = [...ramp.querySelectorAll("button")];
    const paint = () => {
      s.strength(chosen, scales[map]);
      ramp.querySelectorAll("i").forEach((cell, step) => tint(cell, scales[map], step));
      choices.forEach((b, k) => b.setAttribute("aria-pressed", maps[k] === map));
    };
    const like = (i) => {
      chosen = i;
      paint();
      const best = closest(s.animals, i);
      s.note(`Each color is a number of traits shared with the ${s.animals[i].name}. Closest: ${list(best.slice(0, 3).map(([n, j]) => `${s.animals[j].name} (${n} of 16 traits)`))}. Tap another animal.`);
    };
    const pick = (m) => { map = m; paint(); s.note(why[m]); };
    choices.forEach((b, k) => b.addEventListener("click", () => pick(maps[k])));
    const mark = buttons(s, ["Colors for categories", "Color as a scale"], (k) => show(k === 1));
    function show(on, i = find("dolphin")) {
      scale = on;
      mark(on ? 1 : 0);
      keys.classList.toggle("away", on);
      ramp.classList.toggle("away", !on);
      if (on) { s.only(null); keys.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", false)); return like(i); }
      chosen = null;
      s.strength(null);
      s.note("Five colors for the same five kinds of animal. The eye sorts them before you have read a word.");
    }
    s.svg.addEventListener("click", (event) => { const i = s.nearest(event); if (scale && i !== null) like(i); });
    show(false);
    // Its own play: the scale in each of the three color maps, then for another animal, then the kinds again.
    const first = (i) => { map = maps[0]; show(true, i); };
    return [(k) => [() => first(), () => pick(maps[1]), () => pick(maps[2]), () => first(find("honeybee")), () => { show(false); press(1); }, () => press(null)][k % 6](), 3400];
  },

  texture(s) {
    const cues = new Set(["shape", "texture"]), fills = ["stripes", "dots", "both", ""];
    s.draw(cues);
    const all = () => s.note("The shape still gives the kind of animal. The fill now adds where the animal lives.");
    const press = legend(s, fills.map((f) => [swatch({ ...s.animals.find((a) => fill(a) === f), kind: 0 }, cues, s.id), FILLS[f]]), (k) => {
      s.only(k === null ? null : (a) => fill(a) === fills[k]);
      if (k === null) return all();
      const found = s.animals.filter((a) => fill(a) === fills[k]);
      s.note(found.length > 10 ? `${found.length} animals.` : `Flies and lives in water: ${list(found.map((a) => a.name))}.`);
    });
    all();
    return [(k) => press([2, 0, 1, null][k % 4]), 2800];
  },

  labels(s) {
    s.draw(new Set(["shape", "color", "texture", "labels"]));
    const tour = ["duck", "scorpion", "octopus", "honeybee", "dolphin", "starfish", "tortoise", "ladybird", "penguin"].map((name) => s.animals.findIndex((a) => a.name === name));
    s.note("Shape, color and texture together, and no legend. Point at a marker, or tap it.");
    requestAnimationFrame(() => s.tell(tour[0]));
    return [(k) => s.tell(tour[(k + 1) % tour.length]), 2200];
  },

  proximity(s, { space, percent }) {
    s.draw(new Set(["shape", "color"]));
    const views = ["Random places", "2D (t-SNE)", "3D (PCA)", "Other runs"], reach = [140, 134, 122], { svg } = s;
    const finger = matchMedia("(pointer: coarse)").matches;  // a touch screen: there a drag could also have been a scroll
    s.$(".rings").innerHTML = '<path class="axes"/>';  // behind the markers, and the names of the axes before them
    s.$(".names").innerHTML = percent.map((p, k) => `<text>PC${k + 1} [${p}%]</text>`).join("");
    const axes = s.$(".axes"), titles = [...s.$(".names").children];
    // The pose of the cloud is a rotation: it starts seen a little from above. Turning about the upright axis and tipping
    // about the level one are both rotations, and each drag adds its own on top, so the cloud follows the finger whichever
    // way it already lies and never comes to a stop.
    const upright = (t) => [[Math.cos(t), 0, Math.sin(t)], [0, 1, 0], [-Math.sin(t), 0, Math.cos(t)]];
    const level = (t) => [[1, 0, 0], [0, Math.cos(t), Math.sin(t)], [0, -Math.sin(t), Math.cos(t)]];
    const after = (a, b) => a.map((row) => [0, 1, 2].map((j) => sum(row.map((v, k) => v * b[k][j]))));  // b, then a
    const FRONT = level(.16);
    let view = 1, pose = FRONT, turning = false, from = null, since = 0, last = 0, frame = 0;
    const mark = buttons(s, views, (k) => show(k));

    // A point of the cloud as it is seen: turned to the pose, then in the perspective of a room.
    const look = (point) => {
      const [x, y, far] = pose.map((row) => sum(row.map((v, k) => v * point[k]))), k = 720 / (720 + far);
      return [W / 2 + x * k, H / 2 - y * k, k, far];
    };
    function draw(mix = 1) {
      const ease = mix * mix * (3 - 2 * mix);
      s.view(space.map(look).map((to, i) => (from ? to.map((v, k) => from[i][k] + ease * (v - from[i][k])) : to)));
      const ends = reach.map((r, k) => [-1, 1].map((side) => look([0, 1, 2].map((j) => (j === k ? side * r : 0)))));
      axes.setAttribute("d", ends.map(([a, b]) => `M${a[0].toFixed(1)} ${a[1].toFixed(1)}L${b[0].toFixed(1)} ${b[1].toFixed(1)}`).join(""));
      titles.forEach((t, k) => { t.setAttribute("x", clamp(ends[k][1][0], 30, W - 30)); t.setAttribute("y", clamp(ends[k][1][1] - 8, 8, H - 8)); });
      svg.style.setProperty("--axes", ease);
    }
    function tick(now) {
      if (view !== 2 || !s.onscreen) return void (frame = 0);
      const mix = clamp((now - since) / 1000, 0, 1);
      if (turning && mix === 1) pose = after(pose, upright(clamp(now - last, 0, 60) * .00045));  // about its own upright axis
      last = now;
      draw(mix);
      if (mix === 1) from = null;
      frame = turning || mix < 1 ? requestAnimationFrame(tick) : 0;
    }
    const run = () => { if (view === 2 && !frame) frame = requestAnimationFrame(tick); };
    s.wake = run;

    function show(k) {
      if (k === 2 && view === 2) return;
      s.tell(null);
      const flat = s.places();
      view = k;
      mark(k);
      const deep = k === 2;
      svg.classList.toggle("deep", deep);
      if (deep) {
        [pose, turning, since] = [FRONT, true, performance.now()];
        from = flat.map(([x, y]) => [x, y, 1, 0]);
        svg.setAttribute("tabindex", "0");
        svg.setAttribute("aria-label", `${ALT.proximity} Now in three dimensions: the arrow keys turn it.`);
        s.onscreen ? run() : ([from, turning] = [null, false], draw());
      } else {
        svg.removeAttribute("tabindex");
        svg.setAttribute("aria-label", ALT.proximity);
        s.put(k ? s.mapped : s.scattered);
      }
      showOthers();
      s.note(words());
    }
    // The map as other runs of t-SNE draw it: each animal in each run, as a faint dot in its kind's color. One map
    // looks like a fact; the dots show how far an animal's place can be trusted. Fetched when the reader asks.
    // The runs arrive one at a time, as the samples do that fade into the background in "A Visual Exploration of
    // Gaussian Processes" (Görtler and others, distill.pub, 2019). For the first few, the markers move to the run's
    // places, so the reader sees each as a whole map, and leave a dot each. The other runs only add their dots.
    const layer = s.$(".others"), median = (values) => { const v = [...values].sort((a, b) => a - b); return (v[(v.length - 1) >> 1] + v[v.length >> 1]) / 2; };
    const WHOLE_MAPS = 5, DWELL = 1600, HOME = 1000, QUICK = 70;  // [ms] a whole map, the way back, and each later run
    let asked = null, runs = null, whole = 0, one = null, arrived = 0, waiting = 0;
    const playing = () => view === 3 && !!runs && arrived < runs.length;
    function showOthers() {
      clearTimeout(waiting);
      layer.innerHTML = "";
      layer.classList.remove("picked");
      [one, arrived, s.busy] = [null, 0, false];
      s.only(null);
      if (view !== 3) return;
      asked ??= fetch(new URL("runs.json", import.meta.url)).then((r) => r.json());
      asked.then((data) => {
        ({ runs, whole } = data);
        if (view !== 3) return;
        clearTimeout(waiting);
        arrived = 0;
        layer.innerHTML = s.animals.map((a, i) => `<g class="k${a.kind}">${runs.map((run) => `<circle class="later" cx="${run[2 * i]}" cy="${run[2 * i + 1]}" r="2.6"/>`).join("")}</g>`).join("");
        s.note(words());  // the longest note first: it keeps its room, and nothing moves when it comes back
        s.still ? allRuns() : nextRun();
      }, () => { asked = null; s.note("The other runs did not arrive. Press the button again."); });
    }
    function nextRun() {
      const n = runs.length, k = arrived, arrive = () => { [...layer.children].forEach((g) => g.children[k].classList.remove("later")); arrived = k + 1; nextRun(); };
      if (k === n) return allRuns();
      s.busy = true;  // no popup meanwhile: it would stay behind when its marker moves on
      if (k < WHOLE_MAPS) {
        s.tell(null);
        s.put(s.animals.map((_, i) => [runs[k][2 * i], runs[k][2 * i + 1]]));
        s.note(`<b>Run ${k + 1} of ${n}</b>: another random start, another map. Each run leaves a faint dot for every animal.`);
      } else if (k === WHOLE_MAPS) {
        s.put(s.mapped);
        s.note(`Back to the map of this article. <b>Runs ${k + 1} to ${n}</b> add their dots.`);
      }
      waiting = setTimeout(arrive, k < WHOLE_MAPS ? DWELL : k === WHOLE_MAPS ? HOME : QUICK);
    }
    function allRuns() {  // the dots of every run, under the map of this article
      clearTimeout(waiting);
      layer.querySelectorAll(".later").forEach((dot) => dot.classList.remove("later"));
      [arrived, s.busy] = [runs.length, false];
      s.put(s.mapped);
      s.follow();
      s.note(words());
    }
    function pick(i) {  // one animal's dots alone, or all of them again
      if (view !== 3 || !runs || i === one) return;
      one = i;
      [...layer.children].forEach((g, j) => g.classList.toggle("one", j === i));
      layer.classList.toggle("picked", i !== null);
      s.only(i === null ? null : (_, j) => j === i);
      s.note(words());
    }
    // A tap ends the play of the runs at once. A mouse that only crosses the map on its way does not.
    svg.addEventListener("click", (event) => { if (playing()) allRuns(); pick(s.nearest(event)); });
    svg.addEventListener("pointermove", (event) => event.pointerType === "mouse" && !playing() && pick(s.nearest(event)));
    function aboutOthers() {
      if (!runs) return "Fetching the other runs.";
      const n = runs.length, a = s.animals[one];
      if (!a) return `Why more than one map? t-SNE starts with the animals in random places, and many flat maps keep neighbors together about equally well, so each run draws another one. A faint dot is an animal in one of ${n} other runs. Like stays beside like, but a whole cluster can land elsewhere. Like this map, ${whole} of the ${n} split no group. Tap an animal.`;
      const far = median(runs.map((run) => Math.hypot(run[2 * one] - a.x, run[2 * one + 1] - a.y)));
      return `The <b>${a.name}</b> in ${n} other runs. In half of them it lies further than ${Math.round(100 * far / W)}% of the map's width from its place here.${finger ? " Tap beside the animals for all of them." : ""}`;
    }
    // While the figure plays by itself, a swipe up or down on the map still scrolls the page: the words say otherwise
    // only once the reader has taken the map up.
    const words = () => (view === 3 ? aboutOthers() : [
      "In random places, color and shape have to do all the work.",
      "The algorithm knew only the 16 traits. Look who moved house: the tortoise beside the birds, the sea snake beside the fish.",
      `From the front, the birds and the insects look like one cluster. From the side they are far apart. <b>Drag the 3D map to turn it.</b>${s.joined && finger ? " To scroll the page, swipe beside the map." : ""}`,
    ][view]);
    s.onJoin = () => s.note(words());
    // The reader turns it by dragging (plot.js says which drags are the figure's), or with the arrow keys.
    const turnBy = (sideways, over) => { turning = false; from = null; pose = after(level(over), after(upright(sideways), pose)); draw(); };
    turnable(svg, {
      on: () => view === 2,
      every: () => s.joined,  // once the reader has pressed 3D or touched the map, every drag turns it, also straight up or down
      begin() { s.busy = true; s.stopPlay(); s.tell(null); },
      by: (dx, dy) => turnBy(-dx * .009, dy * .009),
      end() { s.busy = false; },
    });
    svg.addEventListener("keydown", (event) => {
      const by = { ArrowLeft: [.12, 0], ArrowRight: [-.12, 0], ArrowUp: [0, -.08], ArrowDown: [0, .08] }[event.key];
      if (view !== 2 || !by) return;
      event.preventDefault();
      s.stopPlay();
      turnBy(...by);
    });
    show(1);
    // Its own play: 2D, then 3D for two steps (about 8 s, half a turn), then random places, and round again.
    return [(k) => { const next = [2, 2, 0, 1][k % 4]; if (next !== view) show(next); }, 4200];
  },

  // Every pair at once: a square with a row and a column for each animal, where the color of a cell is the number of
  // traits on which its two animals match. What the square says depends on the order of its rows, so the reader
  // chooses one, and the rows and columns slide to their new places (after M. Bostock's matrix of Les Misérables,
  // https://bost.ocks.org/mike/miserables/). On a canvas: 10 000 cells that all move are too many for an SVG.
  // How alike two animals are also depends on which traits are compared. So the reader ticks the traits that count,
  // and the colors and the orders follow (after the tick boxes that combine kernels in "A Visual Exploration of
  // Gaussian Processes", distill.pub, 2019).
  heatmap(s, { leaves, scales }) {
    const N = s.animals.length, STRIP = 5;  // along the top and the left, each animal's kind: 4 cells wide, and a gap of 1
    const MOVE = 1080, SPREAD = 1080;  // a row slides for 1.08 s, and the last row starts 1.08 s after the first
    const canvas = document.createElement("canvas"), ctx = canvas.getContext("2d"), tag = s.$(".tag");
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", ALT.heatmap);
    s.svg.replaceWith(canvas);
    const T = s.traits.length, counts = s.traits.map(() => true);  // the traits that count: all 16, until the reader unticks one
    // match: the traits on which two animals match. typical: those an animal shares with another, on average.
    // tree: the clustered order. inTree: each animal's place in it. byStep: the cells by their color (a canvas
    // draws all cells of one color at once far faster than 10 000 cells in turn).
    let used, match, typical, tree, inTree, byStep;
    function compare() {
      used = counts.filter(Boolean).length;
      match = s.animals.map((a) => s.animals.map((b) => sum([...a.traits].map((v, k) => counts[k] && v === b.traits[k]))));
      typical = match.map((row) => (sum(row) - used) / (N - 1));
      tree = used === T ? leaves : clustered(match.map((row) => row.map((n) => used - n)));  // all 16: the tree of way 10
      inTree = [];
      tree.forEach((i, at) => { inTree[i] = at; });
      byStep = scales.batlow.map(() => []);
      match.forEach((row, i) => row.forEach((n, j) => byStep[clamp(Math.round(16 * n / used) - 5, 0, 11)].push([i, j])));
    }
    compare();
    const sorted = (key) => [...s.animals.keys()].sort((i, j) => key(i) - key(j) || s.animals[i].name.localeCompare(s.animals[j].name));
    const name = (i) => s.animals[i].name;
    const these = () => (used === T ? "the 16 traits" : used === 1 ? "the 1 chosen trait" : `the ${used} chosen traits`);
    function closest() {  // the two kinds whose animals match most, on average
      const pairs = KINDS.flatMap((_, p) => KINDS.slice(0, p).map((__, q) => [q, p]));
      const mean = ([p, q]) => { const cells = match.flatMap((row, i) => (s.animals[i].kind === p ? row.filter((_, j) => s.animals[j].kind === q) : [])); return sum(cells) / cells.length; };
      return pairs.reduce((kept, pair) => (mean(pair) > mean(kept) ? pair : kept)).map((k) => KINDS[k][1]);
    }
    function patterns() {  // how many different animals the chosen traits can tell apart, and how many of those mix kinds
      const kinds = {};
      s.animals.forEach((a) => (kinds[[...a.traits].filter((_, k) => counts[k]).join("")] ??= new Set()).add(a.kind));
      return [Object.keys(kinds).length, Object.values(kinds).filter((found) => found.size > 1).length];
    }
    let chosen = s.animals.findIndex((a) => a.name === "dolphin"), order = 0, rows = [], pair = null, cell = 1, frame = 0;
    // On a touch screen, a square that shows a pair has the reader's finger: its note says where to scroll the page.
    const finger = matchMedia("(pointer: coarse)").matches, HOLD = " Drag to read other pairs. To scroll the page, swipe outside the square.";
    const words = (held = pair) => ORDERS[order][2]() + (finger && held ? HOLD : "");
    let reading = false;  // a drag is on its way from pair to pair
    let from = new Float32Array(N), started = -Infinity;
    const to = new Float32Array(N);
    const ORDERS = [
      ["Name", () => sorted(() => 0), () => "In order of <b>name</b>, the square says little: animals that are alike lie scattered over it."],
      ["Kind", () => sorted((i) => s.animals[i].kind), () => {
        const [one, other] = closest();
        return `By <b>kind</b> of animal${used === T ? ", each kind is a block on the diagonal" : `, compared on ${these()}`}. Away from the diagonal, the ${one} come closest to the ${other}.`;
      }],
      ["Clustered", () => tree, () => (used === T
        ? "<b>Clustered</b>: a tree built from the 16 traits alone (way 10) puts like beside like. The same blocks appear, though the kinds were never used. The tortoise lies between the mammals and the birds."
        : ((([found, mixed]) => `<b>Clustered</b> on ${these()} alone. On these, the 100 animals come in only ${found} different combinations, and ${mixed} of those hold${mixed === 1 ? "s" : ""} more than one kind of animal. What is alike depends on what is compared.`)(patterns())))],
      ["Typical", () => sorted((i) => -typical[i]), () => {
        const [first, last] = [0, N - 1].map((at) => sorted((i) => -typical[i])[at]);
        return `From the most <b>typical</b> animal to the least. The ${name(first)} shares ${typical[first].toFixed(1)} of ${these()} with another animal on average, the ${name(last)} only ${typical[last].toFixed(1)}.`;
      }],
      ["", () => sorted((i) => inTree[i] - 1000 * match[chosen][i]), () => `As the <b>${name(chosen)}</b> sees it: the animals most like it come first. Tap a cell for the view from the animal of its row.`],
    ];
    const mark = buttons(s, ORDERS.map(([word]) => word), (k) => show(k)), last = s.$(".controls").lastChild;
    const keys = s.$(".keys");
    keys.innerHTML = kindKeys(s, "color").map(([swatch, words]) => `<span>${swatch}${words}</span>`).join("");
    keys.insertAdjacentHTML("afterend", `<div class="ramp"><div class="bar"><span></span><span class="steps">${"<i></i>".repeat(12)}</span><span></span></div></div>`);
    s.$(".ramp").querySelectorAll("i").forEach((node, step) => tint(node, scales.batlow, step));
    // The tick boxes, open from the start: behind a closed line, few readers found them. The line still closes them.
    s.$(".controls").insertAdjacentHTML("afterend", `<details class="traits on-screen" open><summary>Traits that count: <b></b></summary>
      <div>${s.traits.map((t) => `<label><input type="checkbox" checked>${TRAIT_WORDS[t] ?? t}</label>`).join("")}<button type="button" class="quiet">All 16</button></div></details>`);
    const ticks = [...s.$(".traits").querySelectorAll("input")];
    function legendWords() {  // the two ends of the scale, and how many traits count
      const least = Math.ceil(5.5 * used / 16) - 1, [low, high] = s.$(".bar").querySelectorAll(":scope > span:not(.steps)");
      low.textContent = used === 1 ? "differs" : least ? `${least} or fewer` : "none";
      high.textContent = used === 1 ? "matches" : `all ${used} match`;
      s.$(".traits b").textContent = used === T ? "all 16" : `${used} of the 16`;
    }
    legendWords();

    // Where each row is now. A row starts later the lower its new place, so the new order rolls down the square.
    const ease = (t) => { const u = clamp(t, 0, 1); return u * u * (3 - 2 * u); };
    const places = (now) => from.map((start, i) => start + (to[i] - start) * ease((now - started - to[i] / N * SPREAD) / MOVE));
    function draw(now = performance.now()) {
      const css = getComputedStyle(canvas), dark = css.getPropertyValue("--night").trim() !== "0%";
      const p = places(now), edge = (v) => Math.round((STRIP + v) * cell);
      const low = [...p].map(edge), size = [...p].map((v, i) => edge(v + 1) - low[i]);  // each row's top, and its height
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      byStep.forEach((cells, step) => {
        ctx.beginPath();
        for (const [i, j] of cells) ctx.rect(low[j], low[i], size[j], size[i]);
        ctx.fillStyle = scales.batlow[dark ? step : 11 - step];  // more alike stands out from the page, as in the figure on color
        ctx.fill();
      });
      const strip = Math.round(4 * cell);
      s.animals.forEach((a, i) => {
        ctx.fillStyle = css.getPropertyValue(`--cat-${a.kind}`);
        ctx.fillRect(0, low[i], strip, size[i]);
        ctx.fillRect(low[i], 0, size[i], strip);
      });
      const moving = now - started < MOVE + SPREAD;
      canvas.classList.toggle("taken", !!pair);  // site.css: with a pair shown, every drag of a finger is the square's
      tag.hidden = moving || !pair;
      if (!tag.hidden) {  // one pair: its row and its column stay as they are, and the rest steps back
        const [i, j] = pair, start = edge(0), end = edge(N), scale = canvas.offsetWidth / canvas.width;
        ctx.fillStyle = css.getPropertyValue("--card");
        ctx.globalAlpha = .55;
        for (const [x, wide] of [[start, low[j] - start], [low[j] + size[j], end - low[j] - size[j]]]) {
          for (const [y, tall] of [[start, low[i] - start], [low[i] + size[i], end - low[i] - size[i]]]) ctx.fillRect(x, y, wide, tall);
        }
        ctx.globalAlpha = 1;
        tag.innerHTML = i === j ? `<b>${name(i)}</b>` : `<div><b>${name(i)}</b> and <b>${name(j)}</b></div><span>${match[i][j]} of ${these()} match${used === 1 ? "es" : ""}</span>`;
        s.pin(canvas.offsetLeft + (low[j] + size[j] / 2) * scale, canvas.offsetTop + low[i] * scale);
      }
      if (moving && !frame) frame = requestAnimationFrame((time) => { frame = 0; draw(time); });
    }
    function show(k, slide = !s.still) {
      const now = performance.now();
      from = places(now);
      order = k;
      rows = ORDERS[k][1]();
      rows.forEach((i, at) => { to[i] = at; });
      started = slide ? now : -Infinity;
      mark(k);
      last.textContent = `From the ${name(chosen)}`;
      s.note(words());
      draw(now);
    }
    // As many pixels as the screen has under the canvas. A cell is seldom a whole number of them wide, so draw() rounds
    // every edge to a pixel: no edge is blurred, and a row is now and then one pixel taller than the next.
    function fit() {
      const wide = Math.round(canvas.clientWidth * (devicePixelRatio || 1));
      if (wide && canvas.width !== wide) canvas.width = canvas.height = wide;
      cell = canvas.width / (N + STRIP);
      draw();
    }
    function pairAt(event, nearest = false) {  // the two animals of the cell under the pointer, or null; or of the nearest cell
      const box = canvas.getBoundingClientRect(), at = (v) => Math.floor(v / box.width * (N + STRIP)) - STRIP;
      const [col, row] = [event.clientX - box.left, event.clientY - box.top].map((v) => (nearest ? clamp(at(v), 0, N - 1) : at(v)));
      return Math.min(col, row) >= 0 && Math.max(col, row) < N ? [rows[row], rows[col]] : null;
    }
    // A tap names a cell's pair, and makes the animal of its row the one that the last button orders by. A mouse names
    // the pair it is over. (A mouse that lies still while the page scrolls under it has not moved, and joins nothing.)
    function settle() {
      if (pair) [chosen] = pair;
      last.textContent = `From the ${name(chosen)}`;
      if (pair && order === 4) return show(4);
      s.note(words());
      draw();
    }
    canvas.addEventListener("click", (event) => { pair = pairAt(event); settle(); });
    // A drag reads one pair after another, with a mouse or a finger: the owner asked for it on 27 December 2026. The
    // rows wait until the drag ends, so that nothing slides away under the pointer. Which drags of a finger are the
    // square's is plot.js's to say: a sideways one, and every one once a pair is shown (a tap beside the cells lets go).
    const read = (at) => { pair = pairAt(at, true); draw(); };
    turnable(canvas, {
      every: () => !!pair,
      begin(at) { reading = true; s.stopPlay(); read(at); },
      by: (dx, dy, at) => read(at),
      end() { reading = false; settle(); },
    });
    canvas.addEventListener("pointermove", (event) => {
      if (reading || event.pointerType !== "mouse" || !(event.movementX || event.movementY)) return;
      s.stopPlay();
      pair = pairAt(event);
      draw();
    });
    canvas.addEventListener("pointerleave", (event) => { if (event.pointerType === "mouse") { pair = null; draw(); } });
    // A trait is ticked or unticked: every pair is compared anew, and the rows slide to where the order now puts them.
    function recount(event) {
      if (event.target.tagName === "BUTTON") ticks.forEach((tick) => { tick.checked = true; });
      else if (!ticks.some((tick) => tick.checked)) event.target.checked = true;  // one trait has to count
      ticks.forEach((tick, k) => { counts[k] = tick.checked; });
      compare();
      legendWords();
      pair = null;
      show(order);
    }
    s.$(".traits").addEventListener("change", recount);
    s.$(".traits button").addEventListener("click", recount);
    s.notes = ORDERS.map((_, k) => { order = k; return words(true); });  // each with the room it takes at its longest
    show(s.still ? 2 : 0, false);  // standing still, and so on paper: the order that the traits alone give
    redrawOn(canvas, fit);
    // Its own play: one order after another, each time by a slide.
    return [(k) => show((k + 1) % ORDERS.length), 5000];
  },

  lines(s) {
    s.draw(new Set(["color"]));
    s.put(s.mapped);
    let v = 1, of = null;
    const set = slider(s, "Join more animals", 6, "Each step asks one trait fewer of two animals before a line joins them.", (value) => { v = value; show(); });
    function show() {
      const least = 16 - v, count = s.join(least, of), who = of === null ? "animals" : `the ${s.animals[of].name} and those`;
      const alone = s.animals.filter((a, i) => !s.animals.some((b, j) => j !== i && alike(a, b) >= least));  // no line reaches them
      s.only(of === null ? null : (a, i) => i === of || alike(a, s.animals[of]) >= least);
      s.note(`${count} ${count === 1 ? "line" : "lines"}, between ${who} that match on ${least === 16 ? "all 16" : `at least ${least} of the 16`} traits. `
        + (of !== null ? "Tap it again for all the lines." : alone.length === 1 ? `Only the ${alone[0].name} has no line yet: an outlier.` : least > 14 ? "They stay inside the clusters." : least > 13 ? "The first long lines appear." : least > 11 ? "The long lines start to hide the short ones." : "Everything is joined, so nothing stands out."));
    }
    s.svg.addEventListener("click", (event) => {
      const i = s.nearest(event);
      of = i === of ? null : i;
      if (of !== null) for (v = 0; v < 6 && s.join(16 - v, of) < 4; v++);  // far enough to reach a few animals
      set(v);
    });
    set(1);
    return [(k) => { of = null; set([2, 3, 4, 6, 3, 1, 0, 1][k % 8]); }, 1700];
  },

  boundaries(s, { regions, merged, reruns, borders }) {
    s.draw(new Set(["color"]));
    s.put(s.mapped);
    s.names(s.animals.map((_, i) => i));
    s.regions(true);
    s.doubt();
    s.svg.classList.add("bordered", "atlas");
    const the = (g) => `the ${regions[g][0].replace("\n", " ").toLowerCase()}`, seal = s.animals.find((a) => a.name === "seal");
    const [first, second] = [the(merged[0][0]), the(merged[0][1])];  // the two groups that the reruns most often make one
    // What the note says from far, from halfway and from close by: of the one run, and of the reruns.
    const WORDS = [
      ["Seven countries. From far away the borders carry the message, and names of animals would only be in the way.",
        "Closer: the borders fade as the first names appear.",
        "From close by, the names say enough. The seal and the sea lion are neighbors, in two countries."],
      [`Run ${reruns} times: the more of the runs drew a border, the thicker and darker it is. ${first[0].toUpperCase()}${first.slice(1)} and ${second} are one country in ${merged[0][2]}% of them.`,
        "Closer: the borders fade as the first names appear.",
        `From close by, the names say enough. Over the ${reruns} runs, the seal lands with ${the(seal.group)} in ${seal.sure}%, and with ${the(seal.next)} instead in ${seal.nextSure}%.`],
    ];
    // The reruns one at a time (stepper). borders.json holds every edge that some rerun drew, and for each rerun the
    // edges it drew, as a hexadecimal number with one bit for each edge.
    let all = null, run = 0;
    const edges = (k) => (k ? all.edges.filter((_, e) => parseInt(all.runs[k - 1][e >> 2], 16) >> (e & 3) & 1).join("") : borders);
    const told = (k, groups) => `<b>Run ${k} of ${reruns}</b> found ${groups} groups. A border that most runs share stays dark as you drag.`;
    s.notes = [...WORDS.flat(), told(reruns, 13)];  // room for the longest note: no rerun found more than 13 groups
    let many = true, zoom = 0;  // one run draws every border as a fact; the reruns say how often each one returns
    const set = slider(s, "Zoom in", 100, "Zooms in on the map: the names of the regions make way for those of the animals.", (v) => {
      zoom = v;
      const z = 1 + 4 * (v / 100), w = W / z, h = H / z, close = clamp((z - 1) / 1.6, 0, 1);
      const [cx, cy] = [200 + 98 * close, 160 - 68 * close];  // towards the coast where the sea lion and the seal part
      s.svg.setAttribute("viewBox", `${clamp(cx - w / 2, 0, W - w)} ${clamp(cy - h / 2, 0, H - h)} ${w} ${h}`);
      s.svg.style.setProperty("--zoom", z);
      s.svg.style.setProperty("--far", clamp(1.8 - z * .55, 0, 1));
      s.svg.style.setProperty("--near", clamp(z * .8 - 1.5, 0, 1));
      const rerun = !many && run;  // what the notes say of the seal holds for the run of this article, not for a rerun
      s.note(rerun && z < 2 ? told(run, all.groups[run - 1]) : rerun && z >= 3.2 ? `From close by, the names say enough. Zoom out for the borders of run ${run}.`
        : WORDS[+many][z < 2 ? 0 : z < 3.2 ? 1 : 2]);
    });
    const border = s.$(".border"), trail = s.$(".trail");
    stepper(s, reruns, "borders.json", "Drag the Run slider slowly, then fast, to see the uncertainty of each border.", (on, k, data) => {
      if (on) trail.innerHTML = "";
      else if (k !== run) {
        if (!many) {  // the borders of the run before stay for a moment and fade, under those of the run shown
          trail.insertAdjacentHTML("beforeend", `<path d="${border.getAttribute("d")}"/>`);
          trail.lastChild.addEventListener("animationend", (event) => event.target.remove());
          if (trail.children.length > 60) trail.firstChild.remove();
        }
        all = data;
        border.setAttribute("d", edges(run = k));
        zoom = 0;  // borders are for a view from far
      }
      many = on;
      s.svg.classList.toggle("reruns", on);
      set(zoom);
    });
    let t = 0;
    return [() => set(50 - 50 * Math.cos((t += 1) * .012)), 50];
  },

  shading(s, { regions, merged, reruns }) {
    s.draw(new Set());
    s.put(s.mapped);
    s.names(s.named);
    s.svg.classList.add("clouds");
    // A key of the seven colors: without it, a reader learns a group's name only by a tap.
    s.$(".keys").innerHTML = regions.map(([name], g) => `<span><i class="tint k${TINTS[g]}${DEEPER.has(g) ? " deeper" : ""}"></i>${name.replace("\n", " ")}</span>`).join("");
    const the = (g) => (g === NEW ? "a new group" : `the ${regions[g][0].replace("\n", " ").toLowerCase()}`);
    // What the reruns say: of a tapped animal, how often it lands here and elsewhere; of a group, with which other it is often one.
    const doubt = (g, a) => {
      if (a) return ` Over ${reruns} runs the ${a.name} lands with them in ${a.sure}%${a.nextSure >= 20 ? `, and with ${the(a.next)} instead in ${a.nextSure}%` : ""}.`;
      const pair = merged.find(([x, y]) => x === g || y === g);
      return pair ? ` In ${pair[2]}% of ${reruns} runs they are one group with ${the(pair[0] === g ? pair[1] : pair[0])}.` : "";
    };
    const words = (g, a) => (g === null ? `Seven groups in this run, found by the Louvain algorithm from the traits alone; most of ${reruns} more runs found 5, 6 or 7. The paler a cloud, the less often those runs kept the animal in its group; two colors mix where it often lands in another. Tap one.`
      : `${regions[g][0].replace("\n", " ")}: ${counts(s.animals.filter((x) => x.group === g))}.${doubt(g, a)}`);
    // One run at a time (stepper): every cloud at full strength, in the color of the group that its animal is with in
    // that run, and in gray where that is a group the run of this article does not have. groups.json holds one character
    // for each animal in each rerun. The cloud that an animal had in the run before fades out under its new one.
    let many = true, run = 0, now = null, picked = null, clouds = [];  // now: the group of each animal in the run shown
    const past = new Map(), own = s.animals.map((a) => a.group), with_ = (i) => (many ? own[i] : now[i]);
    const one = (a) => {
      if (!run) return a ? words(a.group, a) : "<b>The run of this article</b>: seven groups, each drawn as a fact. Drag the Run slider to see where other runs put the animals.";
      const g = a && now[s.animals.indexOf(a)], moved = now.filter((x, i) => x !== own[i]).length;
      return a ? `In run ${run} the ${a.name} is with ${the(g)}${g === a.group ? ", as in the run of this article" : `; in the run of this article, with ${the(a.group)}`}.${doubt(a.group, a)}`
        : `<b>Run ${run} of ${reruns}</b>: ${moved} of the ${now.length} animals ${moved === 1 ? "is" : "are"} with another group than in the run of this article. Gray is a group that it does not have.`;
    };
    const tour = [3, 0, 5, null];  // the groups that its own play shows
    s.notes = [...tour.map((g) => words(g)), `<b>Run ${reruns} of ${reruns}</b>: 40 of the 100 animals are with another group than in the run of this article. Gray is a group that it does not have.`,
      `In run ${reruns} the sea lion is with the peaceful mammals; in the run of this article, with the hunting mammals. Over ${reruns} runs the sea lion lands with them in 28%, and with the peaceful mammals instead in 56%.`];
    const about = (g, a = null) => {
      picked = a;
      if (g !== null) { past.forEach((cloud) => cloud.remove()); past.clear(); }  // one group shows alone: nothing fades over it
      s.$(".shade").querySelectorAll("circle").forEach((c) => c.classList.toggle("dim", g !== null && c.dataset.group !== String(g)));
      s.$(".names").querySelectorAll("text").forEach((t, k) => t.classList.toggle("dim", g !== null && with_(s.named[k]) !== g));
      s.note(many ? words(g, a) : one(a));
    };
    s.svg.addEventListener("click", (event) => { const i = s.nearest(event); i === null ? about(null) : about(with_(i), s.animals[i]); });
    // The line under the slider is the owner's (29 December 2026), and the line of the borders follows it.
    stepper(s, reruns, "groups.json", "Drag the Run slider slowly, then fast, to see the uncertainty of each group. Also tap an animal first, then repeat the drag to see the stability of the grouping for that one item.", (on, k, data) => {
      s.svg.classList.toggle("one-run", !on);
      if (on) {
        s.shade(true);  // the picture of all the runs, drawn anew
        past.clear();
        clouds = [...s.$(".shade").querySelectorAll("circle")].slice(0, own.length);  // one for each animal, before the second clouds
        many = true;
        return about(null);
      }
      const next = k ? [...data.runs[k - 1]].map((c) => (c === "-" ? NEW : +c)) : own, fades = !many && !picked;
      clouds.forEach((cloud, i) => {
        const [was, g] = [now?.[i], next[i]];
        past.get(`${i} ${g}`)?.remove();  // it has this color again
        if (fades && was !== g) {
          const before = cloud.cloneNode();
          before.classList.add("past");
          cloud.before(before);
          past.get(`${i} ${was}`)?.remove();
          past.set(`${i} ${was}`, before);
          before.addEventListener("animationend", () => before.remove());
        }
        s.tint(cloud, g);
      });
      [many, run, now] = [false, k, next];
      about(picked ? now[s.animals.indexOf(picked)] : null, picked);
    });
    return [(k) => about(tour[k % 4]), 3400];
  },

  animation(s, { tree, leaves }) {
    s.draw(new Set(["color"]));
    const n = s.animals.length, cuts = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 24, 36, 58], rank = Object.fromEntries(leaves.map((leaf, k) => [leaf, k]));
    // The groups that are left when the last k - 1 merges of the tree are undone.
    const members = (node) => (node < n ? [node] : tree[node - n].slice(0, 2).flatMap(members));
    const cut = (k) => {
      let open = [2 * n - 2];
      while (open.length < k) { const top = Math.max(...open); open = open.filter((node) => node !== top).concat(tree[top - n].slice(0, 2)); }
      return open.map(members);
    };
    const settle = (groups) => {  // a disc of markers for each group, near its members' place on the map, and pushed off the others
      const discs = groups.map((own) => ({ own: own.sort((a, b) => s.animals[a].kind - s.animals[b].kind || rank[a] - rank[b]), r: 9.1 * Math.sqrt(own.length) + 3,
        x: sum(own.map((i) => s.animals[i].x)) / own.length, y: sum(own.map((i) => s.animals[i].y)) / own.length }));
      for (let step = 0; step < 400; step++) {
        for (const a of discs) for (const b of discs) {
          if (a === b) continue;
          const dx = a.x - b.x || .01, dy = a.y - b.y || .01, far = Math.hypot(dx, dy), over = a.r + b.r + 3 - far;
          if (over > 0) { a.x += dx / far * over * .3; a.y += dy / far * over * .3; }
        }
        for (const a of discs) { a.x = clamp(a.x, a.r + 1, W - a.r - 1); a.y = clamp(a.y, a.r + 1, H - a.r - 1); }
      }
      return discs;
    };
    const plan = cuts.map((k) => settle(cut(k)));
    // The tree's own picture: the leaves stand at FOOT, and a merge at its height in the tree. It is tall, so that the
    // many low merges can be told apart (the owner asked for more vertical stretch, 27 December 2026).
    const FOOT = 170, top = tree.at(-1)[2], level = (h) => FOOT - h / top * (FOOT - 8);
    s.$(".zoo").insertAdjacentHTML("afterend", `<svg class="tree" viewBox="0 0 ${W} ${FOOT + 6}" role="img" aria-label="The tree behind the groups" hidden>${branches()}<path class="cut"/></svg>`);
    function branches() {
      const at = {};
      leaves.forEach((leaf, k) => (at[leaf] = [4 + k * (W - 8) / (n - 1), FOOT]));
      const d = tree.map(([a, b, h], k) => { const [xa, ya] = at[a], [xb, yb] = at[b], y = level(h); at[n + k] = [(xa + xb) / 2, y]; return `M${xa.toFixed(1)} ${ya.toFixed(1)}V${y.toFixed(1)}H${xb.toFixed(1)}V${yb.toFixed(1)}`; });
      return `<path d="${d.join("")}"/>${leaves.map((leaf) => `<circle class="k${s.animals[leaf].kind}" cx="${at[leaf][0].toFixed(1)}" cy="${FOOT + 2}" r="1.8"/>`).join("")}`;
    }
    const set = slider(s, "Go deeper into the tree", cuts.length - 1, "Cuts the tree lower down: more clusters, and smaller ones.", (v) => {
      const discs = plan[v], places = [], k = cuts[v];
      s.tell(null);
      discs.forEach(({ own, x, y, r }) => own.forEach((i, m) => {
        const far = own.length === 1 ? 0 : (r - 3 - R) * Math.sqrt((m + .5) / own.length) * 1.04, angle = m * 2.39996;
        places[i] = [x + far * Math.cos(angle), y + far * Math.sin(angle)];
      }));
      s.put(places);
      s.$(".rings").innerHTML = discs.map(({ x, y, r }) => `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}"/>`).join("");
      const [upper, lower] = [k === 1 ? top * 1.06 : tree[n - k][2], tree[n - 1 - k]?.[2] ?? 0], y = level((upper + lower) / 2);
      s.$(".tree .cut").setAttribute("d", `M0 ${y.toFixed(1)}H${W}`);
      const large = discs.map(({ own }) => own.map((i) => s.animals[i])).sort((a, b) => b.length - a.length);
      s.note(k === 1 ? "One group: all 100 animals. Go deeper to split it." : k < 7 ? `${k} groups: ${large.map(counts).join("; ")}.`
        : `${k} groups, the largest of ${large[0].length} animals. ${k > 30 ? "At this depth a group holds only animals with the same 16 traits, or nearly." : `On their own: ${list(large.filter((g) => g.length === 1).map((g) => g[0].name).slice(0, 5))}.`}`);
    });
    // The text speaks of "a human-controlled slider, or an uncontrolled video sequence": the reader tries both.
    s.$(".controls").insertAdjacentHTML("beforeend", `<p class="pace">${PACE.true}</p><button type="button" aria-pressed="true">Human control</button>
      <button type="button" aria-pressed="false">Show the hidden tree</button>`);
    const [hand, button] = s.$(".controls").querySelectorAll("button"), picture = s.$(".tree");
    hand.addEventListener("click", () => {
      const on = Boolean(s.alone);  // the control comes back, or goes
      s.alone = s.$("input").disabled = !on;
      hand.setAttribute("aria-pressed", on);
      s.$(".pace").textContent = PACE[on];
      s.$(".note").setAttribute("aria-live", on ? "polite" : "off");  // a note that changes by itself is not read out
      s.play();
    });
    const reveal = (on) => { picture.toggleAttribute("hidden", !on); button.setAttribute("aria-pressed", on); };
    button.addEventListener("click", () => reveal(picture.hasAttribute("hidden")));
    set(3);
    reveal(s.still);
    return [(k) => set([4, 5, 7, 9, 12, 9, 5, 2, 1, 0, 1, 2, 3][k % 13]), 1900];
  },

  all(s) {
    const ways = ["shape", "color", "texture", "labels", "size", "proximity", "lines", "boundaries", "shading", "animation"];
    let on = new Set();
    const pair = ["tortoise", "ostrich"].map((name) => s.animals.findIndex((a) => a.name === name)), [a, b] = pair.map((i) => s.animals[i]);
    const differ = s.traits.filter((_, i) => a.traits[i] !== b.traits[i]).map((t) => TRAIT_WORDS[t] ?? t);
    s.$(".keys").innerHTML = ways.map((w) => `<button type="button" aria-pressed="false">${w[0].toUpperCase()}${w.slice(1)}</button>`).join("");
    const switches = [...s.$(".keys").children];
    const mark = buttons(s, ["One message", "All ten"], (k) => (k ? show(new Set(ways)) : message()));
    // The animals that fewer than half of the reruns keep in their group: they lie between two clusters.
    const between = s.animals.map((x, i) => [x.sure, i]).filter(([sure]) => sure < 50).sort((x, y) => x[0] - y[0]).map(([, i]) => i);
    function show(now, words) {
      const arriving = now.has("animation") && !on.has("animation");
      on = now;
      switches.forEach((button, k) => button.setAttribute("aria-pressed", on.has(ways[k])));
      mark(on.size === 10 ? 1 : words ? 0 : null);
      s.tell(null);
      s.only(null);
      s.svg.classList.remove("message");
      s.draw(on);
      s.put(on.has("proximity") ? s.mapped : s.scattered);
      const map = on.has("proximity"), named = on.has("labels");  // lines, borders and shades belong to the map
      // On the map one label names a whole cluster, and only the animals between two clusters keep a name of their own.
      s.regions(map && named);
      s.label(!named ? [] : map ? between : s.animals.map((_, i) => i).filter((i) => i % 3 === 0), map);
      s.join(map && on.has("lines") ? 14 : 17);
      s.svg.classList.toggle("bordered", map && on.has("boundaries"));
      s.shade(map && on.has("shading"));
      if (arriving) { s.svg.classList.remove("arrive"); void s.svg.getBoundingClientRect(); s.svg.classList.add("arrive"); }
      if (!on.has("animation")) s.svg.classList.remove("arrive");
      const waiting = ["lines", "boundaries", "shading"].filter((w) => on.has(w));
      s.note(words ?? (on.size === 0 ? "A hundred equal markers. Switch on a way to show what belongs together."
        : !map && waiting.length ? `Switch on proximity too: ${list(waiting)} need${waiting.length === 1 ? "s" : ""} the map.`
        : `${on.size} of the 10 switches ${on.size === 1 ? "is" : "are"} on. ${on.size > 5 ? "What was the message again?" : on.size > 3 ? "Each one asks for attention."
          : map && named ? `A label names each cluster. Only the ${between.length} animals between two clusters keep a name of their own.` : ""}`));
    }
    function message() {
      show(new Set(["proximity", "labels", "lines"]), `Three ways, one message: a tortoise and an ostrich match on ${alike(a, b)} of 16 traits. Only ${list(differ)} set them apart.`);
      s.only((_, i) => pair.includes(i));
      s.regions(false);
      s.$(".names").innerHTML = pair.map((i, k) => `<text x="${s.mapped[i][0] + (k ? -9 : 9)}" y="${s.mapped[i][1]}" style="text-anchor: ${k ? "end" : "start"}">${s.animals[i].name}</text>`).join("");
      s.$(".lines").innerHTML = `<path d="M${a.x} ${a.y}L${b.x} ${b.y}" stroke-width="3"/>`;
      s.svg.classList.add("message");
    }
    switches.forEach((button, k) => button.addEventListener("click", () => {
      const now = new Set(on);
      now.has(ways[k]) ? now.delete(ways[k]) : now.add(ways[k]);
      show(now);
    }));
    // "Animation" brings the markers in one after another, group by group.
    s.animals.map((x, i) => [x.group * 1000 + Math.hypot(x.x - 200, x.y - 160), i]).sort((x, y) => x[0] - y[0])
      .forEach(([, i], turn) => s.$(".markers").children[i].style.setProperty("--turn", turn));
    message();
    // Its own play: from nothing to all ten, one at a time, and then back to one message.
    const order = ["proximity", "color", "shape", "size", "texture", "lines", "shading", "boundaries", "labels", "animation"];
    return [(k) => { const m = (k + 1) % 13; m === 0 || m > 11 ? message() : show(new Set(order.slice(0, m - 1))); }, 1500];
  },
};

// "13 fish with the dolphin and seal": the kinds in a group, the commonest first, and a few of a kind by their names.
function counts(own) {
  const kinds = KINDS.map(([, words], k) => [own.filter((a) => a.kind === k), words]).filter(([g]) => g.length).sort((a, b) => b[0].length - a[0].length);
  const [first, ...rest] = kinds.map(([g, words], k) => (g.length === 1 || (k && g.length < 4) ? `the ${list(g.map((a) => a.name))}` : `${g.length} ${words}`));
  return rest.length ? `${first} with ${rest.join(", and ")}` : first;
}

const ALT = {
  shape: "100 animals as markers in random places. The marker's shape gives the kind of animal.",
  color: "100 animals as markers in random places. The color gives the kind of animal.",
  texture: "100 animals as markers in random places. The fill tells whether the animal flies or lives in water.",
  labels: "100 animals as markers with shape, color and texture, and a popup that explains one of them.",
  proximity: "100 animals on a map where like stands beside like. Each kind of animal forms its own cluster.",
  lines: "The map of the animals, with lines between those that match on most traits.",
  heatmap: "A square with a row and a column for each of the 100 animals. The color of a cell gives the number of traits on which its two animals match. The buttons change the order of the rows and columns.",
  boundaries: "The map of the animals, divided by borders into seven regions.",
  shading: "The names of the animals on the map, over soft clouds of color, one for each group.",
  animation: "100 animals gathered into groups, which split as the slider goes deeper into a tree.",
  all: "The map of the animals, with one line drawn heavily between the tortoise and the ostrich.",
};

export default async function (box, { still }) {
  const data = await load(), cue = box.dataset.cue;
  const s = Object.assign(sheet(box, data, new Set(), ALT[cue]), { still, traits: data.traits, named: data.named });
  const [step, every] = FIGURES[cue](s, data);
  let timer = 0, k = 0, touched = false;
  // It plays by itself until the reader joins in, and again for as long as the reader gives the control away
  // (s.alone). The reader asked for that play, so it also runs where the moving figures are switched off.
  const play = s.play = () => {
    clearInterval(timer);
    if (s.alone ? box.classList.contains("in-view") : s.onscreen && !touched) timer = setInterval(() => step(k++), every);
  };
  const join = s.stopPlay = () => {
    if (s.alone) return;
    clearInterval(timer);
    if (touched) return;
    touched = s.joined = true;  // from here on the figure is the reader's
    box.classList.add("joined");
    s.$(".note").setAttribute("aria-live", "polite");
    s.onJoin?.();
  };
  for (const kind of ["click", "input"]) box.addEventListener(kind, join, { capture: true });
  s.svg.addEventListener("pointermove", (event) => event.pointerType === "mouse" && s.nearest(event) !== null && join());
  return {
    start() { s.onscreen = true; s.wake?.(); play(); },
    stop() { s.onscreen = false; play(); },
  };
}
