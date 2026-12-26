// What an article's page adds to the site's pages, in one file so that a slow connection asks only once.

// 1. How far the reader is through the text: a thin bar along the top of the screen, full where the text ends.
const bar = document.querySelector(".read-bar"), words = document.querySelector(".prose");
if (bar && words) {
  const show = () => {
    const end = words.getBoundingClientRect().bottom + scrollY - innerHeight;  // the text's last line at the foot of the screen
    bar.style.transform = `scaleX(${end > 0 ? Math.min(1, Math.max(0, scrollY / end)) : 1})`;
  };
  addEventListener("scroll", show, { passive: true });
  addEventListener("resize", show);
  show();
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
