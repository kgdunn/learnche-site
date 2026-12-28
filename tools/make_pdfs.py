"""Print each built article to a PDF beside its page: _site/articles/<slug>/<slug>.pdf.

    uv run build.py && uv run tools/make_pdfs.py          # every article
    uv run tools/make_pdfs.py <slug> [<slug> ...]          # only these

Chromium prints the page as a reader sees it, equations and figures included, with the
print styles in site.css (section 10). The same PDF is what tools/zenodo.py archives.
"""

import argparse
import functools
import http.server
import os
import threading
import time
from pathlib import Path

import yaml
from playwright.sync_api import BrowserContext, Error, Page, Route, sync_playwright

ROOT = Path(__file__).parents[1]
SITE = ROOT / "_site"
URL = yaml.safe_load((ROOT / "data/site.yaml").read_text())["url"]
FOOTER = """<div style="width:100%; padding:0 15mm; font:7pt system-ui, sans-serif; color:#666;
  display:flex; justify-content:space-between"><span>{url}</span>
  <span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>"""

# What the header's motion switch stores. With it, each interactive figure shows its finished state,
# not the start of its animation.
STILL = "localStorage.setItem('motion', 'off')"

# Scroll through the page once, so every lazy image and interactive figure loads as it would for a reader.
SCROLL_THROUGH = """async () => {
  for (let y = 0; y < document.body.scrollHeight; y += innerHeight / 2) {
    scrollTo(0, y);
    await new Promise((resolve) => setTimeout(resolve, 60));
  }
  scrollTo(0, 0);
}"""

# Ready to print once every image that is shown has loaded and every equation is typeset. A figure's picture for
# the other mode is hidden and never downloads (`in-dark`, `in-light`), so the wait must not count it.
READY = """() => [...document.images].every((img) => img.complete || !img.getClientRects().length)
  && !document.querySelector(".math:not(:has(.katex)), [data-demo]:not([data-ready])")"""

# Two changes for paper that CSS cannot make (site.css section 10). A plot no wider than 1.3 times its
# height, printed 8.5 cm high, leaves 7 cm of the line: it is marked `beside`, and the text flows round it.
# An interactive figure's caption moves into its frame, so that the two always reach the same page.
PRINT_LAYOUT = """() => {
  for (const figure of document.querySelectorAll(".prose > figure")) {
    const [img, ...more] = figure.querySelectorAll("img");
    figure.classList.toggle("beside", !!img && !more.length && img.naturalWidth <= 1.3 * img.naturalHeight);
  }
  for (const caption of document.querySelectorAll(".prose > .demo + .demo-caption")) {
    caption.previousElementSibling.append(caption);
  }
}"""


def serve() -> str:
    """Serve _site/ on a free local port, in the background, and return its address."""

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

    handler = functools.partial(Quiet, directory=SITE)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


OUTSIDE: dict[str, dict] = {}  # each file of an outside host (KaTeX, Pyodide, Plotly), downloaded once a run


def steady(page: Page | BrowserContext, base: str) -> None:
    """Answer the page's requests to outside hosts from one download per file, tried three times.

    A CDN that does not answer for a moment then costs a second try, not a test, a PDF or a deploy.
    """

    def answer(route: Route) -> None:
        url = route.request.url
        if route.request.method != "GET":
            return route.continue_()
        try:
            for attempt in range(3):
                if url in OUTSIDE:
                    break
                time.sleep(2 * attempt)
                try:
                    response = route.fetch()
                except Error:
                    continue
                if response.status < 500:  # body() is the file unpacked, so the headers on its packing go
                    plain = {
                        k: v for k, v in response.headers.items() if k not in ("content-encoding", "content-length")
                    }
                    OUTSIDE[url] = {"status": response.status, "headers": plain, "body": response.body()}
            if url in OUTSIDE:
                route.fulfill(**OUTSIDE[url])
            else:
                route.abort()
        except Error:  # the page closed while its file was on the way
            pass

    page.route(lambda url: url.startswith("http") and not url.startswith(base), answer)


def make_pdfs(slugs: list[str]) -> list[Path]:
    base, made = serve(), []
    with sync_playwright() as playwright:
        # CHROMIUM names a browser already installed; otherwise run `uv run playwright install chromium` once.
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        page = browser.new_page(color_scheme="light")
        steady(page, base)
        page.add_init_script(STILL)
        for slug in slugs:
            page.goto(f"{base}/articles/{slug}/", wait_until="networkidle")
            page.evaluate(SCROLL_THROUGH)
            page.wait_for_function(READY, timeout=60_000)
            page.evaluate(PRINT_LAYOUT)
            target = SITE / "articles" / slug / f"{slug}.pdf"
            page.pdf(
                path=target,
                format="A4",
                print_background=True,
                display_header_footer=True,
                header_template="<span></span>",
                footer_template=FOOTER.format(url=f"{URL}/articles/{slug}/"),
                prefer_css_page_size=True,
            )
            made.append(target)
            print(f"{target.relative_to(SITE.parent)}  {target.stat().st_size // 1024} kB")
        browser.close()
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slugs", nargs="*", help="articles to print (default: every built article)")
    args = parser.parse_args()
    built = sorted(p.parent.name for p in (SITE / "articles").glob("*/index.html"))
    if unknown := set(args.slugs) - set(built):
        parser.error(f"not built: {', '.join(sorted(unknown))}")
    make_pdfs(args.slugs or built)
