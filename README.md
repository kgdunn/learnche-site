# learnche.org

The source of [learnche.org](https://learnche.org): Kevin Dunn's profile, courses, publications
and articles on process improvement, designed experiments and latent-variable methods.

The site is plain HTML, CSS and JavaScript, made by one small Python builder (`build.py`). Articles
are Markdown, with equations, figures, code that runs in the browser and interactive figures.
Each article also gets a PDF. The book [Process Improvement using Data](https://learnche.org/pid)
and the old course pages live on the same domain but come from other repositories.

## Build it

With [uv](https://docs.astral.sh/uv/):

```bash
uv sync --dev
uv run build.py --drafts --serve    # http://localhost:8000, drafts and future articles included
uv run pytest                       # the checks the pull request runs
```

## Write an article

1. Make a folder `content/posts/<slug>/`. The slug becomes the address, `/articles/<slug>/`.
2. Put `index.md` in it, with its images, and start it with:

   ```markdown
   ---
   title: Running a model backwards for design
   date: 2027-01-15
   summary: One sentence for the list of articles and for link previews.
   tags: [designed experiments, PLS]
   draft: true
   ---
   ```

   Optional: `sections: [Power, Precision, Prediction]`, one word for each `##` heading. Readers then
   get those words along the top of the screen as links to the sections, where they fit on one line.

   Each tag at the foot of the article links to the list of every article with that tag, so spell
   a tag as the other articles do.

   The article's card in the list shows a thumbnail, drawn once for dark mode and once for light:
   add a recipe for the article in `tools/make_thumbnails.py`, which names one of its figures, then
   run the tool and commit the two pictures. An article with no figure gets a small drawing in
   `tools/thumbnails/`. A link to the article on another site shows the dark picture.

3. Preview it, then remove `draft: true`.
4. Open a pull request. Once it merges, the site is published. An article with a future `date`
   waits: the site is rebuilt every morning, and the article appears on that day.

What an article can hold:

| Write | Readers get |
|---|---|
| `$x_i$`, and `$$ ... $$` on lines of their own | Typeset equations |
| `![Caption](figures:least-squares/fit.png)` | A figure from [kgdunn/figures](https://github.com/kgdunn/figures), fetched at build time |
| A code block that opens with ` ```python run ` | A Run button: the code runs in the browser, with `process-improve` installed |
| `<div class="scrolly">` around several images | A figure that changes frame on scrolling; each alt text is its caption |
| `<div class="demo" data-demo="my-demo.js">` | An interactive figure from a JavaScript file in the article's folder |
| `[^1]` and `[^1]: The note.` | Footnotes |

The R-squared article uses each of these. `AGENTS.md` has the rules an interactive figure follows.

## Other content

- Profile: `content/pages/about.md`. Courses, publications and projects: `data/*.yaml`.
- Menu, footer links and redirects from the old site's addresses: `data/site.yaml`.
- Articles from Medium: `uv run tools/import_posts.py medium https://kgdunn.medium.com/feed`. It
  skips articles already here, so edits made here are kept.
- A picture and a film for a post about "How to visualize similarity?" on another site:
  `uv run tools/social/similarity_card.py` and `uv run tools/social/similarity_clip.py` (about 5 minutes; needs
  ffmpeg). Both draw from the local build, so run `uv run build.py` first. What they make is not committed.
- A DOI for an article: `tools/zenodo.py` reserves one on Zenodo and writes it into the article (`--reserve`):
  `doi:` is the DOI of all versions, which the page cites and which always resolves to the latest, and
  `doi_version:` is this version's own. It uploads the PDF that CI printed (`--pdf`), and publishes the draft once it is
  checked (`--publish`). With the PDF goes the article's source as a zip: its text, and the data and
  the code of its figures, as committed. It needs a Zenodo token in `ZENODO_TOKEN`; `--dry-run` shows what it would
  send, and `--sandbox` rehearses on sandbox.zenodo.org.

## Publishing

`.github/workflows/site.yml` builds and tests every pull request. On `main`, and every morning, it
also copies the site to the server with `rsync`, over a key that can write only into the site's
folder. It deletes only inside the folders this repository builds, so it never touches `/pid/`,
the course pages or anything else another repository publishes. To undo a change, revert it on
`main`: the workflow publishes the version before.

## License

Everything here, code, text and figures, is licensed
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as the book is: see `LICENSE`.
