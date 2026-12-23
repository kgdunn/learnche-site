// Scroll motion for every page. Three jobs, all driven by one IntersectionObserver:
//  1. [data-reveal] elements, and figures/demos/math in an article, rise into view and fade out again.
//  2. [data-demo="url.js"] elements load that module the first time they are seen, then get
//     start() when visible and stop() when not, so nothing animates off screen.
//  3. .scrolly blocks show one sticky frame at a time, chosen by how far the reader has scrolled.
// A demo module exports: default (element, { still }) => ({ start() {}, stop() {} }), or an async function
// if it reads data first. An element gets data-ready once its figure stands.

document.documentElement.classList.add("motion");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const demos = new WeakMap();

async function toggleDemo(el, visible) {
  if (!demos.has(el)) {
    if (!visible) return;
    demos.set(el, import(new URL(el.dataset.demo, location.href)).then((module) => module.default(el, { still })));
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
