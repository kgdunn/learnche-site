# learnche.org

The website of Kevin Dunn: writing, courses, publications and a profile. Plain HTML, CSS and
JavaScript, built from Markdown and YAML by one Python file, `build.py`.

```bash
uv sync --dev                     # once
uv run build.py --serve           # build into _site/ and serve it on http://localhost:8000
uv run build.py --drafts --serve  # the same, with drafts and articles dated in the future
uv run pytest                     # tests; the browser ones need Chromium: uv run playwright install chromium
```

## Writing an article

An article is a folder, `content/posts/<slug>/`, holding `index.md` and anything it uses. The
folder name is the URL: `/blog/<slug>/`.

```markdown
---
title: Avoid R-squared to judge regression model performance
date: 2026-12-20        # a future date publishes the article on that day
summary: One sentence for the list of articles and for sharing.  # optional: else the first paragraph
tags: [regression, metrics]
draft: true             # optional: built only with --drafts
original: {site: Medium, url: "https://..."}  # optional: where it first appeared
doi: 10.5281/zenodo.123 # written by tools/zenodo.py
---
```

What the Markdown can hold, beyond the usual:

| You write | You get |
|---|---|
| `$x_i$`, and `$$ ... $$` on lines of their own | Equations, set by KaTeX |
| `![Caption](figures:least-squares/fit.png)` | A figure from the kgdunn/figures repository (also `pid:` and `process-improve:`; see `data/site.yaml`) |
| A code block opened with ` ```python run ` | A Run button: the code runs in the reader's browser (Pyodide), numpy, pandas, Plotly and process-improve included |
| `<div class="scrolly">` around several images | One sticky figure whose frames change as the reader scrolls; each image's alt text is its caption |
| `<div class="demo" data-demo="my-demo.js">` | An interactive figure: a JavaScript module in the article's folder, exporting `default (element, {still}) => ({start(), stop()})`. It runs only while on screen |

Figures, demos, equations and code blocks rise into view as the reader scrolls. Readers who ask
their system for reduced motion get none of it, and without JavaScript everything is visible.

Articles from Medium: `uv run tools/import_posts.py medium https://kgdunn.medium.com/feed`.

## Publishing

Merging to `main` publishes: `.github/workflows/site.yml` tests, builds, prints every article to
PDF and copies the site to the server. It also runs daily, for articles dated in the future. It
adds and replaces files at the site root but deletes only inside the folders it builds, because
the root also holds the book (`/pid/`), the course wikis and `/ulendo/`.

It needs three repository secrets, the same kind as the book's: `LEARNCHE_SSH_KEY` (a private
key that the server restricts to rsync into the site folder), `LEARNCHE_SSH_USER` (`deploy`) and
`LEARNCHE_KNOWN_HOSTS`. Without them, the deploy steps are skipped.

## A DOI for an article

`tools/zenodo.py` archives an article's PDF on Zenodo, which gives it a DOI:

```bash
uv run tools/zenodo.py <slug> --dry-run   # what would be sent
uv run tools/zenodo.py <slug> --sandbox   # rehearse on sandbox.zenodo.org (ZENODO_SANDBOX_TOKEN)
uv run tools/zenodo.py <slug>             # reserve the DOI, upload the PDF; a draft to check
uv run tools/zenodo.py <slug> --publish   # publish: permanent
```

The DOI is written into the article's front matter: commit it, and the page shows it in its
"Cite this article" box, the PDF carries it, and Google Scholar's tags include it.

## Layout

```
build.py            the builder
content/posts/      articles, one folder each
content/pages/      other pages: about.md becomes /about/
data/               site.yaml (title, menu, links, redirects), courses, publications, projects
templates/          Jinja2 templates
static/             css/site.css, js/ (motion, math, the Python runner, the home page's figure)
tools/              import_posts.py, make_pdfs.py, zenodo.py
```

Text and figures are licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
