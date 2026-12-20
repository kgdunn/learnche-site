// The light/dark switch: the system's choice, then the other scheme, then the first, then back.
// The head script has already applied the stored choice; this keeps it, the button and the
// browser's bar colour in step. The keys are the book's (/pid/), so the book follows the switch.
const root = document.documentElement;
const button = document.querySelector(".mode-switch");
const systemDark = matchMedia("(prefers-color-scheme: dark)");
const names = { auto: "the system's", light: "light", dark: "dark" };

// From the system's choice, the first click always changes what the reader sees.
const nextMode = (mode) => {
  const order = systemDark.matches ? ["auto", "light", "dark"] : ["auto", "dark", "light"];
  return order[(order.indexOf(mode) + 1) % order.length];
};

function apply(mode) {
  root.dataset.mode = mode;
  if (mode === "auto") delete root.dataset.theme;
  else root.dataset.theme = mode;
  for (const meta of document.querySelectorAll("meta[data-scheme]")) {
    const scheme = meta.dataset.scheme;
    meta.media = mode === "auto" ? `(prefers-color-scheme: ${scheme})` : scheme === mode ? "all" : "not all";
  }
  button.setAttribute("aria-label", `Colour mode: ${names[mode]}`);
}

function store(mode) {
  const theme = mode === "auto" ? (systemDark.matches ? "dark" : "light") : mode;
  try {
    localStorage.setItem("mode", mode);
    localStorage.setItem("theme", theme);
  } catch {
    // Storage blocked: the choice lasts for this page only.
  }
}

apply(root.dataset.mode);
button.hidden = false;
button.addEventListener("click", () => {
  const mode = nextMode(root.dataset.mode);
  apply(mode);
  store(mode);
});
