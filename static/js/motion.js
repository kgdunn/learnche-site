// Scroll motion for every page. Three jobs, all driven by one IntersectionObserver:
//  1. [data-reveal] elements, and figures/demos/math in an article, rise into view and fade out again.
//  2. [data-demo="url.js"] elements load that module the first time they are seen, then get
//     start() when visible and stop() when not, so nothing animates off screen.
//  3. .scrolly blocks show one sticky frame at a time, chosen by how far the reader has scrolled.
// A demo module exports: default (element, { still }) => ({ start() {}, stop() {} }), or an async function
// if it reads data first. An element gets data-ready once its figure stands.
//
// `still` is the reader's own choice, made with the switch in the header. It is not the computer's
// "reduce motion" setting: work computers and remote desktops often have that on unasked, and their
// readers would see a still page without knowing that anything plays. The switch stores
// motion = "off", and the head script puts it on <html> before the first paint.

const root = document.documentElement;
root.classList.add("motion");
const still = root.dataset.motion === "off";

// Every figure reads `still` once, as it is made, so a change of mind loads the page again.
const pause = document.querySelector(".motion-switch");
pause.title = still ? "Play the moving figures" : "Stop the moving figures";
pause.setAttribute("aria-label", pause.title);
pause.hidden = false;
pause.addEventListener("click", () => {
  try {
    still ? localStorage.removeItem("motion") : localStorage.setItem("motion", "off");
    location.reload();
  } catch {
    pause.hidden = true;  // storage is blocked, so the choice cannot be kept: better no button than a dead one
  }
});
// A reader who stopped the figures sees a still page on every later visit, and may not remember why. So where a page
// has figures that move, a speech bubble points at the switch (the owner's words, 29 December 2026). It takes no press
// itself: on a phone it lies over the menu, and a press there is for the menu. The next press anywhere, or Escape,
// puts it away for this visit to the site.
function tip() {
  if (sessionStorage.getItem("motion-tip")) return;
  const bubble = document.createElement("p");
  bubble.className = "motion-tip";
  bubble.setAttribute("role", "status");
  bubble.textContent = "For best interpretation, please turn on animations";
  pause.after(bubble);
  const point = () => {  // its arrow, under the middle of the switch, also once the switch beside it has come
    const box = pause.getBoundingClientRect(), frame = pause.parentNode.getBoundingClientRect();
    bubble.style.setProperty("--to", `${frame.right - box.left - box.width / 2}px`);
  };
  const watch = new ResizeObserver(point);
  watch.observe(pause.parentNode);
  const away = (event) => {
    if (event.type === "keydown" && event.key !== "Escape") return;
    bubble.remove();
    ["click", "keydown"].forEach((type) => removeEventListener(type, away, true));
    watch.disconnect();
    try { sessionStorage.setItem("motion-tip", "seen"); } catch {}
  };
  ["click", "keydown"].forEach((type) => addEventListener(type, away, true));
}
try { if (still && document.querySelector("[data-demo], .scrolly")) tip(); } catch {}
const demos = new WeakMap();

// A figure is built when the reader first sees it, and is then several times as tall as the line that kept its
// place. Built above the reader, who came from below or jumped past it, it would push the text they are reading
// down the screen: no browser keeps their place then. So it is built at its old height and let go in one step.
// Where its top is above the screen, the page scrolls by as much as its foot moved, and the text stays put.
async function build(el, module) {
  el.style.height = `${el.offsetHeight}px`;
  el.style.overflow = "hidden";
  try {
    return await module.default(el, { still });
  } finally {
    const foot = el.getBoundingClientRect().bottom;
    el.style.height = el.style.overflow = "";
    const { top, bottom } = el.getBoundingClientRect();
    if (top < 0 && bottom !== foot) scrollBy(0, bottom - foot);
  }
}

async function toggleDemo(el, visible) {
  if (!demos.has(el)) {
    if (!visible) return;
    demos.set(el, import(new URL(el.dataset.demo, location.href)).then((module) => build(el, module)));
  }
  const demo = await demos.get(el);
  el.dataset.ready = "";
  el.classList.contains("in-view") && !still ? demo.start() : demo.stop();  // it may have left the screen by now
}

const observer = new IntersectionObserver((entries) => {
  for (const { target, isIntersecting, boundingClientRect } of entries) {
    target.classList.toggle("in-view", isIntersecting);
    // Out of view above the screen: the style then hides it upwards. Hidden downwards, as below the
    // screen, it would sink back into view, be shown, rise out of view again, and so pulse.
    target.classList.toggle("passed", !isIntersecting && boundingClientRect.top < 0);
    if (target.dataset.demo) toggleDemo(target, isIntersecting);
  }
}, { threshold: 0.12 });

const selector = "[data-reveal], [data-demo], .prose > :is(figure, .demo, .math.block, .run-python, blockquote, pre)";
document.querySelectorAll(selector).forEach((el) => observer.observe(el));

// A slider says what it does for as long as the reader holds it: its data-hint, in a bubble above its thumb (after
// the sliders of "A Visual Exploration of Gaussian Processes", Görtler and others, distill.pub, 2019). The bubble
// lies over the page, so nothing moves to make room for it. A slider that a figure moves by itself says nothing.
const bubble = Object.assign(document.createElement("div"), { className: "slider-hint on-screen", hidden: true });
const hinted = (event) => (event.target.matches?.('input[type="range"][data-hint]') ? event.target : null);
let held = null;
function say() {
  const { left, top, width } = held.getBoundingClientRect();
  const THUMB = 1.25 * parseFloat(getComputedStyle(document.documentElement).fontSize);  // site.css: a thumb is 1.25rem wide
  const low = +held.min, high = held.max === "" ? 100 : +held.max, along = (held.value - low) / (high - low || 1);
  if (!bubble.isConnected) document.body.append(bubble);
  bubble.textContent = held.dataset.hint;
  bubble.hidden = false;
  const half = bubble.offsetWidth / 2 + 6, at = left + THUMB / 2 + along * (width - THUMB);
  bubble.style.left = `${Math.min(Math.max(at, half), document.documentElement.clientWidth - half)}px`;  // whole on the screen
  bubble.style.top = `${top}px`;
}
const hold = (event) => { if ((held = hinted(event))) say(); };
const release = () => { held = null; bubble.hidden = true; };
addEventListener("pointerdown", hold, true);
addEventListener("keydown", (event) => /^(Arrow|Home|End|Page)/.test(event.key) && hold(event), true);  // the keyboard holds it too
addEventListener("input", (event) => held && held === event.target && say(), true);
addEventListener("scroll", () => held && say(), true);  // it stays with its slider
for (const kind of ["pointerup", "pointercancel"]) addEventListener(kind, release, true);
addEventListener("focusout", (event) => event.target === held && release(), true);  // not when the slider held before loses the focus
addEventListener("focusin", (event) => hinted(event)?.setAttribute("aria-description", event.target.dataset.hint), true);  // and a screen reader hears it

// Scrollytelling: the frames are the images inside .scrolly; each image's alt text is its caption.
for (const box of document.querySelectorAll(".scrolly")) {
  const frames = [...box.querySelectorAll("img")];
  frames.forEach((img) => (img.loading = "eager"));  // all frames ready before the reader gets there
  const stage = document.createElement("div");
  const caption = Object.assign(document.createElement("p"), { className: "scrolly-caption demo-caption" });
  const bar = Object.assign(document.createElement("div"), { className: "scrolly-progress", innerHTML: "<i></i>" });
  stage.className = "scrolly-stage";
  stage.append(...frames);
  box.replaceChildren(stage);
  stage.append(caption, bar);
  box.style.setProperty("--frames", frames.length);

  const show = () => {
    const { top, height } = box.getBoundingClientRect();
    const progress = Math.min(1, Math.max(0, -top / (height - innerHeight)));
    const k = Math.min(frames.length - 1, Math.floor(progress * frames.length));
    frames.forEach((img, i) => img.classList.toggle("active", i === k));
    caption.textContent = frames[k].alt;
    bar.style.setProperty("--p", progress);
  };
  // Listen to scrolling only while the block is on screen.
  new IntersectionObserver(([entry]) => {
    entry.isIntersecting ? addEventListener("scroll", show, { passive: true }) : removeEventListener("scroll", show);
    show();
  }).observe(box);
}
