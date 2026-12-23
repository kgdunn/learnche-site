// A Run button under each ```python run block of an article. Python itself (Pyodide) runs in
// python-worker.js and downloads only on the first click. The blocks of one page are one script,
// so a click first runs, once, any earlier block of the page not yet run.

const script = document.querySelector("script[data-pyodide]");
const blocks = [...document.querySelectorAll(".run-python")];
const done = new Set();
const waiting = new Map();
let worker, nextId = 0, busy = false, plotly;

function getWorker(onStatus) {
  if (!worker) {
    const url = new URL(script.dataset.worker, location.href);  // with the hash of its content: never a stale worker
    url.searchParams.set("pyodide", script.dataset.pyodide);
    worker = new Worker(url, { type: "module" });
    worker.onmessage = ({ data }) => {
      if (data.status) return worker.onStatus?.(data.status);
      waiting.get(data.id)(data.result);
      waiting.delete(data.id);
    };
    worker.onerror = (event) => {  // Python could not start: fail every waiting run
      const error = `Could not start Python in this browser: ${event.message || "the download failed"}`;
      waiting.forEach((resolve) => resolve({ stdout: "", error, figures: [] }));
      waiting.clear();
      worker = null;
    };
  }
  worker.onStatus = onStatus;
  return worker;
}

function execute(block, onStatus) {
  const id = nextId++;
  return new Promise((resolve) => {
    waiting.set(id, resolve);
    const source = block.querySelector("code").textContent;
    getWorker(onStatus).postMessage({ id, source, filename: "article.py", datasets: {} });
  });
}

const el = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });

function loadPlotly() {
  plotly ??= new Promise((resolve, reject) => {
    const tag = Object.assign(document.createElement("script"), { onload: () => resolve(window.Plotly), onerror: reject });
    tag.src = `https://cdn.jsdelivr.net/npm/plotly.js-dist-min@${script.dataset.plotly}/plotly.min.js`;
    document.head.append(tag);
  });
  return plotly;
}

async function show(output, { stdout, error, figures }, note) {
  const parts = [note && el("p", "run-note", note), stdout && el("pre", "run-output", stdout),
    error && el("pre", "run-output error", error)].filter(Boolean);
  const plots = figures.map((figure) => {
    if (figure.kind === "png") {
      const img = Object.assign(el("img", "run-figure"), { alt: "Figure drawn by this code" });
      img.src = `data:image/png;base64,${figure.data}`;
      parts.push(img);
      return null;
    }
    const div = el("div", "run-figure");
    parts.push(div);
    return [div, JSON.parse(figure.json)];
  });
  output.replaceChildren(...(parts.length ? parts : [el("p", "run-note", "Ran without printing anything.")]));
  for (const [div, spec] of plots.filter(Boolean)) {
    const Plotly = await loadPlotly();
    Plotly.newPlot(div, spec.data, { ...spec.layout, autosize: true }, { responsive: true, displaylogo: false });
  }
}

async function run(index, button, status, output) {
  if (busy) return;
  busy = true;
  button.disabled = true;
  const say = (text) => (status.textContent = text);
  try {
    say("Loading Python, first run only...");
    const earlier = blocks.slice(0, index).filter((_, i) => !done.has(i));
    for (const [k, block] of earlier.entries()) {
      say(`Running earlier block ${k + 1} of ${earlier.length}...`);
      await execute(block, say);
      done.add(blocks.indexOf(block));
    }
    say("Running...");
    const result = await execute(blocks[index], say);
    done.add(index);
    const note = earlier.length ? `First ran ${earlier.length} earlier block(s) of this page that this one builds on.` : "";
    await show(output, result, note);
    say(result.error ? "Stopped with an error." : "Done.");
  } catch (err) {
    output.replaceChildren(el("pre", "run-output error", `Could not run this code: ${err.message || err}`));
    say("");
  } finally {
    button.textContent = "Run again";
    button.disabled = false;
    busy = false;
  }
}

blocks.forEach((block, index) => {
  const bar = el("div", "run-bar");
  const button = el("button", "", "Run");
  const status = el("span", "run-status", "Python runs in your browser; nothing is installed.");
  const output = el("div", "run-result");
  button.type = "button";
  status.setAttribute("aria-live", "polite");
  bar.append(button, status);
  block.append(bar, output);
  button.addEventListener("click", () => run(index, button, status, output));
});
