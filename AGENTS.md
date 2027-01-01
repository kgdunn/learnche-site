# Agent guide for learnche-site

The source of learnche.org: Kevin Dunn's profile, courses, publications and articles. This file is
for AI coding agents and contributors; `CLAUDE.md` only imports it. `README.md` is for the
public: what the site is, how to build it and write for it. Keep it in step when a workflow changes,
and keep the owner's to-dos and the server's details out of it: they go in an issue, or in the
private kgdunn/hetzner-server repository.

## Layout

```
build.py            the whole builder: Markdown + YAML + Jinja2 templates -> _site/
content/posts/      one folder per article: index.md plus its images and demo scripts
content/pages/      other pages: about.md becomes /about/
data/site.yaml      title, menu, links, figure sources, old-URL redirects, CDN versions
data/*.yaml         courses, publications, projects
templates/          Jinja2, StrictUndefined: an optional field is read with .get()
static/css/site.css the one stylesheet; numbered sections, colour tokens for light and dark
static/js/          motion.js (scroll reveal, demos, scroll figures), math.js (KaTeX),
                    run-python.js + python-worker.js (Pyodide), demos/ (home page figure),
                    readers.js (page-view sparklines from /_stats/site.json)
                    article.js (on articles: the bar that shows how far the reader is, the strip of
                    section words under it, and "Cite this article" with a copy button)
                    plot.js (helpers for the articles' figures: scales, least squares, dragging)
                    mode.js (the light/dark switch; keeps the choice under the book's keys)
tools/              import_posts.py (Medium), make_pdfs.py (Chromium), zenodo.py (DOIs),
                    visits.py (hourly on the server: page views, with the book's counter),
                    make_icons.py (the PNG copies of static/favicon.svg),
                    make_thumbnails.py (an article's picture for its card, in dark and in light,
                    from its own figure or from a drawing in thumbnails/)
                    social/ (for a post about an article on another site, never committed output:
                    similarity_card.py draws a picture from six figures, similarity_clip.py a film of a
                    slider being dragged, frame by frame, with ffmpeg)
tests/              pytest; the `browser` marker drives Chromium
```

## Commands

```bash
uv sync --dev
uv run build.py [--drafts] [--serve]          # --drafts: also drafts and future-dated articles
uv run pytest                                 # needs Chromium for the browser tests
uv run pytest -m "not browser"                # without Chromium
uv run ruff check . && uv run ruff format --check .   # two separate gates, as in CI
uv run tools/make_pdfs.py [<slug> ...]        # after a build
uv run tools/make_thumbnails.py [<slug> ...]  # after a build; commit the pictures
```

Chromium: `uv run playwright install chromium`, or set `CHROMIUM` to a browser already
installed (`CHROMIUM=/opt/pw-browsers/chromium` in a Claude Code cloud session).

## How the builder works

- An article's front matter: `title`, `date` (required); `summary`, `tags`, `draft`, `original`,
  `doi`, `doi_version`, `sections` (optional). An article cites `doi`, Zenodo's DOI of all versions, which always
  resolves to the latest (the owner chose that on 30 December 2026); `doi_version` is this version's own, and only
  `tools/zenodo.py` reads it. `sections` is one word for each `##` heading, in order: the strip of
  links along the top of the screen. The author chooses the words; the build fails on a wrong count. A `draft: true` or a future `date` is left out unless `--drafts`.
- An article's card shows its thumbnail, which `tools/make_thumbnails.py` makes once for each mode:
  `thumbnail-dark.png` and `thumbnail-light.png` in the article's folder (`.jpg` for soft shading). The
  builder finds the two by their names. The card carries both, the style sheet shows the one for the
  reader's mode (`--in-dark`, `--in-light`), and `loading="lazy"` keeps the other from downloading. So
  a card never carries a dark picture on a white page, nor a white one on a dark page: the owner asked
  for that on 26 December 2026. A link on another site (`og:image`) shows the dark one. Every article
  has a recipe, and a test fails for one without: a recipe names a figure of the article and the part
  of it to frame, and Chromium draws that part in its finished state, at 16:9 and 1280 px wide, on the
  mode's card colour. Change the figure, then run the tool again. A picture stays under 150 kB.
  A recipe gives its picture one or two colours of the site's palette in the teal's place, so that
  the cards are not all teal: the owner asked for that, and for not every colour in every picture.
  An article with no figure to frame gets a drawing, `tools/thumbnails/<slug>.html`: HTML that fills
  1280 x 720 in the site's colours and says the article's point in the article's own words. The owner
  asked for one in place of a picture that an AI model made, and then for the drawing in the article
  too: a figure there carries both pictures with the classes `in-dark` and `in-light`, as a card does.
- `build.render_markdown` reports the browser features a page needs (`math`, `python`), and the
  base template loads KaTeX or the Python runner only then.
- `![alt](figures:path/to.png)` fetches a file from a repository named in `site.yaml` `sources`
  (raw.githubusercontent.com, cached in `sources/`, which a local checkout there overrides).
- A ` ```python run ` block gets a Run button. The blocks of a page share one Python namespace, and
  a click first runs earlier blocks not yet run. `python-worker.js` began as a copy of
  kgdunn/pid-book `_static/js/run-in-browser-worker.js`: a fix to what the two share goes to both.
  It loads less than the book's: Pyodide's packages compiled to bytecode, and for process-improve
  only what a block's code imports. A package that code asks for out of sight (`ON_DEMAND`) is
  loaded then, and the page's blocks run again from a new namespace. Python downloads only on a
  click of Run: the privacy page says so.
- `<div class="demo" data-demo="x.js">`: `x.js` sits in the article's folder and exports
  `default (element, {still}) => ({start(), stop()})`, or an async function if it reads data first.
  `motion.js` imports it when it first comes into view, and calls `start` / `stop` as it enters and
  leaves the screen. A script that makes a figure's data, with its command, sits beside the data.
  A figure on a canvas draws with `/site-assets/js/plot.js`. The book's tools use the same file
  (kgdunn/pid-book `_static/js/interactive/plot.js`): a change to one copy goes to the other. Every figure plays by itself until the
  reader touches it, and shows its finished state when `still` is true (reduced motion, and the
  PDF). A figure may let the reader give the control away again, as the "Human control" button of
  the article on similarity does: that play is the reader's own request, so it also runs when
  `still` is true. Each article gets its own kind of interaction: do not repeat one trick on every page.
- `<div class="scrolly">` around images: one sticky frame at a time, chosen by scroll position;
  each image's alt text is its caption. In print the frames are laid out as a grid.
- In print, and so in each PDF, figures float as in a typeset book (`site.css` section 10, with
  `make_pdfs.PRINT_LAYOUT`): a figure that does not fit moves to the next page and the text fills
  the space, and a narrow plot sits beside the text. A table stays whole on one page, with the line
  that announces it. A screen rule that sizes figures uses
  `:where()`, so the print rules can override it; a browser test checks. An SVG pattern or a blur
  goes into the PDF as a picture and can make it many MB: draw a texture as paths, and drop a blur in print.
  Safari leaves out a CSS `filter` on a part of an SVG: soft shading is a gradient that fades to nothing.
  A part for the screen alone takes the class `on-screen`, and one for paper alone `print-only`.
- Static assets are linked with `asset('css/site.css')`, which appends a content hash. Every
  script has one: Cloudflare and browsers keep a script for 4 hours, and under an unchanged address
  a reader gets the old one. The builder adds it to a figure's `data-demo`; the Python worker's
  address comes from `data-worker`; `plot.js` gets it through the import map in `base.html`.
- The icon is `static/favicon.svg`. Every page links it, and its two PNG copies: 32 px for a browser
  that takes no SVG icon, 180 px for a phone's home screen. After changing the SVG, run
  `uv run tools/make_icons.py` and commit the copies. The server answers `/favicon.ico` itself, with
  an empty file, so the pages link the icon under `/site-assets/`.
- `pages` in `build()` lists every page in reading order. The sitemap is made from it, and
  `tools/visits.py` counts exactly the sitemap's pages: a new kind of page goes into `pages`.
- A tag at an article's foot links to `/articles/tagged/<tag>/`: the cards of every article with that
  tag, newest first, and all tags below them, each with its count. The owner asked for that on
  26 December 2026. These lists stay out of `pages`: they are links, and the statistics count the
  articles. Spell a tag one way in every article: the build fails when two tags share an address.

## Rules

- Plain HTML, CSS and JavaScript: no framework, no bundler, no npm. Python for the build.
- Every page works on a 375 px phone: the browser tests fail on horizontal overflow.
- A link to another site opens in a new tab: `build.write` adds `target` and `rel`. A link never
  sits inside another link: a card that holds links of its own lets its title's link cover it.
- Light or dark follows the system until the reader uses the switch, which sets `data-theme` on
  `<html>` and stores `mode` and `theme` in `localStorage`: the keys the book at `/pid/` uses, so
  one choice holds on both. Colours come only from the tokens in `site.css`; a canvas figure
  redraws through `plot.js` `redrawOn`, which follows the switch.
- Small text in `--ochre` keeps a contrast of 4.5:1 or more on the light page and on a card, no rounded box takes a
  thick bar down one side, and on a screen a caption and a section's sources end at 36 times their own type size
  (about 78 characters a line), starting where the text starts. A scan of the design found all three; tests hold them.
- Motion is the reader's choice on this site, never the computer's `prefers-reduced-motion`: work
  computers and remote desktops often have that on unasked, and their readers would get a still page
  without knowing that anything plays. So every figure moves by default, and the switch in the header
  stops them all: it stores `motion` = `off` in `localStorage`, the head script sets
  `data-motion="off"` on `<html>`, and `motion.js` hands `still` to every figure. Never read the
  media query in a figure or a style rule: use `still`, or `[data-motion="off"]`. A tool or a test
  that needs the still form sets that key (`make_pdfs.STILL`).
- Where the reader stopped the figures and the page has figures that move, a speech bubble points at the motion
  switch: "For best interpretation, please turn on animations" (the owner's words). It takes no press itself, for
  on a phone it lies over the menu; the next press anywhere, or Escape, puts it away until the browser is closed
  (`sessionStorage`, key `motion-tip`).
- Without JavaScript nothing stays hidden (the head script removes the `js` class if `motion.js`
  has not started within 2.5 s).
- A figure that the reader turns by dragging uses `plot.js` `turnable`, and its style says
  `touch-action: pan-y pinch-zoom`: a finger's sideways drag turns it, and an up-and-down swipe
  scrolls the page. Without the helper a browser takes every drag steeper than 45 degrees for a
  scroll after the figure has twitched, which a reader meets as a figure that sticks. A figure that
  plays by itself must never take a reader's swipe up or down: they may only be scrolling past.
  The one exception is a view that the reader has taken up and can leave again, as the 3D map of
  the article on similarity. Its own play passes through 3D, and that rule holds meanwhile. Once
  the reader has pressed 3D or touched the map, every drag turns it (`every`, with
  `touch-action: pinch-zoom`), and its note says where to swipe to scroll. The owner asked for that
  on 26 December 2026, after a drag straight up, meant to move the plot, had scrolled the page.
  Tests drag with a finger.
- A figure keeps its height while it plays. Safari keeps no place for the reader when something above
  changes height, so a note that goes from one line to two moves the whole page, again and again. A
  note has room for whole lines (`.demo .note`: lines of 1.5rem, and 3rem kept), and in the figures on similarity the tallest
  note so far keeps its room. A figure that knows its notes lists them in `s.notes`, and has the room of the tallest
  from the start. The owner saw the page move on an iPad on 26 December 2026.
- A group that an algorithm found is shown with its doubt. The owner asked for it on 27 December 2026: one run draws
  its borders as facts. The data script of the similarity article finds the groups 500 times more (traits drawn anew,
  other settings, another random order); a border is thicker and darker the more of those runs drew it, and a cloud
  of shading is paler the less often its animal stayed in its group. The same holds for a map from t-SNE, which
  starts at random: the script draws it 60 times more (`runs.json`), the button "Other runs" lays them under the
  map as faint dots, and its note says why the runs differ. That file is fetched on the press, not before.
  The runs arrive one at a time: the markers move to each of the first five, so that a run is seen as a whole map,
  and the other 55 only add their dots. A tap ends that play, and standing still shows them all at once.
- The reader can also step through the runs behind a summary. The owner asked on 28 December 2026 for a slider
  that shows the alternative runs one after another, the earlier borders fading out, so that a fast drag shows
  several at once, and for a line that tells the reader to drag slower and faster; a day later, for the same in
  the shading. Both figures get their buttons, slider, line and fetch from `stepper` in `animals.js`.
  `make_data.py` writes each rerun's borders to `borders.json` (one bit for each edge) and the group that each
  animal is with to `groups.json` (one character for each animal; "-" is a group that the published run does not
  have, drawn gray). Tests check that both add up to the picture of all 500. A figure fetches its file when the
  reader first moves that slider. What a run before drew (`.trail path`, `.shade .past`) removes itself when its
  fade ends. In the shading a tapped animal is followed from run to run, and then nothing fades.
- A heatmap comes with more than one order of its rows. The owner asked for it on 27 December 2026: "A heatmap
  should not just be one default reordering if it can tell a different story with another". In the similarity
  article the rows and columns slide to the new order in 2.16 s (the owner asked for a fifth slower than the first
  trial), and a row starts later the lower its new place. It is drawn on a canvas, with every edge rounded to a
  pixel of the screen: 10 000 moving cells are too many for an SVG. A cell names its two items on a tap or under
  the mouse; a mouse that lies still while the page scrolls under it joins nothing. The reader also ticks which of
  the 16 traits count (the tick boxes are open from the start: the owner asked on 28 December 2026, so that readers
  find them): the colors and every order follow, and the clustered order is then computed in the page
  (`clustered`, average linkage). With all 16 it is the order of the data script, as the tree of way 10 has it.
  A drag reads pair after pair, with a mouse or a finger: the owner asked for it on 27 December 2026. It uses
  `turnable`, which hands on where the pointer is. A finger's sideways drag always reads; once a pair is shown,
  every drag does, the note says where to scroll, and a tap beside the cells lets go. The rows wait for the drag's end.
- A way that is ranked takes its rank from a source, never from taste. The owner asked on 28 December 2026 for a
  rank in the table that opens the similarity article. Its letters follow the ranking for categories of J. Mackinlay
  (1986, figure 15: position, color hue, texture, connection, containment, density, color saturation, shape, and area
  near the end); labels and animation are not in it and take "-". The note under the table says so, and that the
  order was reasoned and not tested as a whole. A table of four columns is set smaller and closer on a phone
  (`.prose > table:has(th:nth-child(4))`), so that it still fits 375 px in a wide font.
- A label shows similarity only when it says how alike. The owner saw on 28 December 2026 that a popup which names
  one item shows none. In the similarity article the popup of the way "labels" (and of the last figure while its
  labels are on) also names the three animals most like its own, with the traits they share, and counts those that
  are as close as the third and not named: in these data most thirds are tied. The sentence wraps inside a set
  width (`.zoo .tag .kin`), and a popup that fits neither above nor below its marker takes the side on which it
  leaves the map least. A button that changes the method as well as the view says so: "2D (t-SNE)", "3D (PCA)".
- A name on a map lies beside its marker, never on it, and a cluster gets one label. The owner sent a picture of 45
  names lying on the markers of the last figure (28 December 2026). There `label()` sets each name in the place
  around its marker that covers the fewest markers and names, and leaves out a name that still covers something.
  With proximity on, the seven groups carry their names, and only the animals that fewer than half of the reruns
  keep in their group carry a name of their own.
- Nothing drawn past the edge of a map may take a press meant for the controls under it: the clouds of the shading
  do not take presses (`.zoo .shade { pointer-events: none }`). They lay over three switches of the last figure.
- A slider is drawn by `site.css`, not by the system: a thin track and a round thumb in the accent color, alike in
  every browser and on every device. The owner asked for that on 28 December 2026, after a browser had shown its own
  gray bar with a square thumb. Each engine has its own names for the track and the thumb, and a rule that lists both
  is void in both: so each part has two rules, which must say the same; a test checks. Sizes and colors are set once,
  on the slider, as custom properties; the track's color is a plain token (`--rail`), which an older phone shows too. The track has one color on both sides of the thumb: a figure that plays moves
  its slider without an event, and a filled part would need a script to follow it. The focus ring goes around the
  thumb. The tests see Chromium only: after a change to these rules, look at a slider in Firefox and in Safari too.
- A slider of a figure says what it does for as long as the reader holds it: its `data-hint`, which `motion.js`
  shows above the thumb and over the page, so nothing moves for it. After 4 s it makes way for the figure under
  it. The owner asked for this on every article on 27 December 2026; a test fails for a slider without the line.
  The line says what moves, or what to watch. It never gives away an answer that the figure asks the reader for.
- A part of a figure never takes the attribute `data-reveal`: that is the page's fade on scroll, and a part made
  after the page loaded is never faded in. A button of the product game was invisible that way; a test checks.
- A number that a figure quotes from a simulation is counted once and written into the script, beside the function
  that counts it, and a test runs that function and compares: the two players of the product game (`typical`) take
  a slow phone half a second. The players are compared, not ranked: the note gives both the half of the games
  where they differ little and the nine in ten where they differ much.
- A figure is built when the reader first sees it, and is then several times as tall as the line
  that kept its place. `motion.js` builds it at its old height and lets it go in one step: where its
  top is above the screen, the page scrolls by as much as it grew. Without that, a reader who jumped
  to a late section and scrolled back up saw the text jump about 600 px at every figure.
- The strip of section words is fixed to the screen, so it takes no room in the page, and shows only
  where every word fits on one line. Its links jump, they do not glide: a glide would pass every
  figure on the way, and each would download its script.
- Many readers have a slow connection. A page downloads nothing large before the reader asks:
  Python on a click of Run, and a film on a press of play (`preload="none"`, a `poster`, no
  `autoplay`, under 4 MB; a test checks). A caption says what a film costs to download.
- Articles keep the author's wording. Changes to an imported article are limited to notation,
  formatting, and additions that are plainly additive (an interactive figure, a runnable block).
- A section's references go at its end, in `<p class="sources">`: smaller text, each reference with
  its DOI as the link (`<a class="doi">`). Look a DOI up; never write one from memory. Cite
  sparingly: what covers several sections goes once, as "General references", at the article's end.
- `tools/import_posts.py` never overwrites a post folder without `--force`: imported posts carry
  hand edits.
- A printed number in a runnable block is echoed in a comment (`# 0.691`), and it must be what
  the code prints.
- The site's writing is "articles", at `/articles/<slug>/`: never "blog", in addresses or in the
  site's own text; a test checks.
- No em-dashes (U+2014) anywhere; a test checks content and data. Dates are written day first:
  20 December 2026. Say "Python code", never "the Python".
- Never name a competing product in commits, pull requests or issues.
- Never commit secrets, `uv.lock`, `_site/` or `sources/`, nor the server's address: the workflow
  reads it from the `LEARNCHE_DEPLOY_HOST` secret. A sandbox DOI (`10.5072/...`) never
  reaches the site; a test checks.
- Deploy: the server's site root also holds `/pid/`, the course wikis and `/ulendo/`, deployed
  from other repositories. The workflow adds files at the root and deletes only inside folders
  this repository builds. Never add `--delete` at the root. `static/` is published as
  `/site-assets/`, because the server's `/static/` holds the wikis' styles. A new top-level
  folder must not be one the server already has: `test_build.py` lists them, and fails on a clash.

## Tests and CI

`.github/workflows/site.yml` runs lint, the tests, the build and the PDFs on every pull request;
on `main` and daily it also deploys. A new feature comes with a test in `tests/`: builder rules
in `test_build.py`, tools in `test_tools.py`, anything that needs a browser marked `browser`.

A page of the tests or the tools gets its outside files (KaTeX, Pyodide, Plotly) through
`make_pdfs.steady`: each file is downloaded once a run and tried three times. On 28 December 2026 a CDN
that did not answer for a minute failed seven tests and stopped a deploy. Open a test's page with the
`browser` fixture, and give a new tool's page to `steady`.

## License

Everything, code included, is CC BY-SA 4.0 (`LICENSE`), as the book is. Code copied from
another project must allow that.

## Git

Work on a branch and open a pull request into `main`. Merge it once CI is green.

Take up an issue or a pull request only when `kgdunn` opened it (agent sessions open them under
that account too). The repository is public: leave the ones that others open alone, and do not
reply to them, unless the owner asks.
