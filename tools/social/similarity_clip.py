"""A film for a post about "How to visualize similarity?": the borders figure while its Run slider is dragged.

    uv run build.py && uv run tools/social/similarity_clip.py [similarity-run-slider.mp4] [--borders-only]

A cursor takes 45 runs one at a time, then drags fast along the 500 runs, so the borders of the earlier runs
fade behind it. At about 10 s the shading of the article's own run comes in under its borders; a second fast
drag follows, and a click on "500 runs" ends the film on the summary. With --borders-only there is no shading.
About 20 s at 30 frames a second, 1422 x 1384, under 5 MB. It needs ffmpeg, and it is not committed.

How it is drawn. Chromium photographs the figure once for each frame, and real mouse events move the slider.
The figure's fades do not run on the clock: before a photograph, each of them is set to the time of that
frame, so a slow computer makes the same film. The shading is the article's shading figure in a second tab,
with all but its clouds hidden: each frame, its picture of the same run is laid under the borders.

The shading's color is the article's own group that an animal is with, and not one color for each group of a
rerun (each_runs_groups in the article's make_data.py). So colors and borders match exactly only in the
article's own run, run 0: the shading comes in there.
"""

import argparse
import base64
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))
from tools.make_pdfs import serve, steady  # noqa: E402

ARTICLE = "/articles/how-to-visualize-similarity/"
FPS, RUNS = 30, 500
SLOW, STEP = 45, 0.12  # the runs taken one at a time, and the seconds each one stays
FIRST, SECOND = (0.6, 1.0, -0.01), (0.5, 1.0)  # where each second of the two fast drags ends, along the track
HOLD = 3.2  # seconds on the article's own run, while the shading comes in during the first of them
T_DOWN, T_SLOW = 0.9, 1.3  # the mouse button goes down; the first step
T_FAST = T_SLOW + SLOW * STEP + 0.5
T_MIX = T_FAST + len(FIRST)
THUMB = 10  # px from an end of the slider to the middle of its thumb there; with 11, the left end gave run 1

# In a tab, for one figure: tick(ms) sets every fade to the time of the frame; run(k) picks a run, as a drag does.
SETUP = """(cue) => {
  const born = new WeakMap(), figure = document.querySelector(`[data-cue='${cue}']`);
  window.tick = (now) => {
    for (const a of figure.getAnimations({ subtree: true })) {
      if (!born.has(a)) { born.set(a, now); a.pause(); }
      const t = now - born.get(a), end = a.effect.getComputedTiming().endTime;
      if (t >= end) a.finish(); else a.currentTime = t;
    }
  };
  const pick = figure.querySelector(".row input");
  window.run = async (k) => {
    pick.value = k; pick.dispatchEvent(new Event("input", { bubbles: true }));
    await new Promise((done) => setTimeout(done, 0));
  };
  const buttons = [...figure.querySelectorAll(".controls button")];
  window.many = () => buttons.find((b) => b.textContent.includes("500")).click();
}"""
# In the borders tab: a ring that follows the mouse, and under(picture, strength), which lays the shading under.
STAGE = """() => {
  const dot = document.createElement("div");
  dot.style.cssText = "position:fixed;z-index:99;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;" +
    "background:rgba(20,30,40,.14);border:2px solid rgba(20,30,40,.5);pointer-events:none;left:-99px;top:-99px";
  document.body.append(dot);
  addEventListener("mousemove", (e) => { dot.style.left = e.clientX + "px"; dot.style.top = e.clientY + "px"; }, true);
  const zoo = document.querySelector("[data-cue='boundaries'] .zoo"), svg = zoo.querySelector("svg");
  const under = new Image();
  zoo.style.position = svg.style.position = "relative";
  svg.style.zIndex = 1;
  under.style.cssText = `position:absolute;z-index:0;left:${svg.offsetLeft}px;top:${svg.offsetTop}px;` +
    `width:${svg.clientWidth}px;height:${svg.clientHeight}px;opacity:0`;
  zoo.prepend(under);
  window.under = async (data, strength) => { under.src = data; await under.decode(); under.style.opacity = strength; };
}"""
PLAIN = ".sections, .read-bar, .site-header, .bubble { display: none !important } * { user-select: none !important }"
CLOUDS_ONLY = "[data-cue='shading'] .zoo > svg > :not(.shade):not(defs) { visibility: hidden !important }"


def ease(u: float) -> float:
    return u * u * (3 - 2 * u)


def times(hold: float) -> tuple[float, float, float]:
    """When the mouse button comes up, when "500 runs" is clicked, and when the film ends."""
    up = T_MIX + hold + len(SECOND)
    return up, up + 1.5, up + 3.4


def sweep(t: float, start: float, places: tuple[float, ...]) -> float:
    k = min(int(t), len(places) - 1)
    a, b = (start, *places)[k], places[k]
    return a + (b - a) * ease(min((t - k) / 0.88, 1))


def place(t: float, hold: float) -> float:
    """Where the slider's thumb is at time t, along its track: 0 is the article's own run, 1 is run 500."""
    if t < T_SLOW:
        return 0
    if t < T_FAST:
        return min(int((t - T_SLOW) / STEP + 1), SLOW) / RUNS
    if t < T_MIX:
        return sweep(t - T_FAST, SLOW / RUNS, FIRST)
    if t < T_MIX + hold:
        return FIRST[-1]
    return sweep(t - T_MIX - hold, FIRST[-1], SECOND)


def ready(page: Page, base: str, cue: str) -> None:
    """The article with one figure at the top of the screen, its own play stopped, showing all 500 runs."""
    steady(page, base)
    page.goto(base + ARTICLE, wait_until="networkidle")
    page.add_style_tag(content=PLAIN)
    figure = page.locator(f"[data-cue='{cue}']")
    figure.scroll_into_view_if_needed()
    page.wait_for_function(f"document.querySelector(\"[data-cue='{cue}'] .row input\")", timeout=30_000)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1500)  # the page has stopped moving, so what is measured next stays true
    top = "el => scrollTo(0, el.getBoundingClientRect().top + scrollY - 12)"
    figure.evaluate(top)
    figure.locator(".controls button", has_text="500 runs").click()  # a touch: the figure's own play stops
    page.evaluate("document.activeElement.blur()")
    figure.evaluate(top)
    page.evaluate(SETUP, cue)


def frames(folder: Path, shading: bool) -> int:
    """Write the film's frames to the folder as 0000.png, 0001.png, ..., and return how many."""
    hold = HOLD if shading else 0
    t_up, t_click, t_end = times(hold)
    with sync_playwright() as playwright:
        # CHROMIUM names a browser already installed; otherwise run `uv run playwright install chromium` once.
        browser, base = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM")), serve()
        context = browser.new_context(
            color_scheme="light", viewport={"width": 760, "height": 900}, device_scale_factor=2
        )
        page, shades = context.new_page(), context.new_page()
        if shading:
            ready(shades, base, "shading")
            shades.add_style_tag(content=CLOUDS_ONLY)
        clouds = shades.locator("[data-cue='shading'] .zoo > svg").first
        ready(page, base, "boundaries")
        figure = page.locator("[data-cue='boundaries']")
        figure.locator(".controls > input").first.focus()
        page.keyboard.press("Home")  # the zoom slider: the whole map
        page.evaluate("document.activeElement.blur()")
        page.wait_for_timeout(600)
        page.evaluate(STAGE)
        pick, many = figure.locator(".row input"), figure.locator(".controls button", has_text="500 runs")
        whole, track, spot = figure.bounding_box(), pick.bounding_box(), many.bounding_box()
        y, left, right = track["y"] + track["height"] / 2, track["x"] + THUMB, track["x"] + track["width"] - THUMB
        button = (spot["x"] + spot["width"] / 2, spot["y"] + spot["height"] / 2)
        clip = {"x": whole["x"] - 6, "y": whole["y"] - 6, "width": whole["width"] + 12, "height": whole["height"] + 12}

        def at(along: float) -> float:
            return left + along * (right - left)

        down = up = clicked = False
        count = int(t_end * FPS)
        for f in range(count):
            t = f / FPS
            if t < T_DOWN:  # the cursor comes to the thumb
                u = ease(min(t / (T_DOWN - 0.25), 1))
                page.mouse.move(at(0) - 70 * (1 - u), y - 90 * (1 - u))
            elif t < t_up:
                if not down:
                    page.mouse.down()
                    if shading:
                        shades.evaluate("run(1)")
                    page.wait_for_timeout(500)  # the runs arrive, in both tabs
                    if shading:
                        shades.evaluate("many()")
                    down = True
                for part in (0.5, 1):  # two places a frame, as a hand gives more than one a frame
                    page.mouse.move(at(place(t - (1 - part) / FPS, hold)), y)
            elif t < t_click:
                if not up:
                    page.mouse.up()
                    up = True
                u = ease(min(max(t - t_up - 0.8, 0) / 0.6, 1))
                page.mouse.move(at(SECOND[-1]) + (button[0] - at(SECOND[-1])) * u, y + (button[1] - y) * u)
            elif not clicked:
                page.mouse.down()
                page.mouse.up()
                if shading:
                    shades.evaluate("many()")
                clicked = True
            page.evaluate("t => tick(t)", 1000 * t)
            if shading and t >= T_MIX:
                if not clicked:
                    shades.evaluate("k => run(k)", int(pick.input_value()))
                shades.evaluate("t => tick(t)", 1000 * t)
                picture = base64.b64encode(clouds.screenshot(type="jpeg", quality=95)).decode()
                page.evaluate(
                    "([data, s]) => under(data, s)", ["data:image/jpeg;base64," + picture, ease(min(t - T_MIX, 1))]
                )
            page.screenshot(path=folder / f"{f:04d}.png", clip=clip)
            if f % (5 * FPS) == 0:
                print(f"{t:4.0f} s of {t_end:.0f}: run {pick.input_value()}", flush=True)
        browser.close()
    return count


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", nargs="?", default="similarity-run-slider.mp4", type=Path)
    parser.add_argument("--borders-only", action="store_true", help="without the shading under the borders")
    args = parser.parse_args(argv)
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is needed to make the film from its frames")
    with tempfile.TemporaryDirectory() as folder:
        count = frames(Path(folder), shading=not args.borders_only)
        # The last frame stays 1.2 s. yuv420p and faststart: the film plays everywhere, and before all of it has come.
        look = "tpad=stop_mode=clone:stop_duration=1.2,format=yuv420p"
        film = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-movflags", "+faststart"]
        command = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-framerate",
            str(FPS),
            "-i",
            f"{folder}/%04d.png",
            "-vf",
            look,
        ]
        subprocess.run([*command, *film, str(args.output)], check=True)
    print(f"{args.output}  {count / FPS + 1.2:.1f} s, {args.output.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
