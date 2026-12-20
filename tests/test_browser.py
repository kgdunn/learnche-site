"""The built pages in Chromium: they fit a phone, equations typeset, Python runs, and nothing errors."""

import json
import os
import re

import pytest
from playwright.sync_api import sync_playwright

import build
from tools.make_pdfs import serve

pytestmark = pytest.mark.browser

PAGES = ["/", "/blog/", "/courses/", "/publications/", "/about/", "/stats/", "/privacy/", "/404.html"]
SOURCES = sorted(build.ROOT.glob("content/posts/*/index.md"))
POSTS = [f"/blog/{source.parent.name}/" for source in SOURCES]
RUNNABLE = [f"/blog/{source.parent.name}/" for source in SOURCES if "```python run" in source.read_text()]


@pytest.fixture(scope="module")
def browser():
    build.build()
    with sync_playwright() as p:
        chromium = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        yield chromium, serve()
        chromium.close()


@pytest.mark.parametrize("width", [375, 1280])
@pytest.mark.parametrize("path", PAGES + POSTS)
def test_page_fits_the_screen_without_errors(browser, path, width):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": width, "height": 800})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + path, wait_until="networkidle")
    if width == 375:  # a wide font, as CI's fallback is, so a long word fails here too
        page.add_style_tag(content=":not(.katex, .katex *, code, pre *) { font-family: 'DejaVu Sans' !important }")
    overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    hidden = page.evaluate(
        "[...document.querySelectorAll('.site-header nav a')]"
        ".filter(a => a.getBoundingClientRect().right > innerWidth).map(a => a.textContent)"
    )
    page.close()
    assert overflow <= 0, f"{path} is {overflow} px wider than a {width} px screen"
    assert not hidden, f"menu items off the screen: {hidden}"
    assert not errors


def test_equations_typeset(browser):
    chromium, base = browser
    page = chromium.new_page()
    page.goto(base + POSTS[0], wait_until="networkidle")
    page.wait_for_function("document.querySelectorAll('.math:not(:has(.katex))').length === 0")
    assert page.locator(".katex-error").count() == 0
    page.close()


@pytest.mark.parametrize("path", RUNNABLE)
def test_python_blocks_print_what_they_echo(browser, path):
    """Run every block of a page in Pyodide; each number in a `print(...)  # 0.691` comment must be printed."""
    chromium, base = browser
    page = chromium.new_page()
    page.goto(base + path, wait_until="networkidle")
    for block in page.locator(".run-python").all():
        block.get_by_role("button").click()
        status = block.locator(".run-status")
        status.filter(has_text=re.compile("^(Done|Stopped)")).wait_for(timeout=180_000)
        output = block.locator(".run-result").inner_text()
        assert status.inner_text() == "Done.", output
        for echo in re.findall(r"print\(.*\)\s+#(.+)", block.locator("code").inner_text()):
            for number in re.findall(r"-?\d+(?:\.\d+)?", echo):
                assert number in output, f"{path}: the comment {echo.strip()!r} is not what {output!r} printed"
    page.close()


def test_reader_counts_draw_on_articles_and_the_statistics_page(browser):
    chromium, base = browser
    counts = {
        POSTS[0]: [["2026-12-18", 3], ["2026-12-19", 4]],
        "/": [["2026-12-19", 5]],
        "/elsewhere/": [["2026-12-19", 9]],
    }
    stats = build.OUT / "_stats"
    stats.mkdir()
    (stats / "site.json").write_text(json.dumps(counts))
    try:
        page = chromium.new_page(viewport={"width": 375, "height": 800})
        page.goto(base + POSTS[0])
        readers = page.locator(".readers")
        readers.filter(has_text="7 page views in the last 180 days").wait_for()
        assert readers.locator("svg.spark").count() == 1
        page.goto(base + "/stats/")
        page.locator(".stats-pages").wait_for()
        rows = page.locator(".stats-pages tbody tr")
        assert rows.count() == (build.OUT / "sitemap.xml").read_text().count("<loc>")  # every page, once
        assert rows.first.inner_text().split()[-1] == "7"  # most read first
        assert "12 page views on the whole site" in page.locator(".stats-total").inner_text()
        assert "elsewhere" not in page.locator(".stats-pages").inner_text()  # only this site's pages
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
        page.close()
    finally:
        (stats / "site.json").unlink()
        stats.rmdir()
