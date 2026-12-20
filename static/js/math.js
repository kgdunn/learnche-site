// Typeset the math that build.py marked from $...$ and $$...$$, with KaTeX (loaded just before this).
for (const el of document.querySelectorAll(".math")) {
  katex.render(el.textContent, el, { displayMode: el.classList.contains("block"), throwOnError: false });
}
