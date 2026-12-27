// A cube of batch data becomes a table, and the table becomes a map. The cube is ten sheets, one for
// each sensor, with a row for each batch. The slider takes the sheets off one by one and lays them
// side by side; then each row, now 1000 numbers long, shrinks to the dot that a PCA gives it. Tap a
// dot to ask about its batch. Until touched, the figure plays by itself.
//
// nylon.png holds the data itself and batches.json the scores: make_data.py makes both.

import { clamp, drag, frame, redrawOn, scales } from "/site-assets/js/plot.js";

const RANGE = { x: [-52, 76], y: [-36, 48] }, MOMENTS = 100, BELOW = 0, ABOVE = 1;
const ease = (p) => { const q = clamp(p, 0, 1); return q * q * (3 - 2 * q); };
const between = (from, to, p) => from.map((v, i) => v + (to[i] - v) * p);
// Item i of n takes its turn: each move lasts `long` of the whole, and the moves overlap.
const turn = (p, i, n, long) => ease((p - (1 - long) * (i / (n - 1))) / long);

export default async function (box, { still }) {
  box.innerHTML = `
    <canvas class="unfold" role="img" aria-label="Data of 55 nylon batches: a cube of ten sheets that unfolds into a table, whose rows become dots on a map of the batches."></canvas>
    <div class="controls"><label for="unfold-batches">Unfold</label><input id="unfold-batches" type="range" min="0" max="2" step="0.01" value="${still ? 2 : 0}" data-hint="First half: the ten sheets come off the cube and lie side by side. Second half: each row shrinks to one dot."></div>
    <p class="note"></p>`;
  const canvas = box.querySelector("canvas"), slider = box.querySelector("input"), note = box.querySelector(".note");
  const [grey, { nylon }] = await Promise.all([picture("nylon.png"), fetch(new URL("batches.json", import.meta.url)).then((r) => r.json())]);
  const N = nylon.batches.length, K = nylon.sensors.length;
  let tinted = null, tint = "", chosen = null, touched = still, frameId = 0, began = 0;

  // The data in the colours of the page: teal below the average batch, ochre above it.
  function colourIn(c) {
    if (tint === c.accent) return;
    tint = c.accent;
    const [middle, ...sides] = [c.card, c.accent, c.ochre].map(rgb);
    const data = new ImageData(grey.width, grey.height);
    for (let i = 0; i < grey.data.length; i += 4) {
      const v = (grey.data[i] - 128) / 127, side = sides[v < 0 ? BELOW : ABOVE];
      for (let k = 0; k < 3; k++) data.data[i + k] = middle[k] + (side[k] - middle[k]) * Math.min(1, Math.abs(v) * 1.4);
      data.data[i + 3] = 255;
    }
    tinted = Object.assign(document.createElement("canvas"), { width: grey.width, height: grey.height });
    tinted.getContext("2d").putImageData(data, 0, 0);
  }

  function draw() {
    const at = Number(slider.value), sheets = Math.min(at, 1), rows = Math.max(at - 1, 0);
    const percent = nylon.explained.map((r) => `[${(100 * r).toFixed(1)}%]`);
    const f = frame(canvas, rows ? { ...RANGE, xLabel: `Component 1 ${percent[0]}`, yLabel: `Component 2 ${percent[1]}` } : RANGE);
    const { ctx, c, w, h } = f;
    colourIn(c);
    ctx.imageSmoothingEnabled = false;
    const table = [10, h * 0.24, w - 20, h * 0.52];
    if (!rows) drawSheets(ctx, c, w, h, sheets, table);
    else {
      ctx.globalAlpha = ease(rows * 2 - 1);
      f.line([...nylon.ellipse, nylon.ellipse[0]], c.muted, 1.5, [5, 4]);
      ctx.globalAlpha = 1;
      drawRows(f, rows, table);
    }
    say(at);
  }

  function drawSheets(ctx, c, w, h, sheets, table) {
    const wide = w * 0.5, high = h * 0.52, step = [w * 0.034, -h * 0.03];
    for (let j = K - 1; j >= 0; j--) {  // from the back of the cube to the front
      const inCube = [w * 0.08 + j * step[0], h * 0.4 + j * step[1], wide, high];
      const inTable = [table[0] + (j * table[2]) / K, table[1], table[2] / K, table[3]];
      const rect = between(inCube, inTable, turn(sheets, j, K, 0.4));
      ctx.drawImage(tinted, j * MOMENTS, 0, MOMENTS, N, ...rect);
      ctx.strokeStyle = c.muted; ctx.lineWidth = 0.75;
      ctx.strokeRect(...rect);
    }
    ctx.fillStyle = c.muted; ctx.textAlign = "left";
    ctx.globalAlpha = 1 - ease(sheets * 4);  // the cube's three sides
    ctx.fillText(`${MOMENTS} moments →`, w * 0.08, h * 0.4 + high + 16);
    ctx.fillText(`${K} sensors`, w * 0.08 + wide + K * step[0] * 0.55 + 8, h * 0.4 + high + (K * step[1]) / 2 + 8);
    ctx.save(); ctx.translate(w * 0.08 - 7, h * 0.4 + high); ctx.rotate(-Math.PI / 2);
    ctx.fillText(`${N} batches`, 0, 0); ctx.restore();
    ctx.globalAlpha = ease(sheets * 4 - 3);  // the table's two
    ctx.fillText(`${K} sensors × ${MOMENTS} moments: ${K * MOMENTS} columns`, table[0], table[1] - 8);
    ctx.fillText(`${N} rows, one for each batch`, table[0], table[1] + table[3] + 16);
    ctx.globalAlpha = 1;
  }

  function drawRows(f, rows, [left, top, width, height]) {
    const { ctx, c, px, py } = f, thick = height / N;
    nylon.batches.forEach((batch, i) => {
      const [x, y] = nylon.scores[i], go = turn(rows, i, N, 0.45);
      const [a, b, long, tall] = between([left, top + i * thick, width, thick], [px(x) - 4, py(y) - 4, 8, 8], go);
      if (go < 1) ctx.drawImage(tinted, 0, i, K * MOMENTS, 1, a, b, long, tall);
      else f.dot(x, y, nylon.poor.includes(batch) ? c.ochre : c.accent, 4.5);
    });
    if (chosen !== null && rows === 1) {
      const [x, y] = nylon.scores[chosen];
      ctx.beginPath(); ctx.arc(px(x), py(y), 9, 0, 2 * Math.PI); ctx.strokeStyle = c.fg; ctx.lineWidth = 2; ctx.stroke();
      f.text(x, y, nylon.batches[chosen], c.fg, x > 50 ? "right" : "left", [x > 50 ? -13 : 13, 4]);
    }
  }

  function say(at) {
    const text = chosen !== null && at === 2 ? about(nylon.batches[chosen])
      : at < 0.03 ? "A cube of data. Each sheet is one sensor, and each line across it is one batch of nylon, from start to end."
        : at < 1 ? "The sheets come off one by one, and are laid side by side."
          : at < 1.03 ? "Now it is a table. Teal is below the average batch at that moment, and ochre is above it."
            : at < 2 ? "Each row shrinks to one dot: its two scores in a principal component analysis."
              : "A map of all 55 batches. Similar batches lie together, and a batch outside the ellipse is unusual. The laboratory found poor quality in the ochre ones, which the model was not told. Tap a dot.";
    if (note.textContent !== text) note.textContent = text;
  }

  function about(batch) {
    const is = (list) => nylon[list].includes(batch);
    const quality = is("poor") ? "poor quality" : is("near") ? "quality close to the limit" : "good quality";
    const place = is("far") ? "It lies far from the others." : is("odd") ? "It breaks the pattern that the other batches follow, which a second plot shows."
      : is("poor") ? "Its ten sensors look like those of a good batch: they did not record what went wrong." : "Its sensors look like those of the others.";
    return `Batch ${batch}: ${quality}. ${place}`;
  }

  function touch() { touched = true; cancelAnimationFrame(frameId); frameId = 0; }
  function nearest(px, py) {
    const s = scales(canvas, RANGE), far = nylon.scores.map(([x, y]) => Math.hypot(s.px(x) - px, s.py(y) - py));
    const i = far.indexOf(Math.min(...far));
    return far[i] < 22 ? i : null;
  }
  // 1 s for the cube, 4 s to the table, 1.5 s there, 4 s to the map, 5 s there, and again.
  function play(now) {
    const t = ((now - began) / 1000) % 15.5;
    slider.value = t < 1 ? 0 : t < 5 ? (t - 1) / 4 : t < 6.5 ? 1 : t < 10.5 ? 1 + (t - 6.5) / 4 : 2;
    draw();
    frameId = requestAnimationFrame(play);
  }

  slider.addEventListener("input", () => { touch(); chosen = null; draw(); });
  drag(canvas, {
    grab: () => null, move() {},
    tap(px, py) {
      touch();
      if (Number(slider.value) < 2) slider.value = Math.min(2, Math.floor(Number(slider.value)) + 1);  // on to the next form
      else chosen = nearest(px, py);
      note.setAttribute("aria-live", "polite");
      draw();
    },
  });
  redrawOn(canvas, draw);
  draw();
  return {
    start() { if (!frameId && !touched) { began = performance.now(); frameId = requestAnimationFrame(play); } },
    stop() { if (!touched) { cancelAnimationFrame(frameId); frameId = 0; } },
  };
}

// The pixels of an image that lies beside this file.
async function picture(name) {
  const image = new Image();
  image.src = new URL(name, import.meta.url);
  await image.decode();
  const ctx = Object.assign(document.createElement("canvas"), { width: image.width, height: image.height }).getContext("2d");
  ctx.drawImage(image, 0, 0);
  return ctx.getImageData(0, 0, image.width, image.height);
}

// The red, green and blue of a colour as the stylesheet writes it: #0e6e68 or #fff.
function rgb(colour) {
  const hex = colour.length === 4 ? [...colour.slice(1)].map((d) => d + d).join("") : colour.slice(1);
  return [0, 2, 4].map((k) => parseInt(hex.slice(k, k + 2), 16));
}
