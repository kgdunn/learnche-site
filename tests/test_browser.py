"""The built pages in Chromium: they fit a phone, equations typeset, Python runs, and nothing errors."""

import base64
import json
import os
import re

import pytest
from playwright.sync_api import Error, Route, expect, sync_playwright

import build
from tools.make_pdfs import OUTSIDE, PRINT_LAYOUT, READY, SCROLL_THROUGH, STILL, serve, steady
from tools.make_thumbnails import HIGH, RECIPES, WIDE

pytestmark = pytest.mark.browser

PAGES = ["/", "/articles/", "/courses/", "/publications/", "/about/", "/stats/", "/privacy/", "/404.html"]
PAGES.append("/articles/tagged/data-science/")  # the list for one tag, with every other tag below it
SOURCES = sorted(build.ROOT.glob("content/posts/*/index.md"))
POSTS = [f"/articles/{source.parent.name}/" for source in SOURCES]
RUNNABLE = [f"/articles/{source.parent.name}/" for source in SOURCES if "```python run" in source.read_text()]


class Steady:
    """The tests' browser. Its pages get each outside file (KaTeX, Pyodide, Plotly) from one download a run."""

    def __init__(self, browser, base):
        self.browser, self.base = browser, base

    def new_page(self, **options):
        page = self.browser.new_page(**options)
        steady(page, self.base)
        return page

    def new_context(self, **options):
        context = self.browser.new_context(**options)
        steady(context, self.base)
        return context


@pytest.fixture(scope="module")
def browser():
    build.build(include_drafts=True)  # a draft's figures are tested too, before it is published
    with sync_playwright() as p:
        chromium, base = p.chromium.launch(executable_path=os.environ.get("CHROMIUM")), serve()
        yield Steady(chromium, base), base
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


def test_an_outside_file_that_fails_once_is_asked_for_again_and_then_kept_for_the_run(browser, monkeypatch):
    """The CDN not answering for a moment must not fail a test, a PDF or a deploy."""
    chromium, base = browser
    typesetter = re.compile(r"katex\.min\.js$")
    for url in [url for url in OUTSIDE if typesetter.search(url)]:
        del OUTSIDE[url]  # as at the start of a run
    asked, download = [], Route.fetch

    def fails_once(route, **options):
        if typesetter.search(route.request.url):
            asked.append(route.request.url)
            if len(asked) == 1:
                raise Error("net::ERR_CONNECTION_RESET")
        return download(route, **options)

    monkeypatch.setattr(Route, "fetch", fails_once)
    for _ in range(2):  # the second page gets the file without a download
        page = chromium.new_page()
        page.goto(base + POSTS[0], wait_until="networkidle")
        page.wait_for_function("document.querySelectorAll('.math:not(:has(.katex))').length === 0")
        page.close()
    assert len(asked) == 2, asked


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
    asked_for = []
    page.on("request", lambda request: asked_for.append(request.url))
    page.goto(base + path, wait_until="networkidle")
    for block in page.locator(".run-python").all():
        block.get_by_role("button").click()
        status = block.locator(".run-status")
        status.filter(has_text=re.compile("^(Done|Stopped)")).wait_for(timeout=180_000)
        output = block.locator(".run-result").inner_text()
        assert status.inner_text() == "Done.", output
        for echo in echoes(block.locator("code").inner_text()):
            for number in re.findall(r"-?\d+(?:\.\d+)?", echo):
                assert number in output, f"{path}: the comment {echo.strip()!r} is not what {output!r} printed"
    page.close()
    python = [url for url in asked_for if "/pyodide/" in url]
    assert python and all("/pyc/" in url for url in python), "Python's packages come compiled, from the pyc folder"
    # Code that names no part of process-improve but its designed experiments downloads nothing to fit or draw with.
    code = SOURCES[POSTS.index(path)].read_text()
    if set(re.findall(r"process_improve\.(\w+)", code)) == {"experiments"} and "plotly" not in code:
        heavy = [url for url in asked_for if re.search("statsmodels|scikit_learn|plotly|openpyxl", url)]
        assert not heavy, f"{path} downloaded {heavy}"


def echoes(code):
    """The comments that repeat what a block prints: after a print(...), on its line or on the lines below it."""
    found, printing = [], False
    for line in code.splitlines():
        if printing and line.strip().startswith("#"):
            found.append(line.strip()[1:])
        elif same_line := re.search(r"print\(.*\)\s+#(.+)", line):
            found.append(same_line[1])
            printing = True
        else:
            printing = "print(" in line
    return found


def test_a_package_imported_out_of_sight_is_loaded_and_the_blocks_run_again_from_the_top(browser):
    """The second block imports tqdm where the worker cannot see it, after a line that must not run twice."""
    chromium, base = browser
    page = chromium.new_page()
    asked_for = []
    page.on("request", lambda request: asked_for.append(request.url))
    page.goto(base + "/404.html")
    second = (
        "import importlib\nseen.append(1)\nbar = importlib.import_module('tq' + 'dm')\nprint(len(seen), bar.__name__)"
    )
    replies = page.evaluate(
        """async ([version, blocks]) => {
          const worker = new Worker(`/site-assets/js/python-worker.js?pyodide=${version}`, { type: "module" });
          const run = (id) => new Promise((resolve) => {
            worker.addEventListener("message", ({ data }) => { if (data.id === id) resolve(data.result); });
            worker.postMessage({ id, source: blocks[id], filename: "article.py", datasets: {} });
          });
          return [await run(0), await run(1), await run(2)];
        }""",
        [build.SITE["cdn"]["pyodide"], ["seen = []", second, "print(len(seen))"]],
    )
    page.close()
    assert [reply["error"] for reply in replies] == [None, None, None]
    assert [reply["stdout"] for reply in replies] == ["", "1 tqdm\n", "1\n"]
    assert any("tqdm" in url for url in asked_for), "tqdm was downloaded when the code asked for it"


def test_echoes_are_read_from_the_line_of_a_print_and_the_lines_below():
    code = "x = 1  # not this\nprint(x)  # 1\nfor v in [2, 3]:\n    print(v)\n# 2\n# 3\ny = 4\n# nor this"
    assert echoes(code) == [" 1", " 2", " 3"]


def open_demo(browser, slug, name, errors):
    """The page of an article, with motion stopped, and its interactive figure once it has drawn."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{base}/articles/{slug}/", wait_until="networkidle")
    demo = page.locator(f"[data-demo^='{name}.js']")
    demo.scroll_into_view_if_needed()
    page.locator(f"[data-demo^='{name}.js'][data-ready]").wait_for()
    return page, demo


def test_the_house_names_its_worst_suspect_at_each_outdoor_temperature(browser):
    errors = []
    page, demo = open_demo(browser, "interviewing-my-house", "suspects", errors)
    demo.get_by_role("button", name="Windows").click()
    expect(demo.locator(".ask")).to_contain_text("It is the shared wall, with 950 W. You accused the windows: 610 W.")
    demo.locator("input").fill("15")  # the soil stays cold when the weather does not
    expect(demo.locator(".ask")).to_contain_text("It is the floor and the soil, with 250 W.")
    demo.get_by_role("button", name="Ask again").click()
    expect(demo.locator(".ask")).to_contain_text("Which of these six lets the most heat out?")
    page.close()
    assert not errors


def test_the_reader_draws_the_heat_and_the_room_follows(browser):
    errors = []
    page, demo = open_demo(browser, "interviewing-my-house", "heat-ahead", errors)
    note, today = demo.locator(".note"), demo.locator(".readout b").first
    demo.get_by_role("button", name="Thermostat").click()
    expect(today).to_have_text("€7.97")  # what the article's Python block prints: a test runs it
    demo.get_by_role("button", name="Best plan").click()
    expect(today).to_have_text("€7.57")
    expect(note).to_have_text("Comfortable all day, and €0.40 cheaper than the thermostat.")
    bars = demo.locator("canvas").first
    bars.scroll_into_view_if_needed()
    box = bars.bounding_box()
    for height, verdict in ((0.12, "Too warm"), (0.8, "Too cold")):  # one stroke along the top, one near the bottom
        page.mouse.move(box["x"] + 40, box["y"] + height * box["height"])
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] - 14, box["y"] + height * box["height"], steps=4)
        page.mouse.up()
        expect(note).to_contain_text(verdict)
    page.close()
    assert not errors


def test_the_cube_of_batches_unfolds_to_a_table_and_a_map_that_answers_a_tap(browser):
    errors = []
    page, demo = open_demo(browser, "batch-processes-can-be-mysterious", "unfold", errors)
    note, slider = demo.locator(".note"), demo.locator("input")
    for place, text in (("0", "A cube of data."), ("1", "Now it is a table."), ("2", "A map of all 55 batches.")):
        slider.fill(place)
        expect(note).to_contain_text(text)
    canvas = demo.locator("canvas")
    canvas.scroll_into_view_if_needed()
    x, y = canvas.evaluate(
        """async (canvas) => {
          const { scales } = await import('/site-assets/js/plot.js');
          const { nylon } = await (await fetch('batches.json')).json();
          const s = scales(canvas, { x: [-52, 76], y: [-36, 48] }), [a, b] = nylon.scores[nylon.batches.indexOf(54)];
          return [s.px(a), s.py(b)];
        }"""
    )
    canvas.click(position={"x": x, "y": y})
    expect(note).to_have_text("Batch 54: poor quality. It lies far from the others.")
    page.close()
    assert not errors


def test_the_reader_stops_a_batch_and_hears_what_the_model_and_the_laboratory_found(browser):
    chromium, base = browser
    errors = []
    page = chromium.new_page(viewport={"width": 375, "height": 900})  # with motion: the batches run
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{base}/articles/batch-processes-can-be-mysterious/", wait_until="networkidle")
    demo = page.locator("[data-demo^='watch.js']")
    demo.scroll_into_view_if_needed()
    page.locator("[data-demo^='watch.js'][data-ready]").wait_for()
    note, stop, following = demo.locator(".note"), *(demo.get_by_role("button", name=n) for n in ("Stop", "Next"))
    expect(note).to_contain_text("Batch 1 of 4 is running.")
    stop.click()
    expect(note).to_contain_text("before anything had happened; the model raised its alarm at sample 105.")
    expect(note).to_contain_text("2.0 standard deviations below normal")
    following.click()
    stop.click()
    expect(note).to_contain_text("nothing was wrong: a false alarm.")
    following.click()
    expect(note).to_contain_text("Batch 3 of 4 is running.")
    page.close()
    assert not errors


def test_each_candidate_for_the_cell_fills_the_column_and_says_why_it_fails_or_works(browser):
    errors = []
    page, demo = open_demo(browser, "a-trade-off-table-for-omars-designs", "cell-entry", errors)
    note, rows = demo.locator(".note"), demo.locator("tbody tr")
    expect(rows).to_have_count(10)  # 9 to 27 runs
    demo.get_by_role("button", name="Entanglement").click()
    rise = "from 13 to 15 runs it rises from 0.30 to 0.38, and from 21 to 23 runs it rises from 0.05 to 0.18"
    expect(note).to_contain_text(rise)
    expect(demo.locator("tr.worse")).to_have_count(2)
    demo.get_by_role("button", name="D-optimality").click()
    expect(note).to_contain_text("every cell says 0.42 to 0.44")
    demo.get_by_role("button", name="Power").click()
    with_19_runs = rows.nth(5).locator("td b")
    expect(with_19_runs).to_have_text(["0.91", "0.83", "0.42"])  # the book: 0.4154 for a quadratic
    demo.locator("input").fill("6")
    expect(demo.locator("output")).to_have_text(re.compile("^2 . the noise$"))
    expect(with_19_runs.last).to_have_text("0.93")
    demo.get_by_role("button", name="Fit and spare runs").click()
    expect(rows.nth(2).locator("b").first).to_have_text("Full 3")
    page.close()
    assert not errors


def test_a_cell_of_the_trade_off_table_folds_its_runs_and_explains_itself(browser):
    chromium, base = browser
    errors = []
    page = chromium.new_page(viewport={"width": 375, "height": 900})  # with motion: the pairs fold
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{base}/articles/a-trade-off-table-for-omars-designs/", wait_until="networkidle")
    demo = page.locator("[data-demo^='staircase.js']")
    demo.scroll_into_view_if_needed()
    page.locator("[data-demo^='staircase.js'][data-ready]").wait_for()
    note, cell = demo.locator(".note"), lambda runs: demo.get_by_role("button", name=f"{runs} runs, 4 factors")
    cell(15).click()
    expect(demo.locator("svg.fold:not(.folded) circle.mirror")).to_have_count(7)  # the runs first, in two rows
    expect(note).to_contain_text("as many runs as the 15 terms of the full model, and still it cannot be fitted")
    expect(demo.locator("svg.fold.folded rect.missing")).to_have_count(3)  # then the fold: 3 interactions lack a row
    cell(21).click()
    expect(cell(21)).to_have_attribute("aria-pressed", "true")
    expect(note).to_contain_text("11 distinct rows are left. That is enough for all 11")
    expect(demo.locator("svg.fold rect.missing")).to_have_count(0)
    page.close()
    assert not errors


def test_one_pipe_is_followed_across_four_drawings_and_then_seen_as_one_space(browser):
    chromium, base = browser
    errors, asked_for = [], []
    page = chromium.new_page(viewport={"width": 375, "height": 900})  # with motion: it starts at the first drawing
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: asked_for.append(request.url))
    page.goto(f"{base}/articles/forty-plant-drawings-one-physical-space/", wait_until="networkidle")
    demo = page.locator("[data-demo^='follow-pipe.js']")
    demo.scroll_into_view_if_needed()
    page.locator("[data-demo^='follow-pipe.js'][data-ready]").wait_for()
    note, opened = demo.locator(".note"), demo.locator(".opened b")
    demo.get_by_role("button", name="Follow the pipe to sheet 36").click()
    expect(note).to_contain_text("Sheet 36, the chilled-water header.")
    demo.locator("svg .flag.go").click()  # the flag on the drawing does what the button does
    expect(note).to_contain_text("Sheet 37, the pipe rack.")
    demo.get_by_role("button", name="Follow the pipe to sheet 41").click()
    expect(opened).to_have_text(["22", "36", "37", "41"])
    demo.get_by_role("button", name="See the four as one space").click()
    expect(note).to_contain_text("28 m of pipe")
    expect(note).to_contain_text("on sheet 07, blows its hot exhaust through the wall 3 m from")
    expect(demo.locator("svg.space .unit")).to_have_count(5)
    page.close()
    assert not errors
    assert not [url for url in asked_for if url.endswith(".mp4")], "the film downloads only when the reader plays it"


def test_a_figure_that_left_by_the_top_does_not_sink_back_into_view(browser):
    """A hidden figure sits 24 px lower. Above the screen that brought it back into view, and it pulsed."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 1000, "height": 1000})
    page.goto(f"{base}/articles/forty-plant-drawings-one-physical-space/", wait_until="networkidle")
    film = "document.querySelector('figure.video').getBoundingClientRect()"
    # Leave a little less of the film on screen than the 12% that counts as in view: 24 px lower, it is over 12%.
    page.evaluate(f"(() => {{ const box = {film}; scrollTo(0, scrollY + box.bottom - (0.12 * box.height - 8)); }})()")
    page.wait_for_timeout(1500)
    tops = []
    for _ in range(6):
        page.wait_for_timeout(200)
        tops.append(page.evaluate(f"{film}.top"))
    page.close()
    assert max(tops) - min(tops) < 1, tops


def test_the_same_idea_is_matched_under_its_two_names(browser):
    chromium, base = browser
    errors = []
    page = chromium.new_page(viewport={"width": 375, "height": 900})  # with motion: nothing is matched yet
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{base}/articles/can-a-knowledge-graph-measure-how-similar-two-documents-are/", wait_until="networkidle")
    demo = page.locator("[data-demo^='same-idea.js']")
    demo.scroll_into_view_if_needed()
    page.locator("[data-demo^='same-idea.js'][data-ready]").wait_for()
    note, name = demo.locator(".note"), lambda text: demo.get_by_role("button", name=text, exact=True)
    name("Disturbance").click()
    name("nonadditivity").click()
    expect(note).to_have_text('Not the same idea as "Disturbance". Try another name.')
    name("nuisance factor").click()
    expect(note).to_contain_text("4 to go.")
    expect(demo.locator(".found")).to_have_count(2)
    same_row = "(buttons) => buttons.map((b) => b.style.gridRow)"
    assert len(set(demo.locator(".found").evaluate_all(same_row))) == 1  # the pair stands on one row
    name("Show me").click()
    expect(demo.locator(".found")).to_have_count(10)
    expect(note).to_contain_text("65 of the chapter's 237 terms turned up under one")
    page.close()
    assert not errors


def test_a_topic_of_the_map_says_what_only_the_chapter_has(browser):
    errors = []
    page, demo = open_demo(browser, "can-a-knowledge-graph-measure-how-similar-two-documents-are", "coverage", errors)
    note = demo.locator(".note")
    expect(note).to_contain_text("The textbook defines 124 of the chapter's 237 terms as the chapter does.")
    demo.get_by_role("button", name="DSD and OMARS").click()
    expect(note).to_contain_text("the textbook defines 5 of the 16 terms as the chapter does")
    expect(note).to_contain_text("OMARS trade-off table")
    demo.get_by_role("button", name="Composite designs").click()
    expect(note).to_contain_text("Nothing here is the chapter's alone.")
    page.close()
    assert not errors


def test_a_plan_in_plain_words_becomes_python_code_that_runs(browser):
    """The figure writes the reader's plan into the article's runnable block, and Run runs that."""
    errors = []
    page, demo = open_demo(browser, "you-keep-hearing-it-run-experiments", "plan", errors)
    plain, note, code = demo.locator(".ask"), demo.locator(".note"), page.locator(".run-python code")
    expect(plain).to_contain_text("This plan has 10 runs: all 8 combinations")
    demo.get_by_role("button", name="Add a factor").click()
    demo.get_by_label("Runs at the middle").fill("0")
    demo.get_by_label("Name of factor 1").fill('Oven "top" heat')
    expect(plain).to_contain_text("This plan has 16 runs: all 16 combinations of low and high for the 4 factors.")
    expect(demo.locator("tbody tr")).to_have_count(16)
    expect(code).to_contain_text('Factor(name="Oven \\"top\\" heat", low=160, high=180, units="°C"),')
    expect(code).to_contain_text("print(design.n_runs)  # 16")
    assert code.locator("span.s2").count() >= 8  # coloured as the page's other code is
    # A plan that cannot be made says what to change, and leaves the code as it was.
    demo.get_by_label("Low value of factor 2").fill("20")
    expect(note).to_have_text("Give Time a low value below its high value.")
    expect(code).to_contain_text('Factor(name="Time", low=10, high=14, units="min"),')
    demo.get_by_label("Low value of factor 2").fill("11")
    demo.get_by_label("Name of factor 3").fill("time")
    expect(note).to_contain_text("Give each its own name.")
    demo.get_by_label("Name of factor 3").fill("Butter")
    expect(code).to_contain_text('Factor(name="Time", low=11, high=14, units="min"),')
    block = page.locator(".run-python")
    block.get_by_role("button").click()
    status = block.locator(".run-status")
    status.filter(has_text=re.compile("^(Done|Stopped)")).wait_for(timeout=180_000)
    output = block.locator(".run-result").inner_text()
    assert status.inner_text() == "Done.", output
    assert 'Oven "top" heat' in output and "Sugar" in output and output.strip().endswith("16"), output
    page.close()
    assert not errors


def test_a_log_is_searched_as_written_and_with_its_terms_unified(browser):
    errors = []
    page, demo = open_demo(browser, "assembling-the-pieces-of-ai-assisted-troubleshooting", "case-file", errors)
    found, entries, search = demo.locator(".ask"), demo.locator(".log li"), demo.get_by_label("Search the log")
    expect(entries).to_have_count(7)  # shown finished: the terms unified
    expect(found).to_contain_text("Found 7 of the 7 times that fermenter 2 foamed over. Read as: FV-02 + foam-over.")
    demo.get_by_role("button", name="As written").click()
    expect(entries).to_have_count(1)
    search.fill("overflow")  # as written, the word also finds another tank's overflow
    expect(found).to_have_text("Found 1 of the 7 times that fermenter 2 foamed over, and 1 entry about something else.")
    demo.get_by_role("button", name="Terms unified").click()
    expect(entries).to_have_count(7)
    expect(demo.locator(".log .failed")).to_have_count(5)  # the fixes that did not work are kept
    search.fill("FV-03 overflow")  # nothing foamed over on fermenter 3: the words still find its entry
    expect(entries).to_have_count(1)
    expect(found).to_contain_text("Found 0 of the 7 times")
    demo.get_by_role("button", name="The air flow is too high").click()
    expect(demo.locator(".note")).to_contain_text("23 November 2022: 20% less air stopped the foam")
    page.close()
    assert not errors


def test_the_log_figure_keeps_its_height_while_it_plays(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 900})  # with motion: the searches take turns
    page.goto(f"{base}/articles/assembling-the-pieces-of-ai-assisted-troubleshooting/", wait_until="networkidle")
    demo = page.locator("[data-demo^='case-file.js']")
    demo.scroll_into_view_if_needed()
    page.locator("[data-demo^='case-file.js'][data-ready]").wait_for()
    heights = []
    for phrase in ("foaming on fermenter 2", "foam-over F2", "FV-02 overflow"):
        expect(demo.get_by_label("Search the log")).to_have_value(phrase, timeout=8000)
        expect(demo.locator(".log li")).to_have_count(1)
        heights.append(demo.bounding_box()["height"])
    assert heights[1] >= heights[0] and heights[2] == heights[1], heights  # it may grow once, and never shrinks
    page.close()


LIGHT, DARK, PAPER = "rgb(251, 250, 247)", "rgb(16, 20, 24)", "rgb(255, 255, 255)"


def test_the_light_dark_switch_cycles_is_kept_and_is_shared_with_the_book(browser):
    chromium, base = browser
    page = chromium.new_page(color_scheme="light")
    page.goto(base + "/", wait_until="networkidle")
    switch, body = page.locator(".mode-switch"), page.locator("body")
    stored = lambda: page.evaluate("[localStorage.mode, localStorage.theme]")  # noqa: E731 the book's keys
    expect(switch).to_have_attribute("aria-label", "Colour mode: the system's")
    expect(body).to_have_css("background-color", LIGHT)
    switch.click()  # on a light system, the first click goes dark
    expect(body).to_have_css("background-color", DARK)
    assert stored() == ["dark", "dark"]
    page.reload()
    expect(body).to_have_css("background-color", DARK)
    expect(switch).to_have_attribute("aria-label", "Colour mode: dark")
    page.emulate_media(media="print")  # the PDF stays on white paper
    expect(body).to_have_css("background-color", PAPER)
    page.emulate_media(media="screen")
    switch.click()
    expect(body).to_have_css("background-color", LIGHT)
    switch.click()
    assert stored() == ["auto", "light"]
    page.close()

    page = chromium.new_page(color_scheme="dark")
    page.goto(base + "/articles/", wait_until="networkidle")
    page.locator(".mode-switch").click()  # on a dark system, the first click goes light
    expect(page.locator("body")).to_have_css("background-color", LIGHT)
    page.close()


@pytest.mark.parametrize("width", [375, 1280])
def test_the_light_dark_switch_sits_at_the_top_right_on_the_row_of_the_name(browser, width):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": width, "height": 800})
    page.goto(base + "/", wait_until="networkidle")
    brand, switch = page.locator(".brand").bounding_box(), page.locator(".mode-switch").bounding_box()
    page.close()
    assert brand["y"] <= switch["y"] + switch["height"] / 2 <= brand["y"] + brand["height"]
    assert width - (switch["x"] + switch["width"]) < 50  # at the right edge, inside the header's padding


def similar_animals(browser, cue):
    """One of the figures on similarity, in its finished state."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator(f"[data-cue='{cue}']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    return page, figure


def test_a_table_of_words_fits_a_phone_without_scrolling_sideways(browser):
    """The table that opens the article on similarity has three columns of words and one of ranks (the owner asked
    for the fourth on 28 December 2026): a 375 px phone shows all of it."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800}, has_touch=True)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    # A wide font where it is installed, as it is where pull requests are checked: a narrow one hides a table too wide.
    page.add_style_tag(content=':root { --sans: "DejaVu Sans", system-ui, sans-serif; }')
    table = page.locator(".prose > table")
    assert table.locator("tbody tr").count() == 10
    assert table.evaluate("(t) => t.scrollWidth - t.clientWidth") == 0
    table.get_by_role("link", name="6. Proximity").tap()  # a row's name goes to its section
    top = "document.getElementById('6-proximity').getBoundingClientRect().top"
    page.wait_for_function(f"() => {top} >= 0 && {top} < 200")
    page.close()


def test_each_way_to_show_similarity_draws_the_same_hundred_animals(browser):
    ways = ["shape", "color", "texture", "labels", "proximity", "lines", "boundaries", "shading", "animation", "all"]
    page, _ = similar_animals(browser, ways[0])
    for way in ways:
        figure = page.locator(f"[data-cue='{way}']")
        figure.scroll_into_view_if_needed()
        expect(figure).to_have_attribute("data-ready", "")
        expect(figure.locator(".markers > g")).to_have_count(100)
        expect(figure.locator(".note")).not_to_be_empty()
    page.close()


def test_the_reader_can_give_away_the_control_of_the_animation_and_take_it_back(browser):
    """The owner asked for the human control to be named below the slider, with an option to turn it off
    (27 December 2026). The moving figures are switched off here: the reader asks for this play, so it runs."""
    page, figure = similar_animals(browser, "animation")
    slider, pace = figure.locator("input[type=range]"), figure.locator(".pace")
    hand = figure.get_by_role("button", name="Human control")
    expect(pace).to_contain_text("Human-controlled: you set the pace with the slider")
    expect(hand).to_have_attribute("aria-pressed", "true")
    expect(slider).to_be_enabled()
    start = slider.input_value()
    page.clock.install()  # the page's clock, so that no time is spent waiting
    hand.click()
    expect(hand).to_have_attribute("aria-pressed", "false")
    expect(slider).to_be_disabled()
    expect(pace).to_contain_text("Uncontrolled: it plays at its own pace")
    expect(figure.locator(".note")).to_have_attribute("aria-live", "off")
    seen = [start]
    for _ in range(3):
        page.clock.run_for(1900)
        seen.append(slider.input_value())
    assert len(set(seen)) == 4, seen  # a new step each time: it plays by itself
    figure.get_by_role("button", name="Show the hidden tree").click()  # another button does not stop it
    page.clock.run_for(1900)
    assert slider.input_value() != seen[-1]
    hand.click()
    expect(hand).to_have_attribute("aria-pressed", "true")
    expect(slider).to_be_enabled()
    expect(pace).to_contain_text("Human-controlled")
    held = slider.input_value()
    page.clock.run_for(8000)
    assert slider.input_value() == held  # the slider is the reader's again, and stays where it stood
    slider.fill("0")
    expect(figure.locator(".note")).to_contain_text("One group: all 100 animals")
    page.close()


def test_a_popup_explains_one_marker_and_a_legend_button_picks_its_animals(browser):
    page, figure = similar_animals(browser, "labels")
    expect(figure.locator(".tag")).to_contain_text("duck")
    expect(figure.locator(".tag")).to_contain_text("flies, and lives in water")
    shape = page.locator("[data-cue='shape']")
    shape.scroll_into_view_if_needed()
    shape.get_by_role("button", name="birds").click()
    expect(shape.locator(".note")).to_have_text("20 of the 100 animals are birds.")
    expect(shape.locator(".markers > g:not(.dim)")).to_have_count(20)
    page.close()


def test_the_popup_of_labels_names_the_three_animals_most_like_one(browser):
    """The owner saw on 28 December 2026 that a label which only names an item shows no similarity: the popup of the
    way "labels" also names the three animals most like its own, with the traits they share. Most thirds are tied,
    so it counts those that are as close and not named. The popup is taller for it, and a phone's map is small:
    it stays off its own marker and inside the figure's width, and where it fits neither above nor below its marker
    it takes the side on which it leaves the map least."""
    page, figure = similar_animals(browser, "labels")
    tag = figure.locator(".tag")
    expect(tag.locator(".kin")).to_have_text(
        "Most like it: gull, lark, pheasant and 5 more (15 of 16 traits)."
    )  # the duck
    names = page.evaluate(
        "fetch('animals.json').then((reply) => reply.json()).then((data) => data.animals.map((a) => a[0]))"
    )
    expected = {
        "dolphin": "Most like it: porpoise (16 of 16 traits); seal and sealion (14).",
        "scorpion": "Most like it: pitviper (12 of 16 traits); clam, flea and 9 more (11).",  # the outlier, in numbers
        "pitviper": "Most like it: slowworm (15 of 16 traits); tuatara (14); venomous frog and 2 more (13).",
    }
    box, chart = figure.bounding_box(), figure.locator(".zoo").bounding_box()
    for k, name in enumerate(names):
        mark = figure.locator(".markers > g").nth(k).bounding_box()
        x, y = mark["x"] + mark["width"] / 2, mark["y"] + mark["height"] / 2
        page.mouse.click(x, y)
        expect(tag.locator("b")).to_have_text(name)
        if name in expected:
            expect(tag.locator(".kin")).to_have_text(expected[name])
        popup = tag.bounding_box()
        assert box["x"] <= popup["x"] and popup["x"] + popup["width"] <= box["x"] + box["width"], name
        over = max(chart["y"] - popup["y"], popup["y"] + popup["height"] - chart["y"] - chart["height"])
        assert over <= max(0, popup["height"] + 14 - chart["height"] / 2) + 2, (
            name
        )  # the lesser side, 14 px off its marker
        assert not (popup["x"] < x < popup["x"] + popup["width"] and popup["y"] < y < popup["y"] + popup["height"]), (
            name
        )
        # The owner's iPad (29 December 2026): the text ran out of the popup and widened the page. Safari sized the text
        # by a percentage of a popup that sizes itself, so the popup has one set width.
        words = tag.locator(".kin").bounding_box()
        assert popup["x"] <= words["x"] and words["x"] + words["width"] <= popup["x"] + popup["width"], name
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    gray = "(tag) => [getComputedStyle(tag).backgroundColor, getComputedStyle(tag.closest('.demo')).backgroundColor]"
    popup_color, figure_color = tag.evaluate(gray)
    assert popup_color != figure_color and "/" not in popup_color  # solid, and apart from the figure's background
    # The other ways keep their short popup: there it is a legend for one marker.
    shape = page.locator("[data-cue='shape']")
    shape.scroll_into_view_if_needed()
    shape.locator(".markers > g").first.click()
    expect(shape.locator(".tag b")).to_be_visible()
    expect(shape.locator(".tag .kin")).to_have_count(0)
    page.close()


def test_the_two_maps_are_named_with_their_methods(browser):
    """The 2D map is t-SNE and the 3D map is PCA, so a press changes the method as well as the number of dimensions.
    The owner asked on 28 December 2026 for the buttons to say so."""
    page, figure = similar_animals(browser, "proximity")
    expect(figure.get_by_role("button", name="2D (t-SNE)", exact=True)).to_be_visible()
    expect(figure.get_by_role("button", name="3D (PCA)", exact=True)).to_be_visible()
    page.close()


def test_a_markers_shape_gives_the_kind_of_animal_as_its_color_does(browser):
    """The owner saw on 26 December 2026 that the number of legs is a count, and a shape shows no order: the shape
    now gives the kind of animal. So five shapes, each on the animals of one color, and a popup that says it once."""
    page, figure = similar_animals(browser, "labels")
    pairs = figure.evaluate("""(figure) => [...figure.querySelectorAll('.markers > g')]
        .map((g) => g.getAttribute('class').match(/k\\d/)[0] + ' ' + g.querySelector('.body').getAttribute('d'))""")
    assert len(set(pairs)) == 5  # one shape for each kind, and no shape on two kinds
    assert len({pair.split(" ", 1)[1] for pair in pairs}) == 5
    expect(figure.locator(".tag span")).to_have_text(["bird", "flies, and lives in water"])  # the duck: its kind, once
    page.close()
    chromium, base = browser
    page = chromium.new_page(
        viewport={"width": 320, "height": 800}
    )  # the narrowest phone: the longest note has 4 lines
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    shape = page.locator("[data-cue='shape']")
    shape.scroll_into_view_if_needed()
    expect(shape).to_have_attribute("data-ready", "")
    expect(shape.get_by_role("button")).to_have_text(
        ["mammals", "birds", "fish", "reptiles and amphibians", "without a backbone"]
    )
    before = shape.bounding_box()["height"]
    shape.get_by_role("button", name="reptiles and amphibians").click()
    expect(shape.locator(".note")).to_contain_text("The reptiles and amphibians: frog, venomous frog, newt")
    expect(shape.locator(".markers > g:not(.dim)")).to_have_count(9)
    assert shape.bounding_box()["height"] == before  # the longest note had its room from the start
    page.close()


def test_a_figure_keeps_its_height_as_its_note_changes(browser):
    """A figure that grows and shrinks while it plays moves the whole page under the reader: Safari keeps no
    place for them. So a note has room for whole lines, and the tallest note so far keeps its room."""
    page, figure = similar_animals(browser, "boundaries")
    for at, width in enumerate((375, 768, 1180)):
        page.set_viewport_size({"width": width, "height": 800})
        figure.scroll_into_view_if_needed()
        heights = []
        for zoom in ("50", "0", "100", "50"):  # the shortest note first, then the two long ones, and back
            figure.get_by_label("Zoom in").fill(zoom)
            heights.append(figure.bounding_box()["height"])
        figure.get_by_label("Run", exact=True).fill(str(at + 1))  # one rerun, and its own note
        expect(figure.locator(".note")).to_contain_text(f"Run {at + 1} of 500")
        heights.append(figure.bounding_box()["height"])
        assert len(set(heights)) == 1, (width, heights)
    page.close()


# How often the kind changes from one row of the heatmap to the next: read from the strip along its left side.
KIND_CHANGES = """(figure) => {
  const canvas = figure.querySelector("canvas"), cell = canvas.width / 105, ctx = canvas.getContext("2d");
  const read = (row) => ctx.getImageData(Math.round(2 * cell), Math.round((5.5 + row) * cell), 1, 1).data.join();
  const colors = [...Array(100).keys()].map(read);
  return colors.filter((color, row) => row && color !== colors[row - 1]).length;
}"""


def test_the_heatmap_tells_another_story_in_each_order_and_names_a_tapped_pair(browser):
    """The owner asked for the heatmap as a way of its own, in more than one order (27 December 2026): "A heatmap
    should not just be one default reordering if it can tell a different story with another re ordering"."""
    page, figure = similar_animals(browser, "heatmap")
    canvas, note, tag = figure.locator("canvas"), figure.locator(".note"), figure.locator(".tag")
    buttons = figure.locator(".controls button")
    page.wait_for_function("() => document.querySelector('[data-cue=heatmap] canvas').width > 300")
    box = canvas.bounding_box()
    assert abs(box["width"] - box["height"]) < 1 and 280 < box["width"] <= 375  # a square that fills the phone
    assert buttons.all_inner_texts() == ["Name", "Kind", "Clustered", "Typical", "From the dolphin"]
    expect(buttons.nth(2)).to_have_attribute("aria-pressed", "true")  # standing still: the order that the tree gives
    clustered = figure.evaluate(KIND_CHANGES)
    heights = [figure.bounding_box()["height"]]
    orders = {"Typical": "tuatara", "From the dolphin": "As the dolphin sees it", "Name": "says little"}
    for word, text in orders.items():
        figure.get_by_role("button", name=word).click()
        expect(note).to_contain_text(text)
        heights.append(figure.bounding_box()["height"])
    by_name = figure.evaluate(KIND_CHANGES)
    figure.get_by_role("button", name="Kind").click()
    expect(note).to_contain_text("each kind is a block")
    heights.append(figure.bounding_box()["height"])
    assert len(set(heights)) == 1, heights  # the figure keeps its height from one order to the next
    assert figure.evaluate(KIND_CHANGES) == 4 < clustered < by_name  # five kinds, each in one piece
    # By kind and then by name, the aardvark is the first row, and the chicken, the first bird, is column 40.
    cell = box["width"] / 105
    canvas.click(position={"x": (5 + 40.5) * cell, "y": (5 + 0.5) * cell})
    expect(tag).to_contain_text("aardvark and chicken")
    expect(tag).to_contain_text("5 of the 16 traits match")
    popup = tag.bounding_box()
    assert box["x"] - 1 <= popup["x"] and popup["x"] + popup["width"] <= box["x"] + box["width"] + 1  # in the figure
    expect(buttons.last).to_have_text("From the aardvark")
    buttons.last.click()
    expect(note).to_contain_text("As the aardvark sees it")
    canvas.click(position={"x": 2 * cell, "y": 50 * cell})  # the strip of kinds is no cell: the popup goes
    expect(tag).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_the_reader_chooses_the_traits_that_count_and_the_heatmap_follows(browser):
    """What is alike depends on what is compared: with fewer traits, animals of different kinds become the same."""
    page, figure = similar_animals(browser, "heatmap")
    canvas, note, traits = figure.locator("canvas"), figure.locator(".note"), figure.locator(".traits")
    page.wait_for_function("() => document.querySelector('[data-cue=heatmap] canvas').width > 300")
    ticks, summary = traits.locator("input[type=checkbox]"), traits.locator("summary")
    expect(summary).to_have_text("Traits that count: all 16")
    whole = figure.evaluate(KIND_CHANGES)  # clustered on all 16: the tree of the data script
    expect(ticks).to_have_count(16)
    expect(ticks.first).to_be_visible()  # open from the start, so that the reader finds them (28 December 2026)
    kept = ["flying", "living in water", "hunting", "venomous", "domestic", "size"]
    for box in ticks.all():
        if box.locator("xpath=..").inner_text() not in kept:
            box.uncheck()
    expect(summary).to_have_text("Traits that count: 6 of the 16")
    # The same count from the data: the different combinations of these six traits, and how many of them mix kinds.
    data = json.loads((build.ROOT / "content/posts/how-to-visualize-similarity/animals.json").read_text())
    columns = [data["traits"].index(t) for t in ("airborne", "aquatic", "predator", "venomous", "domestic", "catsize")]
    kinds = {}
    for _name, values, kind, *_rest in data["animals"]:
        kinds.setdefault("".join(values[k] for k in columns), set()).add(kind)
    mixed = sum(len(found) > 1 for found in kinds.values())
    assert len(kinds) < 58 and mixed > 0  # all 16 traits tell 58 animals apart, and mix no kinds
    expect(note).to_contain_text("Clustered on the 6 chosen traits alone")
    expect(note).to_contain_text(f"only {len(kinds)} different combinations, and {mixed} of those hold")
    assert figure.locator(".bar").inner_text().split() == ["2", "or", "fewer", "all", "6", "match"]
    assert figure.evaluate(KIND_CHANGES) > whole  # the kinds no longer lie in blocks
    box = canvas.bounding_box()
    canvas.click(position={"x": box["width"] * 0.62, "y": box["height"] * 0.3})
    expect(figure.locator(".tag")).to_contain_text("of the 6 chosen traits match")
    figure.get_by_role("button", name="Kind").click()
    expect(note).to_contain_text("compared on the 6 chosen traits")
    figure.get_by_role("button", name="Clustered").click()

    for box in ticks.all()[:-1]:
        box.uncheck()
    last = ticks.last
    last.click()  # one trait has to count: the last one stays
    expect(last).to_be_checked()
    expect(summary).to_have_text("Traits that count: 1 of the 16")
    assert figure.locator(".bar").inner_text().split() == ["differs", "matches"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    traits.get_by_role("button", name="All 16").click()
    expect(summary).to_have_text("Traits that count: all 16")
    expect(note).to_contain_text("a tree built from the 16 traits alone")
    assert figure.evaluate(KIND_CHANGES) == whole
    page.close()


def test_a_drag_on_the_heatmap_reads_pair_after_pair_with_a_finger_or_a_mouse(browser):
    """The owner asked for it on 27 December 2026: "Tap and drag or click and drag on the heatmap should dynamically
    update the intersection." A finger that only passes still scrolls the page; once a pair is shown, every drag of
    a finger is the square's, and the note says where to scroll."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='heatmap']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    canvas, tag, note = figure.locator("canvas"), figure.locator(".tag"), figure.locator(".note")
    last = figure.locator(".controls button").last
    page.wait_for_function("() => document.querySelector('[data-cue=heatmap] canvas').width > 300")
    figure.get_by_role("button", name="Kind").tap()  # by kind and then by name: the aardvark is row 0
    data = json.loads((build.ROOT / "content/posts/how-to-visualize-similarity/animals.json").read_text())
    names = [animal[0] for animal in sorted(data["animals"], key=lambda animal: (animal[2], animal[0]))]
    assert names[0] == "aardvark" and names[40] == "chicken"
    tall = figure.bounding_box()["height"]

    def at(row, col):  # the middle of a cell, on the screen as it is now
        page.evaluate("(c) => c.scrollIntoView({ block: 'center' })", canvas.element_handle())
        box = canvas.bounding_box()
        cell = box["width"] / 105
        return box["x"] + (5 + col + 0.5) * cell, box["y"] + (5 + row + 0.5) * cell, cell

    def scrolled():
        return page.evaluate("scrollY")

    *start, cell = at(50, 40)
    before = scrolled()
    finger_drag(page, start, (0, -150))  # no pair is shown: a thumb that swipes up over the square scrolls the page
    assert scrolled() > before + 100
    expect(tag).to_be_hidden()

    *start, cell = at(0, 40)
    before = scrolled()
    finger_drag(page, start, (30 * cell, 0))  # sideways: it reads along the aardvark's row, to column 70
    expect(tag).to_contain_text(f"aardvark and {names[70]}")
    assert scrolled() == before
    expect(last).to_have_text("From the aardvark")
    expect(note).to_contain_text("To scroll the page, swipe outside the square.")

    *start, cell = at(0, 70)
    before = scrolled()
    finger_drag(page, start, (0, 30 * cell))  # a pair is shown: now a drag straight down reads down the column
    expect(tag).to_contain_text(f"{names[30]} and {names[70]}")
    assert scrolled() == before
    expect(last).to_have_text(f"From the {names[30]}")  # as after a tap, once the drag has ended
    finger_drag(page, start, (0, -20 * cell))  # past the square's edge it keeps the nearest cell: the first row
    expect(tag).to_contain_text(f"aardvark and {names[70]}")

    *start, cell = at(10, 10)  # a mouse: press, drag and let go
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + 50 * cell, start[1] + 20 * cell, steps=8)
    expect(tag).to_contain_text(f"{names[30]} and {names[60]}")
    expect(last).to_have_text("From the aardvark")  # the rows wait until the drag ends
    page.mouse.up()
    expect(last).to_have_text(f"From the {names[30]}")

    box = canvas.bounding_box()
    page.touchscreen.tap(box["x"] + 2 * cell, box["y"] + 50 * cell)  # beside the cells: the square lets go
    expect(tag).to_be_hidden()
    expect(note).not_to_contain_text("swipe outside the square")
    assert figure.bounding_box()["height"] == pytest.approx(tall, abs=0.5)  # the longer note had its room
    *start, cell = at(50, 40)
    before = scrolled()
    finger_drag(page, start, (0, -150))
    assert scrolled() > before + 100  # and a swipe on it scrolls the page again
    page.close()


def test_the_rows_of_the_heatmap_slide_to_a_new_order_and_it_plays_until_the_reader_joins(browser):
    """As in the matrix of Les Misérables that the owner named: a change of order is a move that the eye can follow,
    not a jump. The owner asked for it a fifth slower than the first trial: 2.16 s from the first row to the last."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.clock.install()  # the page's clock, so that the test says how much time has passed
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='heatmap']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    pressed = figure.locator(".controls button[aria-pressed=true]")
    expect(pressed).to_have_text("Name")  # with motion on, it starts with the order that says nothing
    by_name = figure.evaluate(KIND_CHANGES)
    page.clock.run_for(5100)
    expect(pressed).to_have_text("Kind")  # its own play has gone to the next order
    page.clock.run_for(1000)
    assert figure.evaluate(KIND_CHANGES) > 4  # half-way through the move, the rows are still on their way
    page.clock.run_for(1300)
    assert figure.evaluate(KIND_CHANGES) == 4 < by_name  # 2.3 s after the press they have arrived
    figure.get_by_role("button", name="Clustered").click()  # the reader joins
    page.clock.run_for(12_000)
    expect(pressed).to_have_text("Clustered")  # and the figure stays with the reader's order
    page.close()


def test_the_map_shows_60_other_runs_when_the_reader_asks_and_says_why_they_differ(browser):
    """The owner asked to show the variance of other t-SNE runs, as the borders show theirs, and for the note to
    explain why there is more than one solution (27 December 2026). The file of runs is fetched only on the press:
    many readers have a slow connection."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800}, has_touch=True)
    page.add_init_script(STILL)
    fetched = []
    page.on("request", lambda request: fetched.append(request.url.rsplit("/", 1)[-1]))
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='proximity']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    dots, note = figure.locator(".others circle"), figure.locator(".note")
    assert "animals.json" in fetched and "runs.json" not in fetched
    before = figure.evaluate(PLACES)
    figure.get_by_role("button", name="Other runs").tap()
    expect(dots).to_have_count(6000)  # 100 animals in 60 runs
    assert fetched.count("runs.json") == 1
    assert figure.evaluate(PLACES) == before  # under the same map as 2D
    expect(note).to_contain_text("Why more than one map? t-SNE starts with the animals in random places")
    expect(note).to_contain_text("of the 60 split no group")
    shown = "(figure) => [...figure.querySelectorAll('.others circle')].filter((c) => c.getClientRects().length).length"
    marker = figure.locator(".markers > g").first
    marker.tap()
    expect(note).to_contain_text("The aardvark in 60 other runs")
    expect(note).to_contain_text("% of the map's width from its place here")
    assert figure.evaluate(shown) == 60  # only its own dots
    expect(figure.locator(".markers > g.dim")).to_have_count(99)
    box = figure.locator(".zoo > svg").bounding_box()
    page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.47)  # between the clusters
    expect(note).to_contain_text("Why more than one map?")
    assert figure.evaluate(shown) == 6000
    figure.get_by_role("button", name="2D").tap()
    expect(dots).to_have_count(0)
    figure.get_by_role("button", name="Other runs").tap()
    expect(dots).to_have_count(6000)
    assert fetched.count("runs.json") == 1  # kept from the first press
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_the_other_runs_arrive_one_at_a_time_and_a_tap_ends_their_play(browser):
    """The first five runs are each shown as a whole map, and leave a faint dot for every animal. The other 55 only
    add their dots. So the reader sees that a run is another map, before the dots pile up (27 December 2026)."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.clock.install()  # the page's clock, so that the test says how much time has passed
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='proximity']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    note, arrived = figure.locator(".note"), figure.locator(".others circle:not(.later)")
    figure.get_by_role("button", name="2D").click()
    home = figure.evaluate(PLACES)
    figure.get_by_role("button", name="Other runs").click()
    expect(figure.locator(".others circle")).to_have_count(6000)
    expect(note).to_contain_text("Run 1 of 60")
    tall = figure.bounding_box()["height"]  # from the press on: its longest note has its room before the runs come
    expect(arrived).to_have_count(0)
    assert figure.evaluate(PLACES) != home  # the markers stand where the first run put them
    page.clock.run_for(1600)
    expect(arrived).to_have_count(100)  # the first run left its dots
    expect(note).to_contain_text("Run 2 of 60")
    page.clock.run_for(4 * 1600)
    expect(arrived).to_have_count(500)
    expect(note).to_contain_text("Back to the map of this article. Runs 6 to 60 add their dots.")
    assert figure.evaluate(PLACES) == home
    page.clock.run_for(1000 + 30 * 70)
    assert 2500 < arrived.count() < 6000  # the later runs come quickly, and still one after another
    page.clock.run_for(40 * 70)
    expect(arrived).to_have_count(6000)
    expect(note).to_contain_text("Why more than one map?")
    assert figure.bounding_box()["height"] == tall  # the figure keeps its height while the runs arrive

    figure.get_by_role("button", name="2D").click()
    figure.get_by_role("button", name="Other runs").click()
    page.clock.run_for(1600)
    expect(arrived).to_have_count(100)
    box = figure.locator(".zoo > svg").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.47)  # between the clusters
    expect(arrived).to_have_count(6000)  # a tap ends the play: every run at once, under the map of the article
    assert figure.evaluate(PLACES) == home
    page.close()


def test_the_lines_name_the_outlier_that_no_line_reaches(browser):
    """The article's opening asks about outliers. At 13 matching traits every animal has a line but one."""
    page, figure = similar_animals(browser, "lines")
    figure.locator("input").fill("3")
    expect(figure.locator(".note")).to_contain_text(
        "at least 13 of the 16 traits. Only the scorpion has no line yet: an outlier."
    )
    figure.locator("input").fill("4")
    expect(figure.locator(".note")).not_to_contain_text("outlier")
    page.close()


def test_the_tree_of_the_animation_is_tall_enough_to_tell_its_merges_apart(browser):
    """The owner asked for more vertical stretch on 27 December 2026: the tree was a quarter as tall as wide."""
    page, figure = similar_animals(browser, "animation")
    tree = figure.locator("svg.tree")
    if tree.is_hidden():
        figure.get_by_role("button", name="Show the hidden tree").click()
    expect(tree).to_be_visible()
    box = tree.bounding_box()
    assert box["height"] > 0.4 * box["width"]
    for depth in ("0", "12"):  # the line of the cut stays in the picture: above the top of the tree, and at its foot
        figure.locator("input").fill(depth)
        cut = figure.locator(".tree .cut").bounding_box()
        assert box["y"] <= cut["y"] <= box["y"] + box["height"], depth
    page.close()


def test_a_border_is_thicker_and_darker_the_more_of_500_runs_drew_it(browser):
    """One run draws its groups as facts. The owner asked for hundreds of runs, with their uncertainty in the
    picture, and for lines that are both thicker and darker the more reliable the border is (27 December 2026).
    The reader sees both pictures, and the uncertain one first."""
    page, figure = similar_animals(browser, "boundaries")
    many, one = figure.get_by_role("button", name="500 runs"), figure.get_by_role("button", name="One run")
    expect(many).to_have_attribute("aria-pressed", "true")
    expect(one).to_have_attribute("aria-pressed", "false")
    expect(figure.locator(".doubt")).to_be_visible()
    expect(figure.locator(".border")).to_be_hidden()
    drawn = figure.locator(".doubt path").evaluate_all(
        "(paths) => paths.map((p) => [+getComputedStyle(p).strokeOpacity, parseFloat(getComputedStyle(p).strokeWidth)])"
    )
    dark, thick = [d for d, _ in drawn], [t for _, t in drawn]
    assert len(drawn) > 10 and dark == sorted(dark) and thick == sorted(thick)  # the paths come weakest first
    assert min(dark) < 0.1 and max(dark) == 1 and min(thick) < 1 and max(thick) > 3
    assert len(set(dark)) == len(set(thick)) == len(drawn)  # each step of 5% is both darker and thicker
    expect(figure.locator(".note")).to_contain_text("the more of the runs drew a border, the thicker and darker it is")
    expect(figure.locator(".note")).to_contain_text("are one country in 50% of them")
    figure.get_by_label("Zoom in").fill("100")
    expect(figure.locator(".note")).to_contain_text(
        "the seal lands with the swimmers in 28%, and with the hunting mammals instead in 56%"
    )
    one.click()  # the one published run: every border as a fact, and the zoom stays where it was
    expect(one).to_have_attribute("aria-pressed", "true")
    expect(figure.get_by_label("Zoom in")).to_have_value("100")
    expect(figure.locator(".note")).to_contain_text("in two countries")
    figure.get_by_label("Zoom in").fill("0")
    expect(figure.locator(".border")).to_be_visible()
    expect(figure.locator(".doubt")).to_be_hidden()
    expect(figure.locator(".note")).to_contain_text("Seven countries")
    page.close()


# The most borders of earlier runs that were on the map at one time, counted as they are added: they are gone again
# within two seconds, so a count taken afterwards would depend on how busy the computer is.
MOST_FADING = """(figure) => {
  const trail = figure.querySelector(".trail");
  window.mostFading = 0;
  new MutationObserver(() => { window.mostFading = Math.max(window.mostFading, trail.children.length); })
    .observe(trail, { childList: true });
}"""


def test_a_slider_steps_through_the_500_runs_and_the_borders_before_fade_out(browser):
    """The owner asked for a slider that shows the alternative runs one after another, with the earlier borders
    fading out, so that a fast drag shows several of them, and for a line that tells the reader to drag slower and
    faster (28 December 2026). The runs are fetched when the reader first moves that slider: many readers have a
    slow connection."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    fetched = []
    page.on("request", lambda request: fetched.append(request.url.rsplit("/", 1)[-1]))
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='boundaries']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    page.evaluate("() => document.fonts.ready.then(() => true)")
    run, note, border = figure.get_by_label("Run", exact=True), figure.locator(".note"), figure.locator(".border")
    one, many = figure.get_by_role("button", name="One run"), figure.get_by_role("button", name="500 runs")
    # In the style of the owner's line for the shading (29 December 2026); a tap does nothing here.
    expect(figure.locator(".controls .pace")).to_have_text(
        "Drag the Run slider slowly, then fast, to see the uncertainty of each border."
    )
    expect(run).to_have_attribute("data-hint", "Steps through the 500 runs, one at a time.")
    assert "borders.json" not in fetched
    tall, published = figure.bounding_box()["height"], border.get_attribute("d")
    figure.evaluate(MOST_FADING)

    figure.get_by_label("Zoom in").fill("60")
    run.fill("7")  # one rerun: its own borders, drawn as one run draws them, seen from far
    expect(note).to_contain_text("Run 7 of 500 found 5 groups")
    expect(one).to_have_attribute("aria-pressed", "true")
    expect(many).to_have_attribute("aria-pressed", "false")
    expect(border).to_be_visible()
    expect(figure.locator(".doubt")).to_be_hidden()
    expect(figure.get_by_label("Zoom in")).to_have_value("0")
    seventh = border.get_attribute("d")
    assert seventh != published and 20 < seventh.count("M") < 120
    assert fetched.count("borders.json") == 1

    for k in range(8, 20):  # a fast drag: twelve runs, one after another
        run.fill(str(k))
    expect(note).to_contain_text("Run 19 of 500")
    page.wait_for_function("() => window.mostFading >= 10")  # the borders of the runs before, all fading at once
    expect(figure.locator(".trail path")).to_have_count(0)  # and then gone
    assert fetched.count("borders.json") == 1  # fetched once
    assert figure.bounding_box()["height"] == tall  # the page under the figure stays where it is

    figure.get_by_label("Zoom in").fill(
        "100"
    )  # close by, the note says nothing of this run that only holds for another
    expect(note).to_have_text("From close by, the names say enough. Zoom out for the borders of run 19.")
    many.click()  # all the runs in one picture again
    expect(figure.locator(".doubt")).to_be_visible()
    expect(border).to_be_hidden()
    one.click()  # the one run is the run of the slider, and the zoom stays where it was
    expect(note).to_contain_text("Zoom out for the borders of run 19.")
    figure.get_by_label("Zoom in").fill("0")
    expect(note).to_contain_text("Run 19 of 500")
    run.fill("0")  # the run of this article
    expect(note).to_contain_text("Seven countries")
    assert border.get_attribute("d") == published
    page.close()


def test_the_runs_that_could_not_be_fetched_are_asked_for_again(browser):
    """A slow connection drops a file now and then. The figure says so, keeps its borders, and the next move of the
    slider asks again."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.route("**/borders.json", lambda route: route.abort())
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='boundaries']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    run, note = figure.get_by_label("Run", exact=True), figure.locator(".note")
    run.fill("3")
    expect(note).to_have_text("The runs could not be fetched. Move the slider to try again.")
    expect(figure.locator(".doubt")).to_be_visible()  # the picture of the 500 runs is still there
    page.unroute("**/borders.json")
    run.fill("4")
    expect(note).to_contain_text("Run 4 of 500")
    page.close()


def test_the_shading_is_paler_where_500_runs_agree_less_and_a_tap_gives_the_numbers(browser):
    """A cloud is as strong as the fraction of the reruns that kept the animal in its group. An animal that often
    lands in another group has a second cloud, in that group's color."""
    page, figure = similar_animals(browser, "shading")
    expect(figure.locator(".note")).to_contain_text("The paler a cloud")
    # After a review (29 December 2026): seven is this run's number, not the result, and the seven colors have a key.
    expect(figure.locator(".note")).to_contain_text("Seven groups in this run")
    expect(figure.locator(".note")).to_contain_text("most of 500 more runs found 5, 6 or 7.")
    key = figure.locator(".keys span")
    expect(key).to_have_text(
        ["Birds", "Peaceful mammals", "Hunting mammals", "Swimmers", "Insects", "Frogs and snakes", "Shellfish"]
    )
    tints = key.locator(".tint").evaluate_all("(tints) => tints.map((tint) => getComputedStyle(tint).backgroundColor)")
    assert len(set(tints)) == 7
    strength = "(clouds) => clouds.map((cloud) => +getComputedStyle(cloud).opacity)"
    own = figure.locator(".shade circle:not(.also)").evaluate_all(strength)
    assert len(own) == 100 and min(own) < 0.4 and max(own) > 0.9
    seal = page.evaluate(SCALES.replace("data.scales", "data.animals.findIndex((animal) => animal[0] === 'seal')"))
    assert own[seal] == 0.28
    second = figure.locator(".shade circle.also")
    assert 0 < second.count() < 15  # only the animals that change sides, or the seven tints run into each other
    assert sorted(second.evaluate_all(strength))[-1] == 0.56  # the seal, with the hunting mammals
    figure.locator(".markers > g").nth(seal).click(force=True)
    expect(figure.locator(".note")).to_contain_text("Swimmers")
    expect(figure.locator(".note")).to_contain_text(
        "Over 500 runs the seal lands with them in 28%, and with the hunting mammals instead in 56%"
    )
    lit = figure.locator(".shade circle:not(.dim)").evaluate_all("(clouds) => clouds.map((c) => c.dataset.group)")
    assert set(lit) == {"3"}  # the swimmers, and the second cloud of an animal that often lands with them
    assert len(lit) > figure.locator(".shade circle:not(.also)[data-group='3']").count()
    page.close()


# The most clouds of earlier runs that were fading at one time, counted as they are added (as MOST_FADING).
MOST_CLOUDS_FADING = """(figure) => {
  const shade = figure.querySelector(".shade");
  window.mostClouds = 0;
  const count = () => { window.mostClouds = Math.max(window.mostClouds, shade.querySelectorAll(".past").length); };
  new MutationObserver(count).observe(shade, { childList: true });
}"""


def test_the_shading_steps_through_the_500_runs_and_the_colors_before_fade_out(browser):
    """The owner asked for the slider of the borders in the shading too (29 December 2026). One run draws every
    cloud at full strength, in the color of the group that its animal is with in that run; the cloud it had in the
    run before fades out. A tapped animal is followed from run to run. The runs are fetched on the first move."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    fetched = []
    page.on("request", lambda request: fetched.append(request.url.rsplit("/", 1)[-1]))
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='shading']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    page.evaluate("() => document.fonts.ready.then(() => true)")
    run, note, clouds = figure.get_by_label("Run", exact=True), figure.locator(".note"), figure.locator(".shade circle")
    one, many = figure.get_by_role("button", name="One run"), figure.get_by_role("button", name="500 runs")
    expect(many).to_have_attribute("aria-pressed", "true")
    expect(figure.locator(".controls .pace")).to_have_text(  # the owner's words, 29 December 2026
        "Drag the Run slider slowly, then fast, to see the uncertainty of each group. Also tap an animal first, "
        "then repeat the drag to see the stability of the grouping for that one item."
    )
    assert "groups.json" not in fetched and "borders.json" not in fetched
    tall = figure.bounding_box()["height"]
    figure.evaluate(MOST_CLOUDS_FADING)
    seal = page.evaluate(SCALES.replace("data.scales", "data.animals.findIndex((animal) => animal[0] === 'seal')"))
    # The strength that a cloud is given: its opacity takes 0.4 s to arrive there.
    drawn = "(all) => all.slice(0, 100).map((c) => [c.dataset.group, +c.style.getPropertyValue('--sure')])"

    run.fill("2")  # one rerun: each animal with one group, as a fact
    expect(note).to_contain_text("Run 2 of 500: 14 of the 100 animals are with another group")
    expect(one).to_have_attribute("aria-pressed", "true")
    second = clouds.evaluate_all(drawn)
    assert {strength for _, strength in second} == {1}  # no cloud is paler than another
    assert len({group for group, _ in second}) > 5 and second[seal][0] == "2"  # the seal: with the hunting mammals
    expect(figure.locator(".shade .also").first).to_be_hidden()  # no second clouds: an animal is in one group
    assert fetched.count("groups.json") == 1 and "borders.json" not in fetched

    for k in range(3, 15):  # a fast drag
        run.fill(str(k))
    expect(note).to_contain_text("Run 14 of 500")
    page.wait_for_function("() => window.mostClouds >= 20")  # the colors of the runs before, fading at one time
    expect(figure.locator(".shade .past")).to_have_count(0)  # and then gone
    assert fetched.count("groups.json") == 1
    assert figure.bounding_box()["height"] == tall

    figure.locator(".markers > g").nth(seal).click(force=True)  # follow one animal from run to run
    expect(note).to_contain_text("In run 14 the seal is with a new group; in this article's run, with the swimmers.")
    alone = "(clouds) => clouds.map((c) => c.dataset.group)"
    assert set(figure.locator(".shade circle:not(.dim)").evaluate_all(alone)) == {"new"}  # gray: not a published group
    run.fill("2")
    expect(note).to_contain_text(
        "In run 2 the seal is with the hunting mammals; in this article's run, with the swimmers."
    )
    expect(note).to_contain_text("Over 500 runs the seal lands with them in 28%")
    lit = figure.locator(".shade circle:not(.dim)").evaluate_all(alone)
    assert set(lit) == {"2"} and len(lit) > 15  # the group that the seal is with in this run, alone
    expect(figure.locator(".shade .past")).to_have_count(0)  # nothing fades over the one group
    run.fill("5")
    expect(note).to_contain_text("In run 5 the seal is with the swimmers, as in this article's run.")

    many.click()  # the picture of all the runs again: pale where they agree less, with the second clouds
    expect(note).to_contain_text("The paler a cloud")
    assert clouds.evaluate_all(drawn)[seal] == ["3", 0.28]
    expect(figure.locator(".shade .also").first).to_be_visible()
    run.fill("0")  # the run of this article, as one run draws it
    expect(note).to_contain_text("This article's run: seven groups, each drawn as a fact.")
    assert clouds.evaluate_all(drawn)[seal] == ["3", 1]
    page.close()


def test_the_background_shading_is_soft_clouds_that_every_browser_draws(browser):
    """Safari leaves out a CSS blur on a part of an SVG, and showed a hundred hard circles. Each cloud is a
    gradient in its group's color that fades to nothing, with no filter."""
    page, figure = similar_animals(browser, "shading")
    shade = figure.locator(".shade")
    assert shade.evaluate("(shade) => getComputedStyle(shade).filter") == "none"
    expect(shade.locator("circle:not(.also)")).to_have_count(100)
    clouds = shade.evaluate("""(shade) => [...shade.querySelectorAll('circle')].map((circle) => {
        const stops = [...shade.querySelector(circle.getAttribute('fill').slice(4, -1)).querySelectorAll('stop')];
        const strength = (stop) => +stop.getAttribute('stop-opacity');
        return [getComputedStyle(stops[0]).stopColor, strength(stops[0]), strength(stops.at(-1))];
    })""")
    assert len({color for color, _, _ in clouds}) == 7  # one color for each group
    assert all(middle > 0.3 and rim == 0 for _, middle, rim in clouds)
    figure.locator(".markers > g").first.click(force=True)  # a tap on a group dims the six others
    expect(figure.locator(".note")).not_to_contain_text("Seven groups")
    assert 0 < shade.locator("circle.dim").count() < 100
    page.close()


PLACES = "(figure) => [...figure.querySelectorAll('.markers > g')].map((g) => g.style.transform).sort().join()"


def test_the_map_of_animals_turns_in_three_dimensions_and_goes_back_to_two(browser):
    page, figure = similar_animals(browser, "proximity")  # with motion stopped, so only the reader turns it
    axis = figure.get_by_text("PC1 [35%]")
    expect(axis).to_be_hidden()
    flat = figure.evaluate(PLACES)
    figure.get_by_role("button", name="3D").click()
    expect(axis).to_be_visible()
    front = figure.evaluate(PLACES)
    page.wait_for_timeout(300)
    assert figure.evaluate(PLACES) == front != flat
    box = figure.locator(".zoo > svg").bounding_box()
    page.mouse.move(box["x"] + 100, box["y"] + 100)
    page.mouse.down()
    page.mouse.move(box["x"] + 200, box["y"] + 100, steps=5)
    page.mouse.up()
    side = figure.evaluate(PLACES)
    assert side != front
    figure.locator(".zoo > svg").press("ArrowLeft")
    assert figure.evaluate(PLACES) != side
    figure.get_by_role("button", name="2D").click()
    expect(axis).to_be_hidden()
    assert figure.evaluate(PLACES) == flat
    page.close()


def finger_drag(page, start, *legs, steps=15):
    """A drag with one finger, leg after leg, through the browser's own handling of touch: it may scroll the page."""
    touch = page.context.new_cdp_session(page)
    x, y = start
    touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for dx, dy in legs:
        for _ in range(steps):
            x, y = x + dx / steps, y + dy / steps
            touch.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y}]})
            page.wait_for_timeout(12)
    touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(150)


def test_in_3d_every_drag_of_a_finger_turns_the_map_and_a_swipe_beside_it_scrolls_the_page(browser):
    """The owner dragged straight up on an iPad to move the plot, and the page scrolled instead."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    page.add_init_script(STILL)  # so that only the finger turns it
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='proximity']")
    figure.scroll_into_view_if_needed()

    def drag(*legs, off=0, steps=15):
        figure.locator(".zoo").evaluate("(map) => map.scrollIntoView({ block: 'center' })")
        box = figure.locator(".zoo > svg").bounding_box()
        before = figure.evaluate(PLACES), page.evaluate("scrollY")
        finger_drag(page, (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2 + off), *legs, steps=steps)
        return figure.evaluate(PLACES) != before[0], page.evaluate("scrollY") != before[1]

    assert drag((0, 150)) == (False, True)  # in 2D the map does not turn: a swipe on it scrolls the page
    figure.get_by_role("button", name="3D").tap()
    expect(figure.locator(".note")).to_contain_text("To scroll the page, swipe beside the map.")
    expect(figure.locator(".note b")).to_have_text("Drag the 3D map to turn it.")
    assert drag((120, 0)) == (True, False)  # sideways
    assert drag((50, 120)) == (True, False)  # aslant
    assert drag((0, 150)) == (True, False)  # straight down: it tips over, and the page stays
    assert drag((-20, -120), steps=3) == (True, False)  # a fast flick up
    assert drag((0, -150), off=230) == (False, True)  # the same swipe, begun on the words below the map
    page.close()


def map_playing_by_itself(browser):
    """The map of animals on a phone, left alone until its own play has brought it to 3D, and the time that took."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='proximity']")
    figure.scroll_into_view_if_needed()  # the figure is drawn when it first comes into view
    figure.locator(".zoo").evaluate("(map) => map.scrollIntoView({ block: 'center' })")
    expect(figure.locator(".zoo > svg")).to_have_class(re.compile("deep"), timeout=9_000)
    box = figure.locator(".zoo > svg").bounding_box()
    return page, figure, (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def test_left_alone_the_map_shows_3d_for_about_eight_seconds_and_a_swipe_on_it_still_scrolls(browser):
    page, figure, centre = map_playing_by_itself(browser)
    began = page.evaluate("performance.now()")
    before = page.evaluate("scrollY")
    finger_drag(page, centre, (0, -150))  # a reader who is only passing swipes up, with a thumb on the map
    assert page.evaluate("scrollY") != before
    expect(figure).not_to_have_class(re.compile("joined"))  # and the figure goes on playing
    expect(figure.locator(".note")).not_to_contain_text("swipe beside the map")
    expect(figure.locator(".zoo > svg")).not_to_have_class(re.compile("deep"), timeout=12_000)
    assert 7_000 < page.evaluate("performance.now()") - began < 10_000  # the owner asked for about 8 s
    expect(figure.get_by_role("button", name="Random places")).to_have_attribute("aria-pressed", "true")
    page.close()


def test_a_sideways_drag_takes_the_map_from_its_own_play_and_then_every_drag_turns_it(browser):
    page, figure, centre = map_playing_by_itself(browser)
    finger_drag(page, centre, (120, 0))
    expect(figure).to_have_class(re.compile("joined"))
    expect(figure.locator(".note")).to_contain_text("To scroll the page, swipe beside the map.")
    before = figure.evaluate(PLACES), page.evaluate("scrollY")  # it turns by itself no more: only a drag moves it now
    finger_drag(page, centre, (0, 150))
    assert figure.evaluate(PLACES) != before[0] and page.evaluate("scrollY") == before[1]
    page.wait_for_timeout(4_500)  # longer than a step of its own play
    expect(figure.locator(".zoo > svg")).to_have_class(re.compile("deep"))
    page.close()


def test_a_finger_turns_the_cube_sideways_and_scrolls_the_page_up_and_down(browser):
    """The cube plays by itself, so a reader who only scrolls past must keep the swipe: a browser alone says
    that at 45 degrees, after the cube has twitched. The owner's drags set off at up to 63 degrees to turn."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    page.add_init_script(STILL)
    page.goto(base + "/articles/6-designs-5-factors-4-candidates-3-minutes-to-evaluate-them/", wait_until="networkidle")
    cube = page.locator("[data-demo^='design-cube.js']")
    cube.scroll_into_view_if_needed()
    expect(cube).to_have_attribute("data-ready", "")

    def drag(*legs, steps=15):
        cube.locator("canvas").evaluate("(canvas) => canvas.scrollIntoView({ block: 'center' })")
        box = cube.locator("canvas").bounding_box()
        before = cube.locator("input").input_value(), page.evaluate("scrollY")
        finger_drag(page, (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2), *legs, steps=steps)
        return cube.locator("input").input_value() != before[0], page.evaluate("scrollY") != before[1]

    assert drag((120, 0)) == (True, False)  # sideways: the cube turns
    assert drag((50, 120)) == (True, False)  # 67 degrees from sideways: still the cube's
    assert drag((0, 150)) == (False, True)  # straight down: the page scrolls, and the cube does not even twitch
    assert drag((30, -140)) == (False, True)  # a thumb's swipe up, a little aslant: the page's too
    assert drag((0, 45), (120, 0)) == (False, True)  # it set off downwards: the page's, though it then bends sideways
    assert drag((-20, -120), steps=3) == (False, True)  # a fast flick up, 40 px at a step: the page's as well
    page.close()


def test_the_three_dimensional_map_turns_by_itself_until_the_reader_does(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='proximity']")
    figure.scroll_into_view_if_needed()
    figure.get_by_role("button", name="3D").click()
    page.wait_for_timeout(1200)  # the markers have flown to their places in space
    before = figure.evaluate(PLACES)
    page.wait_for_function(
        f"(before) => ({PLACES})(document.querySelector('[data-cue=proximity]')) !== before", arg=before
    )
    figure.locator(".zoo > svg").press("ArrowRight")
    stopped = figure.evaluate(PLACES)
    page.wait_for_timeout(300)
    assert figure.evaluate(PLACES) == stopped
    page.close()


def test_a_few_ways_carry_the_message_that_all_ten_hide(browser):
    page, figure = similar_animals(browser, "all")
    note = figure.locator(".note")
    expect(note).to_contain_text("a tortoise and an ostrich match on 14 of 16 traits. Only feathers and legs")
    expect(figure.locator(".markers > g:not(.dim)")).to_have_count(2)
    figure.get_by_role("button", name="All ten").click()
    expect(note).to_contain_text("10 of the 10 switches are on")
    figure.get_by_role("button", name="Proximity").click()  # lines and borders mean nothing without the map
    expect(note).to_contain_text("Switch on proximity too: lines, boundaries and shading need the map.")
    page.close()


# How many of the animals' names in a figure lie on a marker or on another name, once the markers have come to rest.
ON_SOMETHING = """(figure) => {
  const hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const names = [...figure.querySelectorAll('.names text')].map((t) => t.getBoundingClientRect());
  const marks = [...figure.querySelectorAll('.markers .body')].map((m) => m.getBoundingClientRect());
  const covers = (box, k) => marks.some((m) => hit(box, m)) || names.some((other, j) => j !== k && hit(box, other));
  return names.filter(covers).length; }"""


def test_labels_with_proximity_name_the_clusters_and_lie_on_no_marker(browser):
    """The owner sent a picture of 45 names lying on the markers of the map (28 December 2026). With proximity, one
    label names a whole cluster, and only the animals between two clusters keep a name of their own, beside their
    marker. Without the map, a name shows only where it fits beside its marker."""
    page, figure = similar_animals(browser, "all")
    figure.get_by_role("button", name="Lines").click()  # leaves labels and proximity on
    expect(figure.locator(".regions text")).to_have_count(7)
    expect(figure.locator(".names text")).to_have_text(["seal", "scorpion", "tortoise", "dolphin", "porpoise"])
    expect(figure.locator(".note")).to_contain_text(
        "2 of the 10 switches are on. A label names each cluster. Only the 5 animals between two clusters keep a name"
    )
    clear = f"(least) => {{ const f = document.querySelector('[data-cue=all]'); return f.querySelectorAll('.names text').length >= least && ({ON_SOMETHING})(f) === 0; }}"  # noqa: E501
    page.wait_for_function(clear, arg=5)
    figure.get_by_role("button", name="Proximity").click()  # no map, so no clusters to name
    expect(figure.locator(".regions text")).to_have_count(0)
    expect(figure.locator(".note")).to_have_text("1 of the 10 switches is on.")
    page.wait_for_function(clear, arg=20)
    figure.get_by_role("button", name="One message").click()  # the two names of the message, and no cluster's
    expect(figure.locator(".regions text")).to_have_count(0)
    expect(figure.locator(".names text")).to_have_text(["tortoise", "ostrich"])
    page.close()


def test_a_cloud_of_the_shading_leaves_the_switches_below_it_to_the_reader(browser):
    """A cloud reaches past the edge of the map. On a wide screen it lay over the switches under the birds, and took
    the presses meant for them: with all ten on, Proximity, Lines and Boundaries could not be switched off."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 820, "height": 1000})
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='all']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    figure.get_by_role("button", name="All ten").click()
    expect(figure.locator(".shade circle").first).to_be_attached()
    covered = """(f) => [...f.querySelectorAll('.keys button')].filter((b) => {
      const r = b.getBoundingClientRect(), top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return !b.contains(top); }).map((b) => b.textContent)"""
    assert figure.evaluate(covered) == []
    figure.get_by_role("button", name="Proximity").click(timeout=5000)  # a real press, at the middle of the switch
    expect(figure.locator(".note")).to_contain_text("Switch on proximity too")
    page.close()


def test_the_eye_is_measured_only_when_the_reader_asks(browser):
    """The explanation, with its reference, would give the answer away: it comes with the measurement."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-demo^='circles.js']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    expect(figure.locator(".ask")).to_contain_text("Test yourself. Move the slider")
    above = figure.locator(".ask").bounding_box()["y"] < figure.locator("svg").bounding_box()["y"]
    assert above  # the reader meets what to do before the circles and the slider
    figure.locator("input").fill("51")  # 1.5 times as wide as the left circle
    expect(figure.locator(".true").first).to_be_hidden()
    expect(figure.locator(".note")).to_be_empty()
    figure.get_by_role("button", name="Check my answer").click()
    expect(figure.locator(".note")).to_contain_text("2.3 times the area, and is 1.50 times as wide")
    why = figure.locator(".note a")
    expect(why).to_have_text("tend to underestimate areas")
    expect(why).to_have_attribute("href", re.compile("makingmaps.net/.+perceptual-scaling"))
    expect(why).to_have_attribute("target", "_blank")
    figure.locator("input").fill("40")  # a new try takes the answer away again
    expect(figure.locator(".note")).to_be_empty()
    figure.get_by_role("button", name="Check my answer").click()
    figure.get_by_role("button", name="A second test").click()
    expect(figure.locator(".ask")).to_contain_text("make the two the same size")
    expect(figure.locator(".note")).to_be_empty()
    page.close()


def test_a_reader_who_stopped_the_figures_still_takes_the_eye_test_and_paper_shows_its_answer(browser):
    """The answer once stood there as the page opened, for every reader who had stopped the moving figures."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-demo^='circles.js']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    note, ring, slider = figure.locator(".note"), figure.locator(".true").first, figure.locator("input")
    expect(note).to_be_empty()
    expect(ring).to_be_hidden()
    expect(figure.get_by_role("button", name="Check my answer")).to_be_visible()
    slider.fill("40")
    page.evaluate("dispatchEvent(new Event('beforeprint'))")  # on paper no slider moves: the answer is shown
    expect(note).to_contain_text("its area is four times as large")
    expect(ring).to_be_visible()
    expect(slider).to_have_value("68")
    page.evaluate("dispatchEvent(new Event('afterprint'))")  # back on the screen, the reader's own try returns
    expect(note).to_be_empty()
    expect(ring).to_be_hidden()
    expect(slider).to_have_value("40")
    page.close()


CHOSEN = "hexOf(getComputedStyle(document.querySelector('[data-cue=color] .markers > .chosen .body')).fill)"
SCALES = """fetch(new URL('animals.json', new URL(document.querySelector('[data-cue=color]').dataset.demo, location)))
    .then((answer) => answer.json()).then((data) => data.scales)"""
# A color as the screen shows it, whatever notation the browser reports it in: one dot of it, read back.
HEX_OF = """window.hexOf = (color) => {
    const dot = document.createElement('canvas').getContext('2d');
    dot.fillStyle = color;
    dot.fillRect(0, 0, 1, 1);
    const [red, green, blue] = dot.getImageData(0, 0, 1, 1).data;
    return '#' + [red, green, blue].map((v) => v.toString(16).padStart(2, '0')).join('');
}"""


def test_color_as_a_scale_comes_in_three_color_maps_and_runs_from_the_background(browser):
    """batlow, viridis and cividis, as their makers publish them. More alike is further from the background:
    the darkest color on a light page, the lightest on a dark one."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800}, color_scheme="light")
    page.add_init_script(STILL)  # so that only the test presses the buttons
    page.add_init_script(HEX_OF)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    figure = page.locator("[data-cue='color']")
    figure.scroll_into_view_if_needed()
    expect(figure).to_have_attribute("data-ready", "")
    scales = page.evaluate(SCALES)
    assert list(scales) == ["batlow", "viridis", "cividis"]
    assert (scales["batlow"][0], scales["batlow"][-1]) == ("#011959", "#faccfa")  # the ends that F. Crameri publishes
    assert (scales["viridis"][0], scales["viridis"][-1]) == ("#440154", "#fde725")
    room = figure.locator(".legends").bounding_box()["height"]
    figure.get_by_role("button", name="Color as a scale").click()
    expect(figure.locator(".ramp i")).to_have_count(12)
    expect(figure.locator(".keys")).to_be_hidden()
    assert figure.locator(".legends").bounding_box()["height"] == room  # the two legends share one place: nothing moves
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    cell = "(cell) => hexOf(getComputedStyle(cell).backgroundColor)"
    tall = set()
    for name, colors in scales.items():
        figure.get_by_role("button", name=name).click()
        expect(figure.get_by_role("button", name=name)).to_have_attribute("aria-pressed", "true")
        expect(figure.locator(".note")).to_contain_text(name)
        tall.add(figure.bounding_box()["height"])
        dark, light = colors[0], colors[-1]
        page.emulate_media(color_scheme="light")
        page.wait_for_function(f"{CHOSEN} === '{dark}'")  # the animal itself: all 16 traits match
        assert figure.locator(".ramp i").last.evaluate(cell) == dark
        page.emulate_media(color_scheme="dark")
        page.wait_for_function(f"{CHOSEN} === '{light}'")
        assert figure.locator(".ramp i").first.evaluate(cell) == dark
    assert len(tall) == 1, tall  # the three notes differ in length, and the figure keeps its height
    figure.get_by_role("button", name="Colors for categories").click()
    expect(figure.locator(".ramp")).to_be_hidden()
    expect(figure.locator(".keys")).to_be_visible()
    page.close()


CLOUD = "document.querySelector('canvas.hero-cloud').toDataURL()"


def moves(page):
    """Whether the home page's cloud is drawn differently half a second later."""
    page.locator("canvas.hero-cloud[data-ready]").wait_for()
    first = page.evaluate(CLOUD)
    page.wait_for_timeout(500)
    return page.evaluate(CLOUD) != first


def test_figures_move_even_when_the_computer_asks_for_less_motion(browser):
    """Work computers and remote desktops often have that setting on, unasked. The reader's own switch decides."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
    page.goto(base + "/", wait_until="networkidle")
    moving = moves(page)
    page.close()
    assert moving


def test_the_motion_switch_stops_the_figures_and_the_choice_is_kept(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.goto(base + "/", wait_until="networkidle")
    switch, root = page.locator(".motion-switch"), page.locator("html")
    expect(switch).to_have_accessible_name("Stop the moving figures")
    assert moves(page)
    switch.click()  # the page loads again, still
    expect(switch).to_have_accessible_name("Play the moving figures")
    assert not moves(page)
    page.goto(base + "/articles/", wait_until="networkidle")
    expect(root).to_have_attribute("data-motion", "off")  # the choice holds on the next page
    page.goto(base + "/", wait_until="networkidle")
    switch.click()
    expect(switch).to_have_accessible_name("Stop the moving figures")
    assert moves(page)
    page.close()


def test_a_bubble_points_at_the_motion_switch_where_the_reader_stopped_the_figures(browser):
    """The owner asked on 29 December 2026: a page that starts with its animations off says so, in a speech bubble
    that points at the switch. It takes no press itself, because on a phone it lies over the menu, and the next
    press anywhere puts it away for the rest of the visit. A page with nothing that moves shows none."""
    chromium, base = browser
    context = chromium.new_context(viewport={"width": 375, "height": 800})
    page = context.new_page()
    page.goto(base + "/", wait_until="networkidle")
    switch, bubble = page.locator(".motion-switch"), page.locator(".motion-tip")
    expect(switch).to_have_accessible_name("Stop the moving figures")
    expect(bubble).to_have_count(0)  # the figures move: nothing to ask
    switch.click()  # the page loads again, still
    expect(bubble).to_have_text("For best interpretation, please turn on animations")
    expect(bubble).to_have_attribute("role", "status")
    box, mark = bubble.bounding_box(), switch.bounding_box()
    arrow = bubble.evaluate(
        "(tip) => tip.getBoundingClientRect().right - parseFloat(getComputedStyle(tip, '::before').right) - 7.2"
    )
    assert abs(arrow - (mark["x"] + mark["width"] / 2)) < 2  # the arrow, under the middle of the switch
    assert box["y"] > mark["y"] + mark["height"] and box["x"] >= 0 and box["x"] + box["width"] <= 375
    assert page.evaluate("document.documentElement.scrollWidth") <= 375
    page.goto(base + "/about/", wait_until="networkidle")
    expect(page.locator(".motion-switch")).to_have_accessible_name("Play the moving figures")
    expect(page.locator(".motion-tip")).to_have_count(0)  # nothing moves on this page
    page.goto(base + "/", wait_until="networkidle")
    expect(bubble).to_be_visible()
    covered = page.locator(".site-header nav a", has_text="About")
    under = covered.bounding_box()
    assert box["y"] < under["y"] + under["height"] and box["x"] < under["x"] + under["width"]  # it lies over the menu
    covered.click()  # and the press is the menu's
    expect(page).to_have_url(base + "/about/")
    page.goto(base + "/", wait_until="networkidle")
    expect(page.locator(".motion-switch")).to_have_accessible_name("Play the moving figures")
    expect(bubble).to_have_count(0)  # put away for this visit
    context.close()


LINES = """() => {
  const text = document.querySelector(".prose > p").getBoundingClientRect();
  return [...document.querySelectorAll(".prose figcaption, .demo-caption, .prose .sources")].map((el) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const lines = new Set([...range.getClientRects()].map((box) => Math.round(box.top)));
    const box = el.getBoundingClientRect(), style = getComputedStyle(el);
    return {lines: lines.size, chars: el.textContent.trim().length / lines.size, left: box.left - text.left,
      room: box.width - parseFloat(style.paddingRight), measure: text.width};
  });
}"""


@pytest.mark.parametrize(("width", "whole"), [(1280, False), (820, False), (375, True)])
def test_a_caption_and_a_sections_sources_keep_to_about_80_characters_a_line(browser, width, whole):
    """Small type in the width of the text ran to 100 and more characters a line on a desktop. The owner asked for the
    fix on 29 December 2026: a caption and a section's sources end sooner, and still start where the text starts. On
    a phone they keep the whole width."""
    page, _ = similar_animals(browser, "labels")
    page.set_viewport_size({"width": width, "height": 800})
    rows = page.evaluate(LINES)
    assert len(rows) >= 15
    assert all(abs(row["left"]) < 1 for row in rows)
    assert max(row["chars"] for row in rows if row["lines"] > 1) <= 80
    assert all((abs(row["room"] - row["measure"]) < 1) == whole for row in rows)
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    page.close()


def test_the_footer_is_one_line_on_a_desktop(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 1280, "height": 800})
    page.goto(base + "/", wait_until="networkidle")
    footer = page.locator(".site-footer p")
    lines = footer.evaluate("p => p.getBoundingClientRect().height / parseFloat(getComputedStyle(p).lineHeight)")
    count = footer.count()
    page.close()
    assert count == 1 and round(lines) == 1


@pytest.mark.parametrize("width", [375, 820, 1280])
def test_no_card_of_the_things_built_stands_alone_on_a_row(browser, width):
    """Five cards: a column on a phone, three and two on a tablet, one row on a desktop."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": width, "height": 800})
    page.add_init_script(STILL)
    page.goto(base + "/", wait_until="networkidle")
    cards = page.locator(".cards.compact .card")
    titles = cards.locator("h3").all_inner_texts()
    tops = cards.evaluate_all("cards => cards.map(card => Math.round(card.getBoundingClientRect().top))")
    page.close()
    assert titles[-2:] == ["openmv.net", "Latent variable literature"]
    per_row = [tops.count(top) for top in sorted(set(tops))]
    assert len(per_row) == len(tops) or min(per_row) > 1, per_row  # a single column, or no row of one


def test_print_floats_figures_wraps_text_round_a_narrow_plot_and_keeps_captions_with_figures(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 680, "height": 1000})  # A4's text width, 180 mm
    page.goto(base + "/articles/running-a-model-backwards-for-design/", wait_until="networkidle")
    page.evaluate(SCROLL_THROUGH)
    page.wait_for_function(READY)
    page.evaluate(PRINT_LAYOUT)
    page.emulate_media(media="print")
    layout = page.evaluate("""() => {
      const prose = document.querySelector(".prose"), plot = prose.querySelector("figure");
      const line = document.createRange();
      line.selectNodeContents(plot.nextElementSibling);
      return {
        floats: [...prose.querySelectorAll(":scope > :is(figure, .demo)")].map((el) => getComputedStyle(el).float),
        beside: [...prose.querySelectorAll(":scope > figure")].map((figure) => figure.matches(".beside")),
        plot: plot.getBoundingClientRect().toJSON(), prose: prose.getBoundingClientRect().width,
        firstLine: line.getClientRects()[0].toJSON(),
        captions: [":scope > .demo > .demo-caption", ":scope > .demo-caption"]
          .map((selector) => prose.querySelectorAll(selector).length),
      };
    }""")
    page.close()
    assert "none" not in layout["floats"]
    assert layout["beside"] == [True, False, True]  # width over height: 1.23, 2.13 and 1.04
    assert layout["plot"]["width"] == pytest.approx(layout["prose"] / 2, abs=2)  # not overruled by a screen rule
    assert layout["firstLine"]["right"] <= layout["plot"]["left"]  # the next paragraph starts beside the plot
    assert layout["firstLine"]["top"] < layout["plot"]["bottom"]
    assert layout["captions"] == [1, 0]  # inside its frame, so it cannot be left on the page before


def test_a_figure_redraws_in_the_colours_the_reader_picks(browser):
    errors = []
    page, demo = open_demo(browser, "running-a-model-backwards-for-design", "null-walk", errors)
    before = demo.locator("canvas").first.evaluate("canvas => canvas.toDataURL()")
    page.locator(".mode-switch").click()
    page.wait_for_function("before => document.querySelector('.demo canvas').toDataURL() !== before", arg=before)
    page.close()
    assert not errors


def test_the_fourth_experiment_is_predicted_and_then_baked(browser):
    errors = []
    page, demo = open_demo(browser, "what-you-can-learn-from-one-extra-experiment", "guess-fourth", errors)
    demo.locator("input").fill("21")
    demo.get_by_role("button", name="Bake it").click()
    note = demo.locator(".note")
    note.filter(has_text="The oven says 25").wait_for()
    assert "You said 21 minutes, the two effects simply added" in note.inner_text()
    assert "4 minutes that neither experiment could show" in note.inner_text()
    demo.get_by_role("button", name="Guess again").click()
    assert demo.locator("input").is_enabled()
    page.close()
    assert not errors


def test_the_adaptation_rate_has_a_best_value_in_between(browser):
    errors = []
    page, demo = open_demo(browser, "keeping-a-model-current-without-chasing-noise-or-lagging", "adapt-rate", errors)
    error, verdict = demo.locator(".error"), demo.locator("output")
    lowest = float(demo.locator(".readout b").last.inner_text())
    assert verdict.inner_text() == "about right" and float(error.inner_text()) == lowest  # it opens at the best rate
    demo.locator("input").fill("5")
    assert verdict.inner_text() == "too slow: it lags the drift" and float(error.inner_text()) > 2 * lowest
    demo.locator("input").fill("100")
    assert verdict.inner_text() == "too fast: it chases the noise" and float(error.inner_text()) > 1.2 * lowest
    page.close()
    assert not errors


def test_the_product_game_counts_experiments_and_reveals_the_surface(browser):
    errors = []
    page, demo = open_demo(browser, "why-product-development-is-difficult", "find-spec", errors)
    box = demo.locator("canvas").bounding_box()
    for across, up in [(0.3, 0.3), (0.6, 0.5), (0.9, 0.7)]:
        page.mouse.click(box["x"] + box["width"] * across, box["y"] + box["height"] * up)
    assert demo.locator(".count").inner_text() == "3"
    assert demo.locator(".closest").inner_text().endswith(" g")
    demo.get_by_role("button", name="Reveal the surface").click()
    assert "many answers, not one" in demo.locator(".note").inner_text()
    demo.get_by_role("button", name="New product").click()
    assert demo.locator(".count").inner_text() == "0"
    page.close()
    assert not errors


def test_two_players_play_the_product_game_and_the_reader_steps_through_their_experiments(browser):
    """Trial and error beside a player that fits a model after each experiment, on the same product; the slider
    replays them one experiment at a time, and the figure counts what each needed. Asked for on 27 December 2026."""
    errors = []
    page, demo = open_demo(browser, "why-product-development-is-difficult", "find-spec", errors)
    lines, slider, note = demo.locator(".readout span"), demo.locator("input[type=range]"), demo.locator(".note")
    expect(demo.get_by_role("button", name="Watch two players")).to_have_attribute("aria-pressed", "true")
    trial, model = (re.search(r": (.*)", lines.nth(k).inner_text()).group(1) for k in (0, 1))
    done = re.compile(r"on target after (\d+)|not on target in (30)")
    counts = [int(next(filter(None, done.fullmatch(words).groups()))) for words in (trial, model)]
    assert slider.get_attribute("max") == slider.input_value() == str(max(counts))  # standing still: both games, whole
    assert counts[1] >= 5  # the player with a model starts with the four corners, and none of them is on target
    # The numbers in the note are those that 400 games of each player give: the page does not count them again.
    script = page.evaluate("(demo) => new URL(demo.dataset.demo, location.href).href", demo.element_handle())
    typical = page.evaluate("async (script) => (await import(script)).typical()", script)
    (half, most), (half_model, most_model) = typical["trial"], typical["model"]
    assert most > 1.5 * most_model  # trial and error has the longer games, though half of its games are as short
    expect(note).to_contain_text(f"Half of 400 games end within {half} experiments by trial and error")
    expect(note).to_contain_text(
        f"and within {half_model} with a model. Nine in ten end within {most}, and within {most_model}."
    )

    tall = demo.bounding_box()["height"]
    demo.get_by_role("button", name="One experiment back").click()
    assert slider.input_value() == str(max(counts) - 1)
    slider.fill("1")
    assert re.fullmatch(r"Trial and error: 1, closest \d+\.\d g", lines.nth(0).inner_text())
    assert re.fullmatch(r"With a model: 1, closest \d+\.\d g", lines.nth(1).inner_text())
    slider.fill("0")
    assert lines.nth(1).inner_text() == "With a model: none yet"
    demo.get_by_role("button", name="Reveal the surface").click()
    expect(note).to_contain_text("many answers, not one")
    expect(note).to_contain_text("where the second player's model expects that band")
    demo.get_by_role("button", name="Reveal the surface").click()

    box = demo.locator("canvas").bounding_box()  # the reader's own game, on the same product
    page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
    assert demo.locator(".count").inner_text() == "1"
    expect(demo.get_by_role("button", name="Watch two players")).to_have_attribute("aria-pressed", "false")
    demo.get_by_role("button", name="Watch two players").click()
    assert lines.nth(2).inner_text().startswith("You: ")  # the reader's count beside the two players'
    assert slider.input_value() == str(max(counts))  # the same two games as before
    assert demo.bounding_box()["height"] == tall  # the figure keeps its height from one view to the other
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()
    assert not errors


def test_the_product_game_plays_by_itself_with_every_button_in_sight(browser):
    """While the figures move, a button of the game was not drawn: its attribute was the one that the page uses to
    fade a part in as it scrolls into view, and a part made later never arrives. Found on 27 December 2026."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.clock.install()
    page.goto(base + "/articles/why-product-development-is-difficult/", wait_until="networkidle")
    demo = page.locator("[data-demo^='find-spec.js']")
    demo.scroll_into_view_if_needed()
    expect(demo).to_have_attribute("data-ready", "")
    slider, tall = demo.locator("input[type=range]"), demo.bounding_box()["height"]
    assert slider.input_value() == "0"
    page.clock.run_for(3 * 1100)
    assert slider.input_value() == str(min(3, int(slider.get_attribute("max"))))  # one more of each every 1.1 s
    # It keeps its height while it plays, through several products and whatever each player's line says. A line
    # that wrapped only in a wide font, and only for some games, stopped a deploy on 27 December 2026.
    page.add_style_tag(content=':root { --sans: "DejaVu Sans", Verdana, sans-serif; }')
    page.set_viewport_size({"width": 360, "height": 800})  # a new width: the figure measures its room again
    heights = set()
    for _ in range(60):
        page.clock.run_for(1100)
        heights.add(round(demo.bounding_box()["height"]))
    assert len(heights) == 1, heights
    tall = demo.bounding_box()["height"]
    for button in demo.locator("button").all():
        assert button.evaluate("(b) => getComputedStyle(b).opacity") == "1", button.inner_text()
    demo.get_by_role("button", name="One experiment back").click()  # the reader joins: it stops
    shown = slider.input_value()
    page.clock.run_for(5 * 1100)
    assert slider.input_value() == shown
    assert demo.bounding_box()["height"] == pytest.approx(tall, abs=0.5)
    page.close()


# The pixels of a picture along some of its rows, as [red, green, blue]: read in the page, on a canvas.
ROWS = """async ([png, heights]) => {
  const picture = await createImageBitmap(await (await fetch(`data:image/png;base64,${png}`)).blob());
  const size = { width: picture.width, height: picture.height };
  const ctx = Object.assign(document.createElement("canvas"), size).getContext("2d");
  ctx.drawImage(picture, 0, 0);
  return heights.map((y) => {
    const row = ctx.getImageData(0, Math.round(y), picture.width, 1).data;
    return Array.from({ length: picture.width }, (_, x) => [row[4 * x], row[4 * x + 1], row[4 * x + 2]]);
  });
}"""
ROOT_PX = "parseFloat(getComputedStyle(document.documentElement).fontSize)"


def slider_rows(page, slider, heights):
    """The colors along rows of a slider's picture: each row is so many px below the slider's upper edge."""
    rows = page.evaluate(ROWS, [base64.b64encode(slider.screenshot()).decode(), heights])
    return [[tuple(color) for color in row] for row in rows]


def token(page, name):
    """One of the style sheet's colors, such as --accent, as (red, green, blue)."""
    code = page.evaluate("(name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()", name)
    code = code.lstrip("#")
    code = "".join(2 * digit for digit in code) if len(code) == 3 else code
    return tuple(int(code[k : k + 2], 16) for k in (0, 2, 4))


def model_sliders(browser, **options):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 760, "height": 800}, **options)
    page.add_init_script(STILL)
    page.goto(base + "/articles/running-a-model-backwards-for-design/", wait_until="networkidle")
    demo = page.locator("[data-demo^='null-walk.js']")
    demo.scroll_into_view_if_needed()
    expect(demo).to_have_attribute("data-ready", "")
    return page, demo.locator("input[type=range]").first


def thumb_of(page, slider, accent):
    """The thumb in a slider's picture: its pixels in each row, the row through its middle, and that row's colors."""
    rows = slider_rows(page, slider, list(range(round(slider.bounding_box()["height"]))))
    runs = [[x for x, color in enumerate(row) if color == accent] for row in rows]
    full = [
        y for y, run in enumerate(runs) if len(run) == max(map(len, runs))
    ]  # several rows are as wide as the widest
    middle = full[len(full) // 2]
    return runs, runs[middle], rows[middle], rows[0]


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("nudge", [0, 0.5])
def test_a_slider_is_a_thin_track_with_a_round_thumb_in_the_sites_color(browser, mode, nudge):
    """The owner asked for one slider on the whole site, alike on every device and in every browser (28 December
    2026): the system's own slider differs from one browser to the next. The style sheet draws it. The track has
    one color on both sides of the thumb: a figure that plays moves its slider, and a filled part would lag.
    Another font lays a slider out on half a pixel, as on CI's machine: the nudge is that case."""
    page, slider = model_sliders(browser, color_scheme=mode)
    slider.evaluate("(s, px) => { s.style.position = 'relative'; s.style.top = s.style.left = `${px}px`; }", nudge)
    accent, card, wide = token(page, "--accent"), token(page, "--card"), 1.25 * page.evaluate(ROOT_PX)
    runs, widest, middle, top = thumb_of(page, slider, accent)
    assert len(widest) == pytest.approx(wide, abs=2) and widest[-1] - widest[0] == len(widest) - 1  # one thumb, 1.25rem
    # Round: a disc fills pi / 4 = 0.79 of the square around it, less its soft edge. A square thumb fills it all.
    assert 0.6 * wide**2 < sum(map(len, runs)) < 0.82 * wide**2
    rail = {middle[widest[0] - 12], middle[widest[-1] + 12]}
    assert len(rail) == 1 and rail.isdisjoint({accent, card})  # the track: one color, left and right of the thumb
    assert set(top) == {card}  # and thin: nothing of it at the slider's upper edge
    # The hint stands above the middle of the thumb: motion.js knows the thumb's width.
    box = slider.bounding_box()
    page.mouse.move(box["x"] + 0.6 * box["width"], box["y"] + box["height"] / 2)
    page.mouse.down()
    hint = page.locator(".slider-hint")
    expect(hint).to_be_visible()
    _, widest, _, _ = thumb_of(page, slider, accent)
    said = hint.bounding_box()
    assert said["x"] + said["width"] / 2 == pytest.approx(box["x"] + (widest[0] + widest[-1] + 1) / 2, abs=2)
    page.mouse.up()
    page.close()


def test_a_slider_keeps_its_track_and_its_thumb_where_the_system_sets_the_colors(browser):
    """Windows' contrast themes paint over every color but the system's own: the slider then names two of those."""
    page, slider = model_sliders(browser, forced_colors="active")
    top, middle = slider_rows(page, slider, [0, slider.bounding_box()["height"] / 2])
    page_color = set(top)
    assert len(page_color) == 1
    seen = [color for color in set(middle) - page_color if middle.count(color) >= 10]
    assert len(seen) == 2 and sum(middle.count(color) for color in seen) > 0.9 * len(middle)  # the track and the thumb
    page.close()


def test_a_slider_says_what_it_does_for_as_long_as_the_reader_holds_it(browser):
    """Above its thumb, and over the page: nothing moves to make room for it. With a finger, a mouse or the keys."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.goto(base + "/articles/running-a-model-backwards-for-design/", wait_until="networkidle")
    demo = page.locator("[data-demo^='null-walk.js']")
    demo.scroll_into_view_if_needed()
    expect(demo).to_have_attribute("data-ready", "")
    hint, (along, across) = page.locator(".slider-hint"), demo.locator("input[type=range]").all()
    expect(hint).to_have_count(0)  # nothing before the first hold
    long, tall = page.evaluate("document.documentElement.scrollHeight"), demo.bounding_box()["height"]
    said = ["Along the line the three inputs change together", "Across the line the predicted taste changes."]
    for slider, words in zip((along, across), said, strict=True):
        slider.hover(position={"x": 30, "y": slider.bounding_box()["height"] / 2})
        page.mouse.down()
        expect(hint).to_be_visible()
        expect(hint).to_contain_text(words)
        box, thumb = hint.bounding_box(), slider.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 375  # whole on a phone's screen
        assert box["y"] + box["height"] <= thumb["y"]  # above the slider, where a finger does not cover it
        assert page.evaluate("document.documentElement.scrollHeight") == long and demo.bounding_box()["height"] == tall
        page.mouse.up()
        expect(hint).to_be_hidden()
    along.focus()
    expect(hint).to_be_hidden()  # the keyboard's focus alone says nothing
    page.keyboard.press("ArrowRight")
    expect(hint).to_be_visible()
    assert along.get_attribute("aria-description").startswith("Along the line")
    page.keyboard.press("Tab")
    expect(hint).to_be_hidden()
    page.close()


def test_a_walk_along_the_null_space_gives_the_books_recipes(browser):
    errors = []
    page, demo = open_demo(browser, "running-a-model-backwards-for-design", "null-walk", errors)
    along, across = demo.locator("input").all()
    read = lambda: [value.inner_text() for value in demo.locator(".gauges b").all()]  # noqa: E731
    assert read() == ["5.52", "5.56", "1.40", "20.9"]  # the design, as the book prints it
    along.fill("-1")
    assert read() == ["4.95", "6.10", "1.33", "20.9"]
    along.fill("1")
    assert read() == ["6.09", "5.02", "1.46", "20.9"]  # a different recipe, the same taste
    across.fill("1")
    assert read()[-1] == "30.8"  # across the lines, the taste moves
    page.close()
    assert not errors


def test_runs_on_the_cube_decide_what_the_design_can_fit(browser):
    errors = []
    page, demo = open_demo(
        browser, "6-designs-5-factors-4-candidates-3-minutes-to-evaluate-them", "design-cube", errors
    )
    read = lambda: [value.inner_text() for value in demo.locator(".gauges b").all()]  # noqa: E731
    demo.get_by_role("button", name="Factorial").click()
    assert read() == ["8", "4 of 7", "none", "none"]  # at two levels the squared terms cannot be told apart
    box = demo.locator("canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)  # a run at the centre of the cube
    assert read()[:2] == ["9", "5 of 7"]
    demo.get_by_role("button", name="Composite").click()
    assert read() == ["15", "7 of 7", "0.33", "41.5%"]
    demo.get_by_role("button", name="Box-Behnken").click()
    assert read() == ["13", "7 of 7", "0.51", "41.4%"]  # fewer runs: more variance, the same efficiency
    assert demo.get_by_role("button", name="Box-Behnken").get_attribute("aria-pressed") == "true"
    box = demo.locator("canvas").bounding_box()
    page.mouse.move(box["x"] + 60, box["y"] + 60)  # a sideways drag turns the cube and changes no run
    page.mouse.down()
    page.mouse.move(box["x"] + 160, box["y"] + 60, steps=4)  # the first step only says that this is a drag
    page.mouse.up()
    assert demo.locator("input").input_value() == "80" and read()[0] == "13"
    page.close()
    assert not errors


def test_the_dials_reach_the_same_curve_at_different_settings(browser):
    errors = []
    page, demo = open_demo(browser, "same-performance-different-operating-point", "match-curve", errors)
    gap, dials = demo.locator(".gauges .taste"), lambda: [dial.input_value() for dial in demo.locator("input").all()]
    solve = demo.get_by_role("button", name="Run the model backwards")
    assert gap.inner_text() == "0.015"  # compound B, as close as the book's table says it gets
    for name, closest in {"C": "0.058", "D": "0.083", "E": "0.095", "F": "0.033"}.items():
        demo.get_by_role("button", name=name, exact=True).click()
        assert gap.inner_text() != closest  # the settings that suit one compound do not suit the next
        solve.click()
        assert gap.inner_text() == closest
    first = dials()
    solve.click()
    assert dials() != first and gap.inner_text() == "0.033"  # other settings, the same curve
    demo.locator("input").first.fill("1")
    assert gap.inner_text() != "0.033" and "Move the dials" in demo.locator(".note").inner_text()
    page.close()
    assert not errors


def test_a_bar_along_the_top_shows_how_far_the_reader_is_through_an_article(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    bar = page.locator(".read-bar")
    filled = "() => new DOMMatrix(getComputedStyle(document.querySelector('.read-bar')).transform).a"
    end = "document.querySelector('.prose').getBoundingClientRect().bottom + scrollY - innerHeight"
    assert bar.bounding_box()["y"] == 0 and bar.bounding_box()["height"] == 3
    assert page.evaluate(filled) == 0
    page.evaluate(f"scrollTo(0, ({end}) / 2)")
    page.wait_for_function(f"Math.abs(({filled})() - 0.5) < 0.02")  # half of the text read: half of the bar
    page.evaluate(f"scrollTo(0, {end})")
    page.wait_for_function(f"({filled})() > 0.99")
    page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")  # past the text, the bar stays full
    page.wait_for_function(f"({filled})() === 1")
    assert page.evaluate("getComputedStyle(document.querySelector('.read-bar')).position") == "fixed"
    page.emulate_media(media="print")
    expect(bar).to_be_hidden()
    page.goto(base + "/articles/", wait_until="networkidle")  # only an article has the bar
    expect(page.locator(".read-bar")).to_have_count(0)
    page.close()


def test_the_sections_stand_along_the_top_where_they_fit_and_a_tap_takes_the_reader_there(browser):
    chromium, base = browser
    context = chromium.new_context(viewport={"width": 768, "height": 1024}, has_touch=True)  # an iPad, upright
    page = context.new_page()
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    strip, words = page.locator(".sections"), page.locator(".sections a")
    expect(words).to_have_count(11)
    expect(strip).to_be_hidden()  # at the head of the article the site's own header stands there
    text = "document.querySelector('.prose').getBoundingClientRect().top + scrollY"  # where the text starts
    before = page.evaluate(text)
    page.evaluate(f"scrollTo(0, {text} + 40)")
    expect(strip).to_be_visible()
    assert page.evaluate(text) == before  # the strip takes no room: the text did not move
    assert strip.evaluate("(strip) => getComputedStyle(strip).position") == "fixed"
    tops = words.evaluate_all("(links) => links.map((link) => Math.round(link.getBoundingClientRect().top))")
    assert len(set(tops)) == 1 and tops[0] < 20, tops  # one line, at the top of the screen
    for word, heading in (("Lines", "7-lines"), ("Shape", "1-shape"), ("Combinations", "combinations")):
        words.filter(has_text=word).tap()
        expect(strip.locator("[aria-current]")).to_have_text(word)
        top = page.evaluate(f"document.getElementById('{heading}').getBoundingClientRect().top")
        assert strip.bounding_box()["height"] < top < 100, (word, top)  # just under the strip
    # The bar follows the words: at the start of a section its end is where that section's word starts.
    for figure in page.locator(".demo").all():  # every figure built, so that the page keeps its length
        figure.scroll_into_view_if_needed()
        expect(figure).to_have_attribute("data-ready", "")
    tip = "document.querySelector('.read-bar').getBoundingClientRect().right"
    for word, heading in (("Color", "2-color"), ("Proximity", "6-proximity"), ("Animation", "10-temporal-animation")):
        top = f"document.getElementById('{heading}').getBoundingClientRect().top"
        page.evaluate(f"scrollTo(0, Math.ceil({top} + scrollY - innerHeight / 3) + 1)")  # a pixel into the section
        expect(strip.locator("[aria-current]")).to_have_text(word)
        left = words.filter(has_text=word).bounding_box()["x"]
        page.wait_for_function(f"Math.abs({tip} - {left}) < 3")
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_function(f"{tip} === 0")
    page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_function(f"{tip} === innerWidth")  # and it is full where the text ends
    page.set_viewport_size({"width": 600, "height": 900})  # too narrow for eleven words: none, not some
    expect(strip).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    end = "document.querySelector('.prose').getBoundingClientRect().bottom + scrollY - innerHeight"
    page.evaluate(f"scrollTo(0, ({end}) / 2)")  # with no words under it, the bar fills evenly again
    page.wait_for_function(f"Math.abs({tip} / innerWidth - 0.5) < 0.02")
    page.set_viewport_size({"width": 1180, "height": 820})
    expect(strip).to_be_visible()
    page.emulate_media(media="print")
    expect(strip).to_be_hidden()
    page.goto(base + "/articles/interviewing-my-house/", wait_until="networkidle")  # an article that names no sections
    expect(page.locator(".sections")).to_have_count(0)
    context.close()


@pytest.mark.parametrize("anchoring", ["the browser's own", "none, as in Safari"])
def test_a_figure_built_above_the_reader_leaves_their_text_where_it_is(browser, anchoring):
    """A figure is built when first seen, and grows by hundreds of pixels. After a jump to a late section the
    figures above are not built yet: scrolling back up, each one pushed the text down the screen as it grew."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 768, "height": 1024})
    page.add_init_script(STILL)
    page.goto(base + "/articles/how-to-visualize-similarity/", wait_until="networkidle")
    if anchoring.startswith("none"):
        page.add_style_tag(content="html { overflow-anchor: none; }")
    page.evaluate("scrollTo(0, document.querySelector('.prose').getBoundingClientRect().top + scrollY + 40)")
    page.locator(".sections a", has_text="Animation").click()
    heading = "document.getElementById('10-temporal-animation').getBoundingClientRect().top"
    page.wait_for_function(f"Math.abs({heading} - 56) < 3")
    above = page.locator("[data-cue='shading']")  # the figure before this section: jumped past, so not built
    expect(above).not_to_have_attribute("data-ready", "")
    short = above.bounding_box()["height"]
    up = 30 - above.evaluate("(figure) => figure.getBoundingClientRect().bottom")  # until 30 px of it shows
    before = page.evaluate(heading)
    page.mouse.move(380, 500)
    page.mouse.wheel(0, -up)
    expect(above).to_have_attribute("data-ready", "")
    assert above.bounding_box()["height"] > short + 300  # it grew, above the reader
    page.wait_for_function(f"Math.abs({heading} - {before + up}) < 3")  # and the heading moved only as far as the wheel
    assert above.evaluate("(figure) => figure.style.height + figure.style.overflow") == ""
    page.close()


def test_cite_this_article_shows_the_citation_to_a_mouse_a_keyboard_and_a_finger_and_copies_it(browser):
    chromium, base = browser
    address = base + "/articles/how-to-visualize-similarity/"
    page = chromium.new_page(viewport={"width": 1200, "height": 700})
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.goto(address, wait_until="networkidle")
    link, box = page.locator(".cite-link > a"), page.locator(".cite-pop")
    expect(link).to_have_text("Cite this article")
    expect(box).to_be_hidden()
    link.hover()
    expect(box).to_be_visible()
    start, end = link.bounding_box(), box.bounding_box()
    for y in range(int(start["y"] + start["height"] / 2), int(end["y"] + 12), 2):
        page.mouse.move(start["x"] + start["width"] / 2, y)
        assert box.is_visible(), f"the box left the mouse on its way down to it, at {y}"
    box.get_by_role("button", name="Copy").click()
    expect(box.locator("button")).to_have_text("Copied")
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied == " ".join(page.locator("#cite p").inner_text().split())  # as in the box at the foot
    # An article with a DOI is cited by it, and one without by its address: as the build test has it for every article.
    meta, _ = build.split_front_matter((build.ROOT / "content/posts/how-to-visualize-similarity/index.md").read_text())
    cited = (
        f"https://doi.org/{meta['doi']}"
        if meta.get("doi")
        else "https://learnche.org/articles/how-to-visualize-similarity/"
    )
    assert copied.startswith("Dunn, K. G. (") and copied.endswith(cited)
    page.mouse.move(600, 650)
    expect(box).to_be_hidden()

    link.focus()
    page.keyboard.press("Enter")  # the page stays where it is, and the citation opens
    expect(box).to_be_visible()
    expect(link).to_have_attribute("aria-expanded", "true")
    assert page.evaluate("scrollY") == 0
    page.keyboard.press("Escape")
    expect(box).to_be_hidden()
    expect(link).to_be_focused()
    expect(link).to_have_attribute("aria-expanded", "false")

    page.emulate_media(media="print")  # on paper the citation is in the box at the foot, and no "·" ends the line
    expect(link).to_be_hidden()
    expect(page.locator(".post-head .meta")).to_have_text(re.compile(r"min read$"), use_inner_text=True)
    expect(page.locator("#cite")).to_be_visible()
    page.close()

    phone = chromium.new_context(viewport={"width": 375, "height": 760}, has_touch=True, is_mobile=True)
    page = phone.new_page()
    page.goto(address, wait_until="networkidle")
    link, box = page.locator(".cite-link > a"), page.locator(".cite-pop")
    link.tap()
    expect(box).to_be_visible()
    place = box.bounding_box()
    assert place["x"] >= 0 and place["x"] + place["width"] <= 375
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("h1").tap()
    expect(box).to_be_hidden()
    phone.close()


def test_the_course_plan_writes_a_request_to_copy(browser):
    errors = []
    slug = "why-is-corporate-training-often-so-bad-and-how-it-could-be-improved"
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{base}/articles/{slug}/", wait_until="networkidle")
    demo = page.locator("[data-demo^='course-plan.js']")
    demo.scroll_into_view_if_needed()
    ask, spaced = demo.locator(".ask"), demo.locator(".lane").nth(1)
    expect = "Please run this course as 5 sessions of 3 hours, one every week: 15 hours of contact in place of 21."
    assert ask.inner_text().startswith(expect) and "other 6 hours" in ask.inner_text()
    sessions, apart, wait = demo.locator("input").all()
    sessions.fill("4")
    apart.fill("2")
    wait.fill("8")
    assert "4 sessions of 3 hours, one every 2 weeks: 12 hours" in ask.inner_text()
    assert "other 9 hours" in ask.inner_text() and "8 weeks after the last session" in ask.inner_text()
    assert spaced.locator("i:visible").count() == 4 and spaced.locator("u:visible").count() == 3
    lefts = spaced.locator("i:visible").evaluate_all("bars => bars.map(bar => parseFloat(bar.style.left))")
    assert [round(left, 1) for left in lefts] == [0, 14.3, 28.6, 42.9]  # weeks 0, 2, 4 and 6 of 14, in percent
    demo.get_by_role("button", name="Copy the request").click()
    demo.get_by_role("button", name="Copied").wait_for()
    assert page.evaluate("navigator.clipboard.readText()") == ask.inner_text()
    page.close()
    assert not errors


def test_r_squared_figures_respond_to_the_reader(browser):
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 375, "height": 800})
    page.add_init_script(STILL)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/articles/avoid-r-squared-to-judge-regression-model-performance/", wait_until="networkidle")
    inked = "c => [...c.getContext('2d').getImageData(0, 0, c.width, c.height).data].some(Boolean)"
    for name in ["build", "swap", "spread", "more-data"]:
        demo = page.locator(f"[data-demo^='r2-{name}.js']")
        demo.scroll_into_view_if_needed()
        demo.locator("canvas").wait_for()
        assert demo.locator("canvas").evaluate(inked), f"r2-{name}.js drew nothing"

    build_it = page.locator("[data-demo^='r2-build.js']")
    build_it.get_by_role("button", name="1. Data").click()
    assert build_it.locator(".readout").inner_text().strip() == "R² = 0.691"  # known before any line is drawn
    build_it.get_by_role("button", name="4. Errors").click()
    assert "y = 2.88 + 0.52x" in build_it.locator(".readout").inner_text()
    assert "Standard error = 1.21" in build_it.locator(".readout").inner_text()
    assert build_it.locator(".split").inner_text().split() == ["Explained", "29.5", "Errors", "13.2"]
    box = build_it.locator("canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.9, box["y"] + box["height"] * 0.8)  # a point far from the rest
    assert "R² = 0.691" not in build_it.locator(".readout").inner_text()
    build_it.get_by_role("button", name="Reset").click()
    assert "R² = 0.691" in build_it.locator(".readout").inner_text()

    swap = page.locator("[data-demo^='r2-swap.js']")
    assert swap.locator("tr.active").inner_text().split() == ["Predict", "y", "from", "x", "0.518", "1.21", "0.691"]
    swap.get_by_role("button").click()
    assert swap.locator("tr.active").inner_text().split() == ["Predict", "x", "from", "y", "1.334", "1.94", "0.691"]

    more = page.locator("[data-demo^='r2-more-data.js']")
    width = "i => i.getBoundingClientRect().width"
    more.locator("input").fill("0")
    few = more.locator(".interval i").evaluate(width)
    more.locator("input").fill("100")
    assert more.locator("output").inner_text() == "300"
    assert more.locator(".interval i").evaluate(width) < few / 4  # 50 times the data: a far narrower interval
    page.close()
    assert not errors


def test_reader_counts_draw_on_articles_and_the_statistics_page(browser):
    """The server counts every hour, today included. A chart ends yesterday; a total adds today so far."""
    chromium, base = browser
    counts = {
        POSTS[0]: [["2026-12-18", 3], ["2026-12-19", 4], ["2026-12-20", 2]],
        "/": [["2026-12-19", 5]],
        "/elsewhere/": [["2026-12-19", 9], ["2026-12-20", 9]],
    }
    stats = build.OUT / "_stats"
    stats.mkdir()
    (stats / "site.json").write_text(json.dumps(counts))

    def opened(day, **options):  # a new session each time: an earlier one's cache may hold an earlier file
        page = chromium.new_page(**options)
        page.clock.set_fixed_time(f"{day}T10:00:00Z")
        return page

    try:
        page = opened("2026-12-20", viewport={"width": 375, "height": 800})
        page.goto(base + POSTS[0])
        readers = page.locator(".readers")
        readers.filter(has_text="9 page views since 18 December 2026").wait_for()  # 3 + 4, and 2 today
        assert readers.locator("svg.spark").count() == 1
        drawn = "Page views per day over the last 2 days, at most 4 a day"  # today is not drawn
        assert readers.locator("svg.spark").get_attribute("aria-label") == drawn
        page.goto(base + "/stats/")
        page.locator(".stats-pages").wait_for()
        rows = page.locator(".stats-pages tbody tr")
        assert rows.count() == (build.OUT / "sitemap.xml").read_text().count("<loc>")  # every page, once
        assert rows.first.inner_text().split()[-1] == "9"  # most read first
        whole = "14 page views on the whole site since 18 December 2026, 2 of them today so far."
        assert whole in page.locator(".stats-total").inner_text()
        assert "elsewhere" not in page.locator(".stats-pages").inner_text()  # only this site's pages
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
        page.close()

        page = opened("2026-12-21")  # the next day, before the server's next count: the 20th is a whole day now
        page.goto(base + POSTS[0])
        page.locator(".readers").filter(has_text="9 page views since 18 December 2026").wait_for()
        assert "over the last 3 days" in page.locator(".readers svg.spark").get_attribute("aria-label")
        page.goto(base + "/stats/")
        page.locator(".stats-pages").wait_for()
        assert "14 page views on the whole site since 18 December 2026." in page.locator(".stats-total").inner_text()
        page.close()

        counts["/"].insert(0, ["2026-01-01", 5])  # more than 180 days of counts: the last 180 show
        (stats / "site.json").write_text(json.dumps(counts))
        page = opened("2026-12-20")
        page.goto(base + POSTS[0])
        page.locator(".readers").filter(has_text="9 page views in the last 180 days").wait_for()
        page.close()
    finally:
        (stats / "site.json").unlink()
        stats.rmdir()


CARD_PICTURES = """(cards) => Promise.all(cards.map(async (card) => {
  const shown = [...card.querySelectorAll("img")].filter((img) => img.offsetParent);
  for (const img of shown) { img.loading = "eager"; await img.decode(); }
  const ink = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
  ink.drawImage(shown[0], 0, 0, 1, 1, 0, 0, 1, 1);  // the picture's corner
  return {
    shown: shown.map((img) => img.className), size: [shown[0].naturalWidth, shown[0].naturalHeight],
    corner: [...ink.getImageData(0, 0, 1, 1).data].slice(0, 3),
    card: getComputedStyle(card).backgroundColor.match(/\\d+/g).slice(0, 3).map(Number),
  };
}))"""


@pytest.mark.parametrize(("mode", "other"), [("dark", "light"), ("light", "dark")])
def test_a_card_shows_the_thumbnail_drawn_for_the_readers_mode_and_downloads_only_that_one(browser, mode, other):
    """The owner asked on 26 December 2026: no dark picture on a white card, nor a white one on a dark card."""
    chromium, base = browser
    page = chromium.new_page(viewport={"width": 768, "height": 1000}, color_scheme=mode)
    fetched = []
    page.on("request", lambda request: fetched.append(request.url))
    page.goto(base + "/articles/", wait_until="networkidle")
    cards = page.locator(".post-card").evaluate_all(CARD_PICTURES)
    assert len(cards) == len(RECIPES)
    for card in cards:
        assert card["shown"] == [f"in-{mode}"] and card["size"] == [WIDE, HIGH]
        # The picture is drawn on the card's own colour, so it has no edge (a JPEG is a few levels off).
        assert all(abs(ink - paper) <= 4 for ink, paper in zip(card["corner"], card["card"], strict=True)), card
    assert sum(f"/thumbnail-{mode}." in url for url in fetched) == len(RECIPES)
    assert not any(f"/thumbnail-{other}." in url for url in fetched)  # slow connections: half the pictures stay away
    page.locator(".mode-switch").click()  # the first click goes to the other mode, and the pictures follow
    assert {tuple(card["shown"]) for card in page.locator(".post-card").evaluate_all(CARD_PICTURES)} == {
        (f"in-{other}",)
    }
    page.close()


@pytest.mark.parametrize(("mode", "other"), [("dark", "light"), ("light", "dark")])
def test_an_articles_own_picture_is_the_one_for_the_readers_mode_and_the_page_is_ready_to_print(browser, mode, other):
    """The picture for the other mode never downloads, so the PDF tool's wait must not count it: it once timed out."""
    chromium, base = browser
    page = chromium.new_page(color_scheme=mode)
    fetched = []
    page.on("request", lambda request: fetched.append(request.url))
    page.goto(base + "/articles/ideal-tooling-required-for-product-improvement-creation/", wait_until="networkidle")
    page.evaluate(SCROLL_THROUGH)
    page.wait_for_function(READY, timeout=10_000)
    shown = (
        "(imgs) => imgs.filter((img) => img.getClientRects().length).map((img) => [img.className, img.naturalWidth])"
    )
    assert page.locator(".prose figure img").evaluate_all(shown) == [[f"in-{mode}", WIDE]]
    assert any(f"/thumbnail-{mode}.png" in url for url in fetched)
    assert not any(f"/thumbnail-{other}.png" in url for url in fetched)
    page.close()
