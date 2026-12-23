// Began as a copy of kgdunn/pid-book, _static/js/run-in-browser-worker.js: a fix to what the two
// share goes to both. This site runs no manifest of datasets, and sends {} for them. It also loads
// less, and sooner, as the designed-experiments app (kgdunn/process-improve, web/) does:
//  - Pyodide's packages come compiled to bytecode (the release's "pyc" folder), so the browser
//    compiles none of numpy, pandas or scipy when a block imports them;
//  - the packages that the first block names download while Python starts, not after it;
//  - process-improve gets only what it imports itself. What a model is fitted or drawn with
//    (ON_DEMAND) is loaded when code first asks for it, and the page's blocks then run again
//    from a new namespace.
// Measured on one block of designed experiments: 60 MB and 12 s of work became 33 MB and 6 s.
// Page side: static/js/run-python.js.
// Python for the book's "Run in browser" buttons. Runs in a module Web Worker
// (Pyodide 314 refuses classic workers), so the page stays responsive while
// Pyodide loads and while an example computes.
// See my-extensions/run_in_browser.py for the design.
//
// Protocol. The page posts {id, source, filename, datasets}; the worker answers
// {id, result} with result = {stdout, error, figures: [...]}, or {status} while
// it is loading packages.

// The Pyodide release comes from conf.py (run_in_browser_pyodide), through the chapter
// manifest and this script's URL: ?pyodide=314.0.7.
const VERSION = new URLSearchParams(self.location.search).get("pyodide") ?? "";
if (!/^\d+\.\d+\.\w+$/.test(VERSION)) throw new Error(`no valid Pyodide version in ${self.location}`);
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${VERSION}/pyc/`;  // the release, compiled to bytecode

// What process-improve imports when it is imported: enough to design an experiment and to judge
// a design. It goes in with deps=False: its wheel pins versions (scikit-learn) newer than the
// Pyodide distribution, and the ones Pyodide has are enough.
const PROCESS_IMPROVE_BASE = ["numpy", "pandas", "scipy", "patsy", "packaging", "pydantic", "pyyaml", "tqdm"];
// Its other parts (batch, multivariate, ...) import these as well, so a block that names one of
// those parts gets them at once, in one download.
const PROCESS_IMPROVE_REST = ["statsmodels", "sklearn", "plotly"];

// Modules that code may import where find_imports cannot see it: inside a function, or inside a
// library. Each has the package that holds it, and where that comes from: Pyodide's release, or
// PyPI through micropip. Python notes which of them code asks for while it is missing (_Asked).
// Only modules listed here are loaded this way: pandas, for one, tries to import pyarrow and
// bottleneck whenever it is imported, and works without them.
const ON_DEMAND = {
  statsmodels: ["release", "statsmodels"],
  sklearn: ["release", "scikit-learn"],
  joblib: ["release", "joblib"],
  threadpoolctl: ["release", "threadpoolctl"],
  matplotlib: ["release", "matplotlib"],
  tqdm: ["release", "tqdm"],
  yaml: ["release", "pyyaml"],
  plotly: ["pypi", "plotly"],
  openpyxl: ["pypi", "openpyxl"],
  seaborn: ["pypi", "seaborn"],
};

// Packages of the release worth starting on while Python itself starts: those a block names.
const EARLY = { numpy: ["numpy"], pandas: ["pandas"], scipy: ["scipy"], process_improve: PROCESS_IMPROVE_BASE };

// Calls that import a package inside a function, where find_imports cannot see
// it, mapped to what Pyodide should load. statsmodels draws plot_acf with
// matplotlib, and so does pandas for obj.plot(...), df.hist(), df.boxplot() and
// pandas.plotting under its default backend. ".plot.hist(" is the Plotly
// backend's spelling and is left out, so those chapters skip the download.
// pandas also draws a KDE (kind="kde", diagonal="kde", .plot.kde()) with scipy.
const LAZY = [
  [/statsmodels\.graphics/, ["matplotlib"]],
  [/\.plot\(|(?<!\.plot)\.hist\(|\.boxplot\(|\bpandas\.plotting\b|\bpd\.plotting\./, ["matplotlib"]],
  [/["'](?:kde|density)["']|\.plot\.(?:kde|density)\(/, ["scipy"]],
];

const SETUP = `
import base64, contextlib, importlib.abc, importlib.machinery, io, json, sys, traceback

NAMESPACE = {"__name__": "__main__"}   # one namespace per chapter, as in CI
FIGURES = []
DATASETS = {}
HISTORY = []    # the blocks run so far, in order: what a new namespace is rebuilt from
ON_DEMAND = set(${JSON.stringify(Object.keys(ON_DEMAND))})  # modules the worker loads when code asks
ASKED = set()   # those of them that code tried to import, while missing, during the last run

class _Asked(importlib.abc.MetaPathFinder):
    """Note each module of ON_DEMAND that code tries to import while it is not installed.

    It finds nothing itself, so the import fails as it would have. The worker then loads the
    package and runs the blocks again. It notes an import that a library catches too, where the
    library would go on without the package and give another answer than it gives elsewhere."""
    def find_spec(self, name, path=None, target=None):
        top = name.partition(".")[0]
        if top in ON_DEMAND and not _importable(top):
            ASKED.add(top)
        return None

sys.meta_path.insert(0, _Asked())

def _wanted(name, source):
    return name in sys.modules or (name in source and _importable(name))

def _patch(source=""):
    """Capture fig.show() / plt.show() and redirect openmv.net reads. Idempotent.

    A module is patched once it is imported, or before the block that will import
    it runs, so a block that imports and plots in one go is covered."""
    if _wanted("plotly", source):
        import plotly.basedatatypes as bd, plotly.io as pio
        if not getattr(bd.BaseFigure.show, "_pid", False):
            from plotly.offline import get_plotlyjs_version
            def show(fig, *args, **kwargs):
                _flush_mpl()  # a matplotlib figure drawn earlier in the block comes first
                FIGURES.append({"kind": "plotly", "json": fig.to_json(), "js": get_plotlyjs_version()})
            show._pid = True
            bd.BaseFigure.show = show
            pio.show = show
    # Whenever matplotlib is installed, not only when the block names it: a library
    # may import it inside a function (statsmodels' plot_acf).
    if _importable("matplotlib"):
        import matplotlib
        matplotlib.use("Agg", force=True)
        import matplotlib.pyplot as plt
        if not getattr(plt.show, "_pid", False):
            def mpl_show(*args, **kwargs):
                for num in plt.get_fignums():
                    buf = io.BytesIO()
                    plt.figure(num).savefig(buf, format="png", dpi=110, bbox_inches="tight")
                    FIGURES.append({"kind": "png", "data": base64.b64encode(buf.getvalue()).decode()})
                plt.close("all")
            mpl_show._pid = True
            plt.show = mpl_show
    if _wanted("pandas", source):
        import pandas as pd
        if not getattr(pd.read_csv, "_pid", False):
            original = pd.read_csv
            def read_csv(path, *args, **kwargs):
                # Pyodide has no sockets, so pandas cannot open a URL itself: fetch it
                # through the browser. openmv.net sends CORS headers, so the file comes
                # from there; the copy the build bundles covers an outage.
                if isinstance(path, str) and path.startswith(("http://", "https://")):
                    try:
                        path = _get(path)
                    except Exception:
                        if path not in DATASETS:
                            raise
                        path = _get(DATASETS[path])
                return original(path, *args, **kwargs)
            read_csv._pid = True
            pd.read_csv = read_csv

def _get(url):
    """Fetch text synchronously (allowed in a worker). Unlike pyodide.http.open_url,
    a 404 raises instead of handing pandas the error page to parse as data."""
    from js import XMLHttpRequest
    request = XMLHttpRequest.new()
    request.open("GET", url, False)
    request.send(None)
    if not 200 <= request.status < 300:
        raise OSError(f"HTTP {request.status} fetching {url}")
    return io.StringIO(request.responseText)

def _importable(name):
    # Asked of the folders of installed packages directly, not through sys.meta_path: a question
    # of this worker's own is not code asking for the package.
    return importlib.machinery.PathFinder.find_spec(name) is not None

def _flush_mpl():
    """Show matplotlib figures still open, as a notebook does: plot_acf draws one
    but never calls plt.show()."""
    plt = sys.modules.get("matplotlib.pyplot")
    if plt is not None and getattr(plt.show, "_pid", False) and plt.get_fignums():
        plt.show()

def _display(value):
    """Show the value of a block's last expression, as a notebook does: the book
    ends many examples on the answer itself, such as t.ppf(p, df=dof)."""
    first = value
    if type(value).__name__ == "ndarray" and value.dtype == object and value.size:
        first = value.flat[0]  # scatter_matrix returns an array of Axes
    if value is None or type(first).__module__.partition(".")[0] in ("matplotlib", "seaborn"):
        return  # a drawing: _flush_mpl shows the figure, and its repr is noise
    if isinstance(value, dict) and {"data", "layout"} <= value.keys() and _importable("plotly"):
        _patch("plotly")
        import plotly.graph_objects as go
        value = go.Figure(value)  # a figure spec, as process-improve's .to_plotly() returns
    if hasattr(value, "to_plotly_json"):
        value.show()  # series.plot(...) under the Plotly backend
    else:
        print(repr(value))

def _run(source, filename):
    """Run one block in NAMESPACE: what it printed, and the error it stopped with, if any."""
    from pyodide.code import eval_code

    _patch(source)
    out = io.StringIO()
    error = None
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            # A trailing ";" hides the value, as in a notebook.
            _display(eval_code(source, NAMESPACE, return_mode="last_expr", filename=filename))
    except BaseException:
        kind, exc, tb = sys.exc_info()
        frames = [f for f in traceback.extract_tb(tb) if f.filename == filename]
        error = "".join(traceback.format_list(frames)) + "".join(traceback.format_exception_only(kind, exc))
    _flush_mpl()
    return out.getvalue(), error

def run_block(source, filename, datasets, again=False):
    """Run a block, and say which missing modules of ON_DEMAND its code asked for ("asked").

    The worker loads those and calls this with again=True. The block stopped partway the first
    time, or ran on without a package, so it does not simply run once more: a line such as
    rows.append(...) would then have run twice. The namespace is emptied, and the blocks run
    before this one rebuild it, unseen, before this one runs: as if the page ran from its top."""
    DATASETS.update(json.loads(datasets))
    ASKED.clear()
    if again:
        HISTORY.pop()  # this block's first run
        NAMESPACE.clear()
        NAMESPACE["__name__"] = "__main__"
        for earlier in HISTORY:
            _run(*earlier)
    FIGURES.clear()
    stdout, error = _run(source, filename)
    HISTORY.append((source, filename))
    return json.dumps({"stdout": stdout, "error": error, "figures": list(FIGURES), "asked": sorted(ASKED)})
`;

const say = (status) => self.postMessage({ status });

// Start Python, for the block that is to run first. The packages that block names (EARLY) download
// while Python starts. Its imports are read with a pattern here, since nothing can parse it yet.
async function boot(source) {
  say("Loading Python...");
  const named = [...source.matchAll(/^[ \t]*(?:from|import)[ \t]+(\w+)/gm)].flatMap(([, name]) => EARLY[name] ?? []);
  const { loadPyodide } = await import(`${PYODIDE_URL}pyodide.mjs`);
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL, packages: [...new Set(["micropip", ...named])] });
  pyodide.runPython(SETUP);
  return pyodide;
}

let ready;  // Python, once the first block has arrived
const provided = new Set();  // process_improve, and the modules of ON_DEMAND, once installed

// Install the packages that hold these modules of ON_DEMAND, each from where it comes.
async function provide(pyodide, modules) {
  const from = (where) => [...new Set(modules.filter((m) => ON_DEMAND[m]?.[0] === where && !provided.has(m)).map((m) => ON_DEMAND[m][1]))];
  const release = from("release"), pypi = from("pypi");
  if (release.length) await pyodide.loadPackage(release, { messageCallback: say });
  if (pypi.length) {
    say(`Installing ${pypi.join(", ")}...`);
    await pyodide.pyimport("micropip").install(pypi);
  }
  modules.forEach((m) => provided.add(m));
}

// Whether a block names a part of process-improve other than its designed experiments.
const beyondExperiments = (source) => [...source.matchAll(/\bprocess_improve\b(?:\.(\w+))?/g)].some(([, part]) => part !== "experiments");

async function installFor(pyodide, source) {
  const imports = pyodide.pyimport("pyodide.code").find_imports(source).toJs();
  // pandas finds plotly through an entry point, from a string, not an import:
  // pd.options.plotting.backend = "plotly".
  if (/["']plotly["']/.test(source)) imports.push("plotly");
  const wanted = imports.filter((name) => ON_DEMAND[name]);
  if (imports.includes("process_improve")) {
    if (!provided.has("process_improve")) {
      await pyodide.loadPackage(PROCESS_IMPROVE_BASE, { messageCallback: say });
      say("Installing process-improve...");
      // callKwargs: a plain call would pass {deps: false} positionally, as keep_going.
      await pyodide.pyimport("micropip").install.callKwargs("process-improve", { deps: false });
      provided.add("process_improve");
    }
    if (beyondExperiments(source)) wanted.push(...PROCESS_IMPROVE_REST);
  }
  await provide(pyodide, wanted);
  // Anything else Pyodide ships (numpy, scipy, pandas, matplotlib, ...).
  const messageCallback = say;
  await pyodide.loadPackagesFromImports(source, { messageCallback });
  for (const [pattern, packages] of LAZY) {
    if (pattern.test(source)) await pyodide.loadPackage(packages, { messageCallback });
  }
}

// Messages are handled one at a time, in order: blocks share a namespace.
let queue = Promise.resolve();
self.onmessage = ({ data }) => {
  ready ??= boot(data.source);
  queue = queue.then(async () => {
    let result;
    try {
      const pyodide = await ready;
      await installFor(pyodide, data.source);
      say("Running...");
      const run = pyodide.globals.get("run_block"), datasets = JSON.stringify(data.datasets);
      result = JSON.parse(run(data.source, data.filename, datasets));
      // Code asked for a package of ON_DEMAND that was not loaded: load it, and run again from a
      // new namespace. A later import may ask for another, so this repeats, a few times at most.
      for (let round = 0; round < 5 && result.asked.some((m) => !provided.has(m)); round += 1) {
        await provide(pyodide, result.asked);
        say("Running...");
        result = JSON.parse(run.callKwargs(data.source, data.filename, datasets, { again: true }));
      }
      // A library that imports a package inside a function that neither LAZY nor ON_DEMAND
      // lists yet fails here. Load the package so "Run again" works.
      const missing = result.error?.match(/ModuleNotFoundError: No module named '(\w+)/)?.[1];
      if (missing) {
        await pyodide.loadPackagesFromImports(`import ${missing}`);
        if (pyodide.runPython(`import importlib.util; importlib.util.find_spec("${missing}") is not None`)) {
          result.error += `\n${missing} was not loaded yet. It is now: click "Run again".`;
        }
      }
    } catch (err) {
      result = { stdout: "", error: String(err.message || err), figures: [] };
    }
    self.postMessage({ id: data.id, result });
  });
};
