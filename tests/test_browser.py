"""The built pages in Chromium: they fit a phone, equations typeset, and nothing errors."""

import os

import pytest
from playwright.sync_api import sync_playwright

import build
from tools.make_pdfs import serve

pytestmark = pytest.mark.browser

PAGES = [
    "/",
    "/blog/",
    "/courses/",
    "/publications/",
    "/about/",
    "/blog/avoid-r-squared-to-judge-regression-model-performance/",
]


@pytest.fixture(scope="module")
def browser():
    build.build()
    with sync_playwright() as p:
        chromium = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        yield chromium, serve()
        chromium.close()


@pytest.mark.parametrize("width", [375, 1280])
@pytest.mark.parametrize("path", PAGES)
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
    page.goto(base + PAGES[-1], wait_until="networkidle")
    page.wait_for_function("document.querySelectorAll('.math:not(:has(.katex))').length === 0")
    assert page.locator(".katex-error").count() == 0
    page.close()
