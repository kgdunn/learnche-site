"""The built pages in Chromium: they fit a phone, equations typeset, Python runs, and nothing errors."""

import os
import re

import pytest
from playwright.sync_api import sync_playwright

import build
from tools.make_pdfs import serve

pytestmark = pytest.mark.browser

PAGES = ["/", "/blog/", "/courses/", "/publications/", "/about/"]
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
    overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    page.close()
    assert overflow <= 0, f"{path} is {overflow} px wider than a {width} px screen"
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
