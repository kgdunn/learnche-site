"""Make an article's thumbnail from its own figure, once for each mode, at 1280 x 720:
content/posts/<slug>/thumbnail-dark.png and thumbnail-light.png (or .jpg).

    uv run build.py && uv run tools/make_thumbnails.py            # every article listed below
    uv run tools/make_thumbnails.py <slug> [<slug> ...]            # only these

The article's card shows the one that fits the reader's mode, so a card never carries a dark picture
on a white page, nor a white one on a dark page. A shared link shows the dark one. The builder finds
the two by their names: the front matter says nothing.

Chromium draws the article's page in each mode's colours, with the figure in its finished state. All
but one part of the figure is hidden, and that part is framed at 16:9 on the colour of the card.
Run it again when the figure changes, and commit the pictures.

An article with no figure to frame gets a drawing: tools/thumbnails/<slug>.html, a piece of HTML that
fills a box of 1280 x 720 and takes its colours from the site's style sheet.
"""

import argparse
import base64
import itertools
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from tools.make_pdfs import SITE, STILL, serve, steady  # noqa: E402

WIDE, HIGH = 1280, 720
MODES = ("dark", "light")
DRAWINGS = Path(__file__).parent / "thumbnails"


@dataclass
class Recipe:
    figure: str = ""  # the figure in the article: a selector. None: the picture is the article's drawing
    part: str = ""  # the part of that figure which the thumbnail shows
    width: int = 700  # the text column's width while the figure is drawn: narrower makes the part's text larger
    frame: str | None = None  # frame these elements inside the part only, and hide the part's other children
    press: str = ""  # a button of the figure to press first, where the finished state says too little
    margin: float = 0.06  # room around the frame, as a fraction of the picture's width
    soft: bool = False  # soft shading: a JPEG, which is then a fifth of the PNG's size
    colours: str = ""  # style rules for the thumbnail alone: its own colours, so the cards are not all teal

    def file(self, mode: str) -> str:
        return f"thumbnail-{mode}.{'jpg' if self.soft else 'png'}"


def tinted(token: str, second: str = "") -> str:
    """Rules that put another colour of the site's palette where a figure uses teal, and a second one for its ochre."""
    soft = f"color-mix(in oklab, var(--{token}) 26%, var(--card))"
    ochre = f" --ochre: var(--{second}) !important;" if second else ""
    return f":root {{ --accent: var(--{token}) !important; --accent-soft: {soft} !important;{ochre} }}"


# One or two colours for each picture, all from the palette in site.css, and no main colour twice in a row down
# the list: the owner asked twice for more colour than teal and ochre, and for not every colour in every picture.
# A table of factors has no colour of its own: its low levels take one colour and its high levels another.
TINT = ".factors > :nth-child(4n + %d) { color: var(--%s) !important; border-color: currentColor !important; }"
LOW_AND_HIGH = TINT % (2, "tok-fn") + TINT % (3, "tok-num")
QUOTED = ".log q { color: var(--tok-str) !important; }"  # what the log says, in the colour of a string in code
PLOT = {"part": "canvas", "width": 420, "margin": 0.02}  # a plot, in a narrow column: its lines are then bold on a card
RECIPES = {
    "how-to-visualize-similarity": Recipe("[data-cue='shading']", ".zoo > svg", margin=0.02, soft=True),
    "forty-plant-drawings-one-physical-space": Recipe(".demo", "svg.sheets", margin=0.03, colours=tinted("tok-fn")),
    "interviewing-my-house": Recipe(".demo", ".house-scene", margin=0.03, colours=tinted("cat-4")),
    "can-a-knowledge-graph-measure-how-similar-two-documents-are": Recipe(
        ".demo", ".pairs", width=540, colours=tinted("tok-key")
    ),
    "you-keep-hearing-it-run-experiments": Recipe(".demo", ".factors", width=480, colours=LOW_AND_HIGH),
    "assembling-the-pieces-of-ai-assisted-troubleshooting": Recipe(
        ".demo", "ol.log", width=540, frame="li:nth-child(-n+3)", colours=QUOTED
    ),
    "a-trade-off-table-for-omars-designs": Recipe(
        ".demo >> nth=1", "table.staircase", margin=0.03, colours=tinted("cat-1")
    ),
    "batch-processes-can-be-mysterious": Recipe(
        ".demo", "canvas.unfold", margin=0.02, colours=tinted("cat-4", "tok-fn")
    ),
    "running-a-model-backwards-for-design": Recipe(".demo", **PLOT, colours=tinted("tok-key")),
    "keeping-a-model-current-without-chasing-noise-or-lagging": Recipe(".demo", **PLOT, colours=tinted("tok-str")),
    "same-performance-different-operating-point": Recipe(".demo", **PLOT, colours=tinted("tok-fn")),
    "6-designs-5-factors-4-candidates-3-minutes-to-evaluate-them": Recipe(".demo", "canvas.cube", margin=0.02),
    # These two have no figure to frame: each gets a drawing. The first one's article shows its drawing too.
    "ideal-tooling-required-for-product-improvement-creation": Recipe(margin=0),
    "data-scientists-uniquely-positioned-to-extract-value-from-ai-tools": Recipe(margin=0),
    "why-product-development-is-difficult": Recipe(
        ".demo", **PLOT, press="button[data-surface]", colours=tinted("cat-4")
    ),
    "why-is-corporate-training-often-so-bad-and-how-it-could-be-improved": Recipe(".demo", ".plan", width=440),
    "what-you-can-learn-from-one-extra-experiment": Recipe(".demo", **PLOT, colours=tinted("tok-key")),
    "avoid-r-squared-to-judge-regression-model-performance": Recipe(".demo", **PLOT, colours=tinted("cat-1", "cat-4")),
}

# Hide all but the part (and, with a frame, all of the part but the framed elements), put the colour of the
# figure's box behind it, and return the box around what is left: [left, top, width, height].
ISOLATE = """(part, frame) => {
  const card = getComputedStyle(document.documentElement).getPropertyValue("--card");
  const kept = frame ? [...part.querySelectorAll(frame)] : [part];
  for (const el of document.body.querySelectorAll("*")) {
    const holds = kept.some((keep) => el.contains(keep)), inside = kept.some((keep) => keep.contains(el));
    if (!holds && !inside) el.style.setProperty("visibility", "hidden", "important");
    if (holds && !kept.includes(el)) {
      for (const [name, value] of [["background", card], ["border-color", "transparent"], ["box-shadow", "none"]])
        el.style.setProperty(name, value, "important");
    }
  }
  for (const el of [document.documentElement, document.body]) el.style.setProperty("background", card, "important");
  const boxes = kept.map((el) => el.getBoundingClientRect());
  const left = Math.min(...boxes.map((b) => b.left)), top = Math.min(...boxes.map((b) => b.top));
  return [left, top, Math.max(...boxes.map((b) => b.right)) - left, Math.max(...boxes.map((b) => b.bottom)) - top];
}"""


def frame_16_by_9(left: float, top: float, width: float, height: float, margin: float) -> dict:
    """The smallest 16:9 box around a box, with a margin on every side."""
    wide = max(width, height * WIDE / HIGH) / (1 - 2 * margin)
    high = wide * HIGH / WIDE
    return {"x": left + width / 2 - wide / 2, "y": top + height / 2 - high / 2, "width": wide, "height": high}


# The column's width and the picture's colours, set before any figure is built: a figure sizes itself once,
# when it is first seen, and one on a canvas reads its colours then.
DRESS = """addEventListener("DOMContentLoaded", () => document.head.append(Object.assign(
  document.createElement("style"), { textContent: %s })))"""
COLUMN = ".prose { max-width: %dpx !important; margin-inline: auto !important; }"
SCREEN = {"width": 1400, "height": 1500}


def picture(page: Page, base: str, slug: str, recipe: Recipe) -> bytes:
    """The framed part of the figure, three times as sharp as the thumbnail needs."""
    page.add_init_script(STILL)
    page.add_init_script(DRESS % json.dumps(COLUMN % recipe.width + recipe.colours))
    page.goto(f"{base}/articles/{slug}/", wait_until="networkidle")
    if recipe.figure:
        figure = page.locator(recipe.figure).first
        figure.scroll_into_view_if_needed()
        figure.and_(page.locator("[data-ready]")).wait_for()
        if recipe.press:
            figure.locator(recipe.press).first.click()
        part = figure.locator(recipe.part).first
        part.evaluate("(part) => part.scrollIntoView({ block: 'center' })")
        page.wait_for_timeout(600)  # the figure's own transitions
    else:  # a drawing, put on the article's page: the site's colours and typeface are there
        drawing = (DRAWINGS / f"{slug}.html").read_text()
        box = f'<div id="drawing" style="width: {WIDE}px; height: {HIGH}px">{drawing}</div>'
        page.evaluate("(box) => { document.body.innerHTML = box; }", box)
        part = page.locator("#drawing")
    clip = frame_16_by_9(*part.evaluate(ISOLATE, recipe.frame), recipe.margin)
    inside = clip["x"] >= 0 and clip["y"] >= 0 and clip["x"] + clip["width"] <= SCREEN["width"]
    if not inside or clip["width"] * 3 < WIDE:
        raise SystemExit(f"{slug}: the frame is {clip}, on a screen of {SCREEN}: change the recipe")
    return page.screenshot(clip=clip)


def make_thumbnails(slugs: list[str]) -> None:
    base = serve()
    with sync_playwright() as playwright:
        # CHROMIUM names a browser already installed; otherwise run `uv run playwright install chromium` once.
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        easel = browser.new_page(viewport={"width": WIDE, "height": HIGH})  # brings the picture to its size
        for slug, mode in itertools.product(slugs, MODES):
            page = browser.new_page(color_scheme=mode, device_scale_factor=3, viewport=SCREEN)
            steady(page, base)
            sharp = base64.b64encode(picture(page, base, slug, RECIPES[slug])).decode()
            page.close()
            easel.set_content(
                f'<body style="margin: 0"><img src="data:image/png;base64,{sharp}" width="{WIDE}" height="{HIGH}">'
            )
            target = ROOT / "content/posts" / slug / RECIPES[slug].file(mode)
            easel.screenshot(path=target, **({"type": "jpeg", "quality": 88} if RECIPES[slug].soft else {}))
            print(f"{target.relative_to(ROOT)}  {target.stat().st_size // 1024} kB")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slugs", nargs="*", help="articles to draw (default: every article with a recipe)")
    args = parser.parse_args()
    if unknown := set(args.slugs) - set(RECIPES):
        parser.error(f"no recipe for: {', '.join(sorted(unknown))}")
    if missing := [slug for slug in args.slugs or RECIPES if not (SITE / "articles" / slug / "index.html").exists()]:
        parser.error(f"not built: {', '.join(missing)}")
    make_thumbnails(args.slugs or list(RECIPES))
