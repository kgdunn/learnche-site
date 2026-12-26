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
