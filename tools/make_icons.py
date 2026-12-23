"""Make the PNG copies of the site's icon, static/favicon.svg. Run it after changing that file.

    uv run tools/make_icons.py

Chromium draws the SVG. A browser that cannot use an SVG icon takes the 32 px copy. A phone's
home screen takes the 180 px copy: it has no transparent corners, because a phone paints those black.
"""

import os
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

STATIC = Path(__file__).parents[1] / "static"
SVG = (STATIC / "favicon.svg").read_text()
GREEN = re.search(r'<rect[^>]*fill="(#\w+)"', SVG)[1]  # the mark's own background
COPIES = {"favicon-32.png": (32, False), "apple-touch-icon.png": (180, True)}  # name: (pixels, corners filled)


def main() -> None:
    with sync_playwright() as playwright:
        # CHROMIUM names a browser already installed, as for tools/make_pdfs.py.
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        for name, (pixels, filled) in COPIES.items():
            page = browser.new_page(viewport={"width": pixels, "height": pixels})
            page.set_content(f'<body style="margin: 0; background: {GREEN if filled else "none"}">{SVG}')
            page.screenshot(path=STATIC / name, omit_background=not filled)
            page.close()
            print(f"made static/{name}")
        browser.close()


if __name__ == "__main__":
    main()
