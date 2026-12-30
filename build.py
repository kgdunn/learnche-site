"""Build learnche.org from Markdown and YAML into _site/.

    uv run build.py            # the site as it will be published
    uv run build.py --drafts   # also drafts, and posts dated in the future
    uv run build.py --serve    # build, then serve it on http://localhost:8000

A post is a folder, content/posts/<slug>/, holding index.md and anything the post
uses (images, demo scripts). Everything in the folder is copied next to the page.
"""

import argparse
import datetime as dt
import functools
import hashlib
import html
import http.server
import re
import shutil
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.utils import format_datetime
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markupsafe import Markup, escape
from mdit_py_plugins.anchors import anchors_plugin
from mdit_py_plugins.attrs import attrs_block_plugin, attrs_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

ROOT = Path(__file__).parent
OUT = ROOT / "_site"
DEMO = re.compile(r'data-demo="([\w.-]+\.js)"')  # an article's interactive figure: a script in its folder
SITE = yaml.safe_load((ROOT / "data/site.yaml").read_text())
WORDS_PER_MINUTE = 230


@dataclass
class Post:
    slug: str
    title: str
    date: dt.date
    summary: str
    html: str
    tags: list[str]
    image: str | None  # the card shown when the post is shared, relative to the post
    original: dict | None  # where it first appeared: {"site": "Medium", "url": ...}, the url optional
    words: int
    draft: bool
    doi: str | None  # of all versions on Zenodo; tools/zenodo.py writes it, and doi_version, into the front matter
    # The strip along the top of the screen: (a heading's id, its one word). Empty: the article has no strip.
    sections: list[tuple[str, str]] = field(default_factory=list)
    # The card's picture, one file for each mode: {"dark": "thumbnail-dark.png", "light": "thumbnail-light.png"}.
    thumbnails: dict[str, str] = field(default_factory=dict)

    @property
    def url(self) -> str:
        return f"/articles/{self.slug}/"

    @property
    def minutes(self) -> int:
        return max(1, round(self.words / WORDS_PER_MINUTE))


def split_front_matter(text: str) -> tuple[dict, str]:
    """Return the YAML header between the first two '---' lines, and the Markdown after it."""
    if not text.startswith("---\n"):
        return {}, text
    head, _, body = text[4:].partition("\n---\n")
    return yaml.safe_load(head) or {}, body


def download(url: str, waits: tuple[float, ...] = (1, 3, 9, 27)) -> bytes:
    """The bytes at a URL. A busy server is asked again after each wait; one that has no such file is not."""

    def ask() -> bytes:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.read()

    for wait in waits:
        try:
            return ask()
        except OSError as error:  # HTTPError and URLError are both an OSError
            if isinstance(error, urllib.error.HTTPError) and error.code < 500 and error.code != 429:
                raise
            print(f"{url}: {error}; asking again in {wait} s")
            time.sleep(wait)
    return ask()


def fetch_source(name: str, path: str) -> Path:
    """A file from another repository named in site.yaml `sources`, e.g. figures:doe/cube.png.

    A checkout (or symbolic link) at sources/<name> wins, so a figure not yet pushed still
    builds. Otherwise the file is downloaded once from GitHub and kept in sources/.
    """
    local = ROOT / "sources" / name / path
    if not local.exists():
        url = f"https://raw.githubusercontent.com/{SITE['sources'][name]}/HEAD/{path}"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(download(url))
    return local


def render_image(self, tokens, idx, options, env) -> str:
    """Images load lazily; a `figures:path` source is fetched and copied next to the page."""
    token = tokens[idx]
    name, colon, path = token.attrGet("src").partition(":")
    if colon and name in SITE["sources"]:
        file = fetch_source(name, path)
        shutil.copy2(file, env["out"] / file.name)
        token.attrSet("src", file.name)
    token.attrSet("loading", "lazy")
    token.attrSet("decoding", "async")
    return RendererHTML.image(self, tokens, idx, options, env)


def render_fence(self, tokens, idx, options, env) -> str:
    """A ```python run block gets a Run button in the browser (static/js/run-python.js)."""
    html = RendererHTML.fence(self, tokens, idx, options, env)
    if "run" in tokens[idx].info.split()[1:]:
        env["features"].add("python")
        return f'<div class="run-python">{html}</div>\n'
    return html


def pygments_highlight(code: str, lang: str, _attrs: str) -> str:
    try:
        lexer = get_lexer_by_name(lang)
    except ClassNotFound:
        return ""  # markdown-it then escapes the code itself
    return highlight(code, lexer, HtmlFormatter(nowrap=True))


@functools.cache
def markdown() -> MarkdownIt:
    md = (
        MarkdownIt("commonmark", {"html": True, "typographer": True, "highlight": pygments_highlight})
        .enable(["table", "strikethrough"])
        .disable("replacements")  # keep smart quotes, but never turn "--" into a dash
        .use(dollarmath_plugin, allow_space=False, allow_digits=False)  # "$5 and $10" is not math
        .use(footnote_plugin)
        .use(attrs_plugin)
        .use(attrs_block_plugin)
        .use(anchors_plugin, min_level=2, max_level=3, permalink=True, permalinkSymbol="#")
    )
    md.add_render_rule("image", render_image)
    md.add_render_rule("fence", render_fence)
    return md


def render_markdown(text: str, out: Path) -> tuple[str, set[str]]:
    """Markdown to HTML. Also returns which browser features the page needs: math, python."""
    out.mkdir(parents=True, exist_ok=True)
    env = {"out": out, "features": set()}
    html = markdown().render(text, env)
    if 'class="math' in html:
        env["features"].add("math")
    return html, env["features"]


def first_paragraph(text: str, limit: int = 220) -> str:
    paragraphs = (html.unescape(re.sub(r"<[^>]+>", "", p)).strip() for p in re.findall(r"<p>(.*?)</p>", text, re.S))
    text = next((p for p in paragraphs if p), "")  # skip a paragraph that holds only an image
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def load_posts(include_drafts: bool) -> tuple[list[Post], dict[str, set[str]]]:
    """Every post due today or earlier, newest first. Copies each post's folder into _site/."""
    today = dt.datetime.now(dt.UTC).date()
    posts, features = [], {}
    for source in sorted((ROOT / "content/posts").glob("*/index.md")):
        meta, text = split_front_matter(source.read_text())
        date, draft = meta["date"], bool(meta.get("draft"))
        if (draft or date > today) and not include_drafts:
            continue
        out = OUT / "articles" / source.parent.name
        shutil.copytree(source.parent, out, ignore=shutil.ignore_patterns("*.md"))
        html, needs = render_markdown(text, out)
        # A figure's script, like a file of static/, gets a hash of its content in its address.
        html = DEMO.sub(lambda found, at=source.parent: f'data-demo="{found[1]}?v={digest(at / found[1])}"', html)
        # tools/make_thumbnails.py leaves the card's picture in the folder, once for each mode.
        made = sorted(source.parent.glob("thumbnail-*.*"))
        thumbnails = {file.stem.removeprefix("thumbnail-"): file.name for file in made}
        post = Post(
            slug=source.parent.name,
            title=meta["title"],
            date=date,
            summary=meta.get("summary") or first_paragraph(html),
            html=html,
            tags=meta.get("tags", []),
            image=meta.get("image")
            or thumbnails.get("dark")
            or next(iter(re.findall(r'<img src="([^"]+)"', html)), None),
            original=meta.get("original"),
            words=len(re.sub(r"<[^>]+>", " ", html).split()),
            draft=draft or date > today,
            doi=meta.get("doi"),
            sections=section_links(meta.get("sections", []), html, source.parent.name),
            thumbnails=thumbnails,
        )
        posts.append(post)
        features[post.slug] = needs
    return sorted(posts, key=lambda p: p.date, reverse=True), features


def section_links(words: list[str], html: str, slug: str) -> list[tuple[str, str]]:
    """The front matter's `sections`, one word for each `##` heading in order, paired with the headings' ids."""
    ids = re.findall(r'<h2 id="([^"]+)"', html)
    if words and (len(words) != len(ids) or any(len(str(word).split()) != 1 for word in words)):
        raise ValueError(f"{slug}: `sections` takes one word for each of the {len(ids)} `##` headings, and has {words}")
    return list(zip(ids, map(str, words), strict=True)) if words else []


def day_month_year(date: dt.date) -> str:
    return f"{date.day} {date:%B %Y}"  # 30 July 2026, never July 30, 2026


# static/ is published as /site-assets/: the server's /static/ holds the course wikis' styles.
ASSETS = "site-assets"


@functools.cache
def digest(file: Path) -> str:
    """A short hash of a file's content, for its address: a changed file then has a new address.

    The site's scripts are kept for 4 hours, at Cloudflare and in the reader's browser. Under an
    address that stays the same, a reader would get yesterday's script with today's page."""
    return hashlib.sha256(file.read_bytes()).hexdigest()[:10]


def asset_url(path: str) -> str:
    """URL of a file in static/, with a content hash so a changed file is never served stale."""
    return f"/{ASSETS}/{path}?v={digest(ROOT / 'static' / path)}"


def tag_url(tag: str) -> str:
    """The page that lists a tag's articles: "data science" is at /articles/tagged/data-science/."""
    return f"/articles/tagged/{re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')}/"


def by_tag(posts: list[Post]) -> list[tuple[str, list[Post]]]:
    """Each tag with its articles, newest first; the tag on the most articles comes first."""
    tagged: dict[str, list[Post]] = {}
    for post in posts:
        for tag in post.tags:
            tagged.setdefault(tag, []).append(post)
    addresses = {tag_url(tag) for tag in tagged}
    if len(addresses) < len(tagged) or any(post.url in addresses or post.slug == "tagged" for post in posts):
        raise ValueError("two tags, or a tag and an article, share an address: spell a tag one way everywhere")
    return sorted(tagged.items(), key=lambda item: (-len(item[1]), item[0]))


def templates() -> Environment:
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html", "xml"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["date"] = day_month_year
    env.filters["tag_url"] = tag_url
    # A title's "this/that" may break after its slash: on a 390 px phone it broke inside the last word.
    env.filters["breaks"] = lambda title: Markup(str(escape(title)).replace("/", "/<wbr>"))
    # A feed reader has no style sheet to hide the picture of the other mode: it gets the light one alone.
    env.filters["one_mode"] = lambda html: re.sub(r'<img class="in-dark"[^>]*>\s*', "", html)
    env.filters["rfc3339"] = lambda d: f"{d:%Y-%m-%d}T00:00:00Z"
    env.filters["rfc2822"] = lambda d: format_datetime(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC))
    env.globals.update(site=SITE, asset=asset_url, now=dt.datetime.now(dt.UTC))
    return env


# A link to another site, without a target of its own: it gets one, to open in a new tab.
OTHER_SITE = re.compile(r'<a (?![^>]*\btarget=)([^>]*?\bhref="https?://(?!(?:www\.)?learnche\.org[/"])[^"]*")')


def write(path: str, html: str) -> None:
    if path.endswith(".html"):
        html = OTHER_SITE.sub(r'<a \1 target="_blank" rel="noopener"', html)
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html)


def build(include_drafts: bool = False) -> list[Post]:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "static", OUT / ASSETS)
    env = templates()
    data = {
        name: yaml.safe_load((ROOT / f"data/{name}.yaml").read_text())
        for name in ("courses", "publications", "projects")
    }
    posts, features = load_posts(include_drafts)

    sources = sorted((ROOT / "content/pages").glob("*.md"))
    extra = [(source, *split_front_matter(source.read_text())) for source in sources]
    # Every page, in reading order: the sitemap lists them, and the statistics count them.
    pages = [
        {"url": "/", "title": "Home"},
        {"url": "/articles/", "title": "Articles"},
        *({"url": post.url, "title": post.title, "date": post.date} for post in posts),
        {"url": "/courses/", "title": "Courses"},
        {"url": "/publications/", "title": "Publications and talks"},
        *({"url": f"/{source.stem}/", "title": meta["title"]} for source, meta, _ in extra),
        {"url": "/stats/", "title": "Statistics"},
    ]

    def page(template: str, path: str, url: str, **context) -> None:
        context.setdefault("features", set())
        write(path, env.get_template(template).render(url=url, **data, **context))

    page("home.html", "index.html", "/", posts=posts[:3], title=None, description=SITE["description"])
    page(
        "articles.html",
        "articles/index.html",
        "/articles/",
        posts=posts,
        title="Articles",
        description=SITE["articles_description"],
    )
    # A tag at the foot of an article links to the list of the articles that carry it. These lists are left
    # out of `pages`: the sitemap and the statistics name the pages that have something to read.
    tags = by_tag(posts)
    for tag, group in tags:
        about = f"The articles on {SITE['title']} tagged {tag}."
        page(
            "tagged.html",
            f"{tag_url(tag)[1:]}index.html",
            tag_url(tag),
            tag=tag,
            posts=group,
            tags=tags,
            total=len(posts),
            title=f"Articles tagged {tag}",
            description=about,
        )
    for i, post in enumerate(posts):  # newest first
        page(
            "post.html",
            f"articles/{post.slug}/index.html",
            post.url,
            post=post,
            newer=posts[i - 1] if i else None,
            older=posts[i + 1] if i + 1 < len(posts) else None,
            title=post.title,
            description=post.summary,
            features=features[post.slug],
        )
    page("courses.html", "courses/index.html", "/courses/", title="Courses", description=SITE["courses_description"])
    page(
        "publications.html",
        "publications/index.html",
        "/publications/",
        title="Publications and talks",
        description=SITE["publications_description"],
    )
    for source, meta, text in extra:
        html, needs = render_markdown(text, OUT / source.stem)
        page("page.html", f"{source.stem}/index.html", f"/{source.stem}/", body=html, features=needs, **meta)
    stats = {"title": "Statistics", "description": SITE["stats_description"]}
    page("stats.html", "stats/index.html", "/stats/", pages=pages, **stats)
    lost = {"title": "Page not found", "description": "This page does not exist."}
    page("404.html", "404.html", "/404.html", posts=posts[:3], **lost)
    for old, new in SITE["redirects"].items():  # pages of the old site, so old links keep working
        page("redirect.html", old, new, title="Moved", description="This page has moved.", target=new)
    page("feed.xml", "feed.xml", "/feed.xml", posts=posts[:20])
    page("sitemap.xml", "sitemap.xml", "/sitemap.xml", pages=pages)
    return posts


def serve(port: int = 8000) -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=OUT)
    print(f"Serving _site/ on http://localhost:{port} (Ctrl+C stops)")
    http.server.ThreadingHTTPServer(("localhost", port), handler).serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--drafts", action="store_true", help="include drafts and posts dated in the future")
    parser.add_argument("--serve", action="store_true", help="serve _site/ on localhost after building")
    args = parser.parse_args()
    built = build(include_drafts=args.drafts)
    print(f"Built {len(built)} posts into {OUT.relative_to(ROOT)}/")
    if args.serve:
        serve()
