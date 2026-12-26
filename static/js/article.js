// What an article's page adds to the site's pages, in one file so that a slow connection asks only once.

// 1. Where the reader is, along the top of the screen.
// A thin bar fills as the reader goes through the text, and is full where the text ends.
// Under it, where the article names its sections, stands one word for each: a link to that section, with the
// reader's own section marked. The words show once the article's head has gone by, and only where all of them
// fit on one line: on a narrow screen they stay away, and nothing is cut short.
const bar = document.querySelector(".read-bar"), words = document.querySelector(".prose");
if (bar && words) {
  const strip = document.querySelector(".sections"), links = [...(strip?.querySelectorAll("a") ?? [])];
  const heads = links.map((link) => document.getElementById(link.hash.slice(1)));
  const show = () => {
    const text = words.getBoundingClientRect();
    const end = text.bottom + scrollY - innerHeight;  // the text's last line at the foot of the screen
    bar.style.transform = `scaleX(${end > 0 ? Math.min(1, Math.max(0, scrollY / end)) : 1})`;
    if (!strip) return;
    strip.classList.toggle("shown", text.top < 0);
    const here = heads.findLastIndex((head) => head.getBoundingClientRect().top < innerHeight / 3);
    links.forEach((link, k) => k === here ? link.setAttribute("aria-current", "location") : link.removeAttribute("aria-current"));
  };
  const fit = () => {
    const row = strip?.firstElementChild;
    if (row) strip.classList.toggle("fits", row.scrollWidth <= row.clientWidth);
    show();
  };
  if (strip) strip.hidden = false;
  addEventListener("scroll", show, { passive: true });
  addEventListener("resize", fit);
  document.fonts.ready.then(fit);  // the words are as wide as their font, which may come later
  fit();
}

// 2. "Cite this article", beside the PDF link at the head of an article: the citation, and a button that
// copies it. A mouse over the link shows it, which the style sheet does. A click, a tap or Enter keeps
// it open until Escape, a press elsewhere, or the link again. Without this script the link goes to the
// same citation in the box at the foot of the article.
const wrap = document.querySelector(".cite-link");
if (wrap) {
  const link = wrap.querySelector("a"), text = wrap.querySelector(".cite-text"), copy = wrap.querySelector("button");
  const open = (on) => {
    wrap.classList.toggle("open", on);
    link.setAttribute("aria-expanded", on);
  };
  copy.hidden = false;
  link.addEventListener("click", (event) => { event.preventDefault(); open(!wrap.classList.contains("open")); });
  wrap.addEventListener("focusout", (event) => { if (!wrap.contains(event.relatedTarget)) open(false); });
  addEventListener("pointerdown", (event) => { if (!wrap.contains(event.target)) open(false); });
  addEventListener("keydown", (event) => {
    if (event.key === "Escape" && wrap.classList.contains("open")) { open(false); link.focus(); }
  });
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(text.textContent.replace(/\s+/g, " ").trim()); copy.textContent = "Copied"; }
    catch { getSelection().selectAllChildren(text); copy.textContent = "Selected: copy it from here"; }  // no clipboard
    setTimeout(() => { copy.textContent = "Copy"; }, 2000);
  });
}
