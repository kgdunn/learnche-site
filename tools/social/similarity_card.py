"""The picture for a post about the article "How to visualize similarity?": 1200 x 627, drawn at twice that.

    uv run build.py && uv run tools/social/similarity_card.py [similarity-card.png] [--any-font]

Chromium photographs six of the article's figures from the local build, in light mode and in their finished
state, and sets them beside the title in similarity_card.html. The words of the card are in that file. It is
set in Inter, which must be installed: with another font a caption may not fit, and the tool then stops
(--any-font writes the picture all the same).
The picture is not part of the site and is not committed: run the tool again when a figure changes.
"""

import argparse
import base64
import os
import sys
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))
from tools.make_pdfs import STILL, serve, steady  # noqa: E402

ARTICLE = "/articles/how-to-visualize-similarity/"
WIDE, HIGH = 1200, 627
# The number of the way in the article, its name on the card, and the figure (data-cue) that shows it.
TILES = (
    (1, "Markers", "shape"),
    (2, "Color", "color"),
    (6, "Proximity", "proximity"),
    (8, "Heatmap", "heatmap"),
    (9, "Borders and shading", "all"),
    (10, "Animation", "animation"),
)
TOGETHER = {"Color", "Proximity", "Boundaries", "Shading"}  # the switches of the last figure ("all") that are on
FILLS = {"heatmap"}  # a square picture: it fills its tile, cut at the edges


def photograph(page: Page, base: str) -> dict[str, bytes]:
    """A PNG of the drawing of each figure in TILES."""
    page.goto(base + ARTICLE, wait_until="networkidle")
    page.add_style_tag(
        content=".sections, .read-bar, .site-header { display: none !important }"
    )  # nothing lies over one
    made = {}
    for _, _, cue in TILES:
        figure = page.locator(f"[data-cue='{cue}']")
        figure.scroll_into_view_if_needed()
        expect(figure).to_have_attribute("data-ready", "", timeout=30_000)
        if cue == "all":
            for button in figure.locator(".keys button").all():
                if (button.get_attribute("aria-pressed") == "true") != (button.inner_text() in TOGETHER):
                    button.click()
            for name in TOGETHER:
                expect(figure.locator(".keys button", has_text=name)).to_have_attribute("aria-pressed", "true")
        page.wait_for_timeout(1500)  # the figure's last change has been drawn
        made[cue] = figure.locator(".zoo > svg, .zoo canvas").first.screenshot()
    return made


def tile(number: int, name: str, cue: str, picture: bytes) -> str:
    source = "data:image/png;base64," + base64.b64encode(picture).decode()
    fill = ' class="fill"' if cue in FILLS else ""
    return f'<figure><img src="{source}"{fill} alt=""><figcaption><i>{number}</i>{name}</figcaption></figure>'


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", nargs="?", default="similarity-card.png", type=Path)
    parser.add_argument("--any-font", action="store_true", help="write the picture also where a caption does not fit")
    args = parser.parse_args(argv)
    with sync_playwright() as playwright:
        # CHROMIUM names a browser already installed; otherwise run `uv run playwright install chromium` once.
        browser, base = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM")), serve()
        page = browser.new_page(color_scheme="light", viewport={"width": 1100, "height": 1400}, device_scale_factor=2)
        steady(page, base)
        page.add_init_script(STILL)
        pictures = photograph(page, base)
        page.close()

        card = browser.new_page(viewport={"width": WIDE, "height": HIGH}, device_scale_factor=2)
        tiles = "".join(tile(number, name, cue, pictures[cue]) for number, name, cue in TILES)
        card.set_content(Path(__file__).with_suffix(".html").read_text().replace("<!-- tiles -->", tiles))
        card.wait_for_function("[...document.images].every((i) => i.complete && i.naturalWidth)")
        card.evaluate("document.fonts.ready")
        cut = card.evaluate(
            """() => [...document.querySelectorAll("figcaption")].filter((c) => c.scrollWidth > c.clientWidth)
                .map((c) => c.textContent).concat(document.body.scrollWidth > innerWidth ? ["the card"] : [])"""
        )
        if cut and not args.any_font:
            sys.exit(f"does not fit, so nothing was written: {cut}")
        card.screenshot(path=args.output)
        browser.close()
    print(f"{args.output}  {2 * WIDE} x {2 * HIGH}")


if __name__ == "__main__":
    main()
