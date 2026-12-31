"""The tools: the Medium import, the Zenodo record, the PDF of an article, and the reader counts."""

import datetime as dt
import io
import json
import os
import re
import struct
import subprocess
import zipfile

import pytest

import build
from tools import import_posts, make_pdfs, make_thumbnails, visits, zenodo
from tools.social import similarity_card, similarity_clip

FEED = """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item>
<title>Avoid R-squared</title>
<link>https://medium.com/data-science/avoid-r-squared-5c2bc53c8e2e?source=rss</link>
<pubDate>Mon, 05 Apr 2021 10:00:00 GMT</pubDate>
<category>regression-models</category>
<content:encoded><![CDATA[
<h3>Avoid R-squared</h3><h4>Notes from Industry</h4><h4>R-squared is misleading</h4>
<p>R² is a ratio \u2014 not a metric.\u00a0Really.</p>
<figure><img src="https://cdn-images-1.medium.com/max/800/1*a.png"><figcaption>A fit [own work]</figcaption></figure>
<h3>Why</h3><p>Because.</p>
<p><a href="https://x">Avoid R-squared</a> was originally published in Towards Data Science.</p>
<img src="https://medium.com/_/stat?event=post" width="1" height="1">
]]></content:encoded></item></channel></rss>"""


@pytest.fixture
def imported(tmp_path, monkeypatch):
    """Import FEED into a temporary posts folder, with image downloads replaced by a stub."""
    downloads = []
    monkeypatch.setattr(import_posts, "POSTS", tmp_path)
    monkeypatch.setattr(import_posts, "fetch", lambda url: downloads.append(url) or b"png")
    feed = tmp_path / "feed.xml"
    feed.write_text(FEED)
    import_posts.import_medium(str(feed), force=False)
    return tmp_path / "avoid-r-squared", downloads


def test_medium_article_becomes_markdown_with_front_matter(imported):
    folder, downloads = imported
    meta, text = build.split_front_matter((folder / "index.md").read_text())
    assert meta == {
        "title": "Avoid R-squared",
        "date": dt.date(2021, 4, 5),
        "summary": "R-squared is misleading",  # the last opening h4; the column label is dropped
        "tags": ["regression models"],
        "original": {"site": "Medium", "url": "https://medium.com/data-science/avoid-r-squared-5c2bc53c8e2e"},
    }
    assert "R² is a ratio - not a metric. Really." in text  # no em-dash, no non-breaking space
    assert "## Why" in text and "Avoid R-squared</h" not in text
    assert "originally published" not in text and "_/stat" not in text
    assert "![A fit own work](figure-01.png)" in text and "<figcaption>A fit [own work]</figcaption>" in text
    assert (folder / "figure-01.png").read_bytes() == b"png"
    assert downloads == ["https://miro.medium.com/v2/resize:fit:800/1*a.png"]


def test_medium_import_never_overwrites_a_post_unless_forced(imported):
    folder, _ = imported
    (folder / "index.md").write_text("hand edited")
    import_posts.import_medium(str(folder.parent / "feed.xml"), force=False)
    assert (folder / "index.md").read_text() == "hand edited"
    import_posts.import_medium(str(folder.parent / "feed.xml"), force=True)
    assert (folder / "index.md").read_text() != "hand edited"


def post(**changes) -> build.Post:
    fields = dict(
        slug="a-post",
        title="A post",
        date=dt.date(2026, 12, 20),
        summary="Q & A",
        html="",
        tags=["doe"],
        image=None,
        original=None,
        words=100,
        draft=False,
        doi=None,
    )
    return build.Post(**(fields | changes))


def test_zenodo_record_links_the_article_and_where_it_first_appeared():
    original = {"site": "Medium", "url": "https://medium.com/x"}
    record = zenodo.metadata(post(original=original), {"original": original})
    assert record["creators"] == [{"name": "Dunn, Kevin", "orcid": build.SITE["orcid"]}]
    assert record["license"] == "cc-by-sa-4.0" and record["publication_date"] == "2026-12-20"
    assert (
        record["description"].startswith("<p>Q &amp; A</p>")
        and "The zip file is the article's source" in record["description"]
    )
    assert [(r["relation"], r["identifier"]) for r in record["related_identifiers"]] == [
        ("isIdenticalTo", f"{build.SITE['url']}/articles/a-post/"),
        ("isVariantFormOf", "https://medium.com/x"),
    ]


def test_zenodo_metadata_of_an_article_first_published_without_an_address():
    original = {"site": "LinkedIn"}
    record = zenodo.metadata(post(original=original), {"original": original})
    assert [link["relation"] for link in record["related_identifiers"]] == ["isIdenticalTo"]


def test_zenodo_dois_go_at_the_end_of_the_front_matter(tmp_path):
    source = tmp_path / "index.md"
    source.write_text("---\ntitle: A post\ndate: 2026-12-20\n---\n\nText with --- inside.\n")
    zenodo.write_doi(source, "10.5281/zenodo.122", "10.5281/zenodo.123")
    meta, body = build.split_front_matter(source.read_text())
    assert (meta["doi"], meta["doi_version"]) == ("10.5281/zenodo.122", "10.5281/zenodo.123")
    assert body == "\nText with --- inside.\n"


@pytest.fixture
def draft(monkeypatch, tmp_path):
    """A small article, and a Zenodo that only notes what it is sent: nothing leaves the machine."""
    source = tmp_path / "content/posts/a-post/index.md"
    source.parent.mkdir(parents=True)
    source.write_text("---\ntitle: A post\ndate: 2026-12-20\n---\n\nText.\n")
    # The article's figure, the script of the site that it imports, one that it does not, and the license
    (source.parent / "figure.js").write_text('import { scale } from "/site-assets/js/plot.js";\n')
    (source.parent / "make_data.py").write_text('"""uv run make_data.py"""\n')
    (tmp_path / "static/js").mkdir(parents=True)
    (tmp_path / "static/js/plot.js").write_text("export const scale = 1;\n")
    (tmp_path / "static/js/motion.js").write_text("// not imported by the article\n")
    (tmp_path / "LICENSE").write_text("CC BY-SA 4.0\n")
    sent, held = [], []  # held: the files in the draft on Zenodo

    def call(method, url, token, body=None):
        sent.append((method, url, body))
        links = {"self": "draft", "bucket": "bucket", "publish": "draft/publish", "html": "zenodo.org/deposit/7"}
        reserved = {"prereserve_doi": {"doi": "10.5281/zenodo.7"}}
        # Zenodo numbers the record of all versions apart, and names its DOI only once the draft is published
        live = {"conceptdoi": "10.5281/zenodo.6"} if url.endswith("/publish") else {}
        return {"submitted": False, "links": links, "files": held, "metadata": reserved, "conceptrecid": "6", **live}

    monkeypatch.setattr(zenodo, "ROOT", tmp_path)
    monkeypatch.setattr(zenodo, "call", call)
    monkeypatch.setattr(zenodo, "make_pdfs", lambda slugs: pytest.fail("a PDF was printed here"))
    monkeypatch.setattr(zenodo, "commit", lambda paths: "abc1234")  # the folder of the test is no repository
    monkeypatch.setattr(build, "build", lambda **options: [post()])
    monkeypatch.setenv("ZENODO_TOKEN", "a-token")
    return source, sent, held


def test_zenodo_reserve_writes_the_dois_into_the_article_and_uploads_nothing(draft):
    """The owner chose on 30 December 2026 to cite the DOI that always resolves to the latest version: `doi` is the
    one of all versions, and `doi_version` this version's own, by which a later run finds the draft."""
    source, sent, _ = draft
    zenodo.archive("a-post", reserve=True)
    meta = build.split_front_matter(source.read_text())[0]
    assert (meta["doi"], meta["doi_version"]) == ("10.5281/zenodo.6", "10.5281/zenodo.7")
    assert [(method, url) for method, url, _ in sent] == [("POST", "https://zenodo.org/api/deposit/depositions")]
    assert sent[0][2]["metadata"]["prereserve_doi"] is True


def test_zenodo_puts_the_pdf_that_ci_printed_in_the_draft_in_place_of_an_older_file(draft, tmp_path):
    source, sent, held = draft
    printed = tmp_path / "from-ci.pdf"
    printed.write_bytes(b"%PDF with the DOI")
    with pytest.raises(SystemExit, match="no DOI yet"):  # a PDF from before the DOI does not carry it
        zenodo.archive("a-post", pdf=printed)
    zenodo.write_doi(source, "10.5281/zenodo.6", "10.5281/zenodo.7")
    held.append({"filename": "a-post.pdf", "links": {"self": "draft/files/old"}})
    zenodo.archive("a-post", pdf=printed)
    assert [(method, url) for method, url, _ in sent] == [
        ("GET", "https://zenodo.org/api/deposit/depositions/7"),
        ("PUT", "draft"),
        ("DELETE", "draft/files/old"),
        ("PUT", "bucket/a-post.pdf"),
        ("PUT", "bucket/a-post-source.zip"),
    ]
    assert sent[1][2]["metadata"]["title"] == "A post" and sent[3][2] == b"%PDF with the DOI"


def test_zenodo_archives_the_articles_source_with_the_pdf(draft, tmp_path):
    """The owner asked on 28 December 2026 whether the code of the figures goes into the record too. It does, as a
    zip: the article's folder, the site's scripts that its figures import, the license, and a note that names the
    commit. The same commit gives the same bytes."""
    source, sent, _ = draft
    zenodo.write_doi(source, "10.5281/zenodo.6", "10.5281/zenodo.7")
    printed = tmp_path / "from-ci.pdf"
    printed.write_bytes(b"%PDF")
    zenodo.archive("a-post", pdf=printed)
    packed = zipfile.ZipFile(io.BytesIO(sent[-1][2]))
    assert packed.namelist() == [
        "README.txt",
        "content/posts/a-post/figure.js",
        "content/posts/a-post/index.md",
        "content/posts/a-post/make_data.py",
        "static/js/plot.js",
        "LICENSE",
    ]
    assert (
        "doi: 10.5281/zenodo.6\ndoi_version: 10.5281/zenodo.7" in packed.read("content/posts/a-post/index.md").decode()
    )
    note = packed.read("README.txt").decode()
    assert note.startswith("A post\nKevin Dunn, 20 December 2026. https://learnche.org/articles/a-post/\n")
    assert "doi:10.5281/zenodo.6. License: CC BY-SA 4.0" in note  # the one that the article cites
    assert "https://github.com/kgdunn/learnche-site at commit abc1234." in note
    assert zenodo.source_zip(post(), "10.5281/zenodo.6") == sent[-1][2]


def test_zenodo_archives_only_what_is_committed(tmp_path, monkeypatch):
    """A published record cannot change: its source must be a commit's, so an uncommitted change stops the upload."""

    def git(*words):
        return subprocess.run(["git", "-C", str(tmp_path), *words], capture_output=True, text=True, check=True).stdout

    monkeypatch.setattr(zenodo, "ROOT", tmp_path)
    article = tmp_path / "index.md"
    article.write_text("Text.\n")
    git("init", "-q")
    git("add", "index.md")
    git("-c", "user.name=A", "-c", "user.email=a@example.org", "commit", "-q", "-m", "An article")
    assert zenodo.commit([article]) == git("rev-parse", "HEAD").strip()
    article.write_text("Text, changed.\n")
    with pytest.raises(SystemExit, match="Commit these first"):
        zenodo.commit([article])


def test_zenodo_publishes_the_draft_as_it_was_checked_and_sends_nothing_new(draft):
    source, sent, held = draft
    with pytest.raises(SystemExit, match="no DOI yet"):
        zenodo.archive("a-post", publish=True)
    zenodo.write_doi(source, "10.5281/zenodo.6", "10.5281/zenodo.7")
    with pytest.raises(SystemExit, match="two files"):  # a draft without its PDF and its source is not published
        zenodo.archive("a-post", publish=True)
    held.append({"filename": "a-post.pdf", "links": {"self": "draft/files/pdf"}})
    with pytest.raises(SystemExit, match="two files"):
        zenodo.archive("a-post", publish=True)
    held.append({"filename": "a-post-source.zip", "links": {"self": "draft/files/source"}})
    del sent[:]
    zenodo.archive("a-post", publish=True)
    assert [(method, url) for method, url, _ in sent] == [
        ("GET", "https://zenodo.org/api/deposit/depositions/7"),
        ("POST", "draft/publish"),
    ]


def test_zenodo_stops_when_the_article_cites_another_doi_than_the_one_of_all_versions(draft, tmp_path):
    """The PDF in the record cites `doi`, and a published record cannot change: a wrong one stops before anything
    is sent, and an article with only one of the two lines is not touched."""
    source, sent, _ = draft
    printed = tmp_path / "from-ci.pdf"
    printed.write_bytes(b"%PDF")
    text = source.read_text()
    source.write_text(text.replace("\n---\n", "\ndoi: 10.5281/zenodo.7\n---\n", 1))
    with pytest.raises(SystemExit, match="needs both"):
        zenodo.archive("a-post", pdf=printed)
    assert sent == []
    source.write_text(text)
    zenodo.write_doi(source, "10.5281/zenodo.5", "10.5281/zenodo.7")
    for step in ({"pdf": printed}, {"publish": True}):
        with pytest.raises(
            SystemExit, match=r"cites 10.5281/zenodo.5, and Zenodo's DOI of all versions is 10.5281/zenodo.6"
        ):
            zenodo.archive("a-post", **step)
    assert [method for method, _, _ in sent] == ["GET", "GET"]


@pytest.mark.browser
def test_article_prints_to_pdf():
    build.build()
    slug = "avoid-r-squared-to-judge-regression-model-performance"
    pdf = make_pdfs.make_pdfs([slug])[0]
    assert pdf == build.OUT / f"articles/{slug}/{slug}.pdf"
    assert pdf.read_bytes().startswith(b"%PDF")
    assert pdf.stat().st_size > 500_000  # its 21 figures are in it


def caddy(ip, uri, when, status=200, agent="Mozilla/5.0 (X11; Linux x86_64)"):
    request = {"client_ip": ip, "method": "GET", "uri": uri, "headers": {"User-Agent": [agent]}}
    return json.dumps({"ts": when.timestamp(), "msg": "handled request", "request": request, "status": status})


def test_readers_are_counted_once_a_day_per_page_with_the_books_counter(tmp_path, monkeypatch):
    """visits.py runs the book's counter (fetched from kgdunn/pid-book) on this site's pages."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "sitemap.xml").write_text(
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>https://learnche.org/</loc></url>"
        "<url><loc>https://learnche.org/articles/a/</loc></url></urlset>"
    )
    now = dt.datetime.now(dt.UTC)
    day = now.replace(hour=9) - dt.timedelta(days=1)
    lines = [
        caddy("10.0.0.1", "/articles/a/", now),  # today so far is counted too: the page adds it to the totals
        caddy("10.0.0.1", "/articles/a/", now),
        caddy("10.0.0.1", "/articles/a/", day),
        caddy("10.0.0.1", "/articles/a/?utm_source=x", day),  # the same reader again: counted once
        caddy("10.0.0.2", "/articles/a/index.html", day),
        caddy("10.0.0.3", "/articles/a/", day, agent="Googlebot/2.1"),  # a robot
        caddy("10.0.0.4", "/articles/a/figure.png", day),  # not a page
        caddy("10.0.0.5", "/pid/contents", day),  # the book counts its own pages
        caddy("10.0.0.6", "/articles/b/", day, status=404),
        caddy("10.0.0.7", "/", day - dt.timedelta(days=1)),
        caddy("10.0.0.8", "/", day - dt.timedelta(days=2)),  # before the site opened
    ]
    monkeypatch.setattr(visits, "OPENED", (day - dt.timedelta(days=1)).date())
    (tmp_path / "access.log").write_text("\n".join(lines) + "\n")
    # A log file last written before the first day counted is not read: it cannot hold a hit of these days.
    (tmp_path / "access-old.log").write_text(caddy("10.0.0.9", "/", day) + "\n")
    before = (day - dt.timedelta(days=2)).timestamp()
    os.utime(tmp_path / "access-old.log", (before, before))
    counter = build.fetch_source("pid", "scripts/server/build-sparklines.py")
    output = tmp_path / "site.json"
    visits.main(
        ["--site", str(site), "--output", str(output), "--book-counter", str(counter),
         "--config", str(tmp_path / "none.conf"), "--logs", str(tmp_path / "access*.log"),
         "--bot-list", str(tmp_path / "none.txt")]
    )  # fmt: skip
    counts = json.loads(output.read_text())
    assert counts == {
        "/articles/a/": [[day.date().isoformat(), 2], [now.date().isoformat(), 1]],
        "/": [[(day - dt.timedelta(days=1)).date().isoformat(), 1]],
    }


@pytest.mark.parametrize("box", [(100, 50, 600, 200), (100, 50, 200, 600)], ids=["wide", "tall"])
def test_a_thumbnail_frames_the_part_at_16_by_9_with_room_on_every_side(box):
    left, top, width, height = box
    frame = make_thumbnails.frame_16_by_9(*box, margin=0.05)
    assert frame["width"] / frame["height"] == pytest.approx(16 / 9)
    assert frame["x"] + frame["width"] / 2 == pytest.approx(left + width / 2)  # the part sits in the middle
    assert frame["y"] + frame["height"] / 2 == pytest.approx(top + height / 2)
    room = 0.05 * frame["width"]
    assert left - frame["x"] >= room - 1e-9  # and stays clear of the frame's sides
    assert frame["y"] <= top


def test_every_article_has_a_small_thumbnail_for_each_mode():
    """The owner asked on 26 December 2026 for cards that look right in dark and in light: no article goes without."""
    posts = build.ROOT / "content/posts"
    articles = {source.parent.name for source in posts.glob("*/index.md")}
    drafts = {
        slug for slug in articles if build.split_front_matter((posts / slug / "index.md").read_text())[0].get("draft")
    }
    missing = articles - drafts - set(make_thumbnails.RECIPES)
    assert not missing, f"add a recipe in tools/make_thumbnails.py and run the tool: {sorted(missing)}"
    for slug, recipe in make_thumbnails.RECIPES.items():
        made = {file.name for file in (posts / slug).glob("thumbnail*")}
        assert made == {recipe.file(mode) for mode in make_thumbnails.MODES}, slug  # one for each mode, and no other
        for name in made:
            assert (posts / slug / name).stat().st_size < 150_000, name  # many readers have a slow connection
        assert recipe.figure or (make_thumbnails.DRAWINGS / f"{slug}.html").exists(), slug  # a figure, or a drawing


def test_the_thumbnails_are_not_all_in_the_sites_teal():
    """The owner asked on 26 December 2026 for more colour than one green, and not every colour in every picture."""
    tints = []
    for slug, recipe in make_thumbnails.RECIPES.items():
        drawing = "" if recipe.figure else (make_thumbnails.DRAWINGS / f"{slug}.html").read_text()
        tints.append(re.findall(r"var\(--((?:cat|tok)-\w+)\)", recipe.colours + drawing))
    assert sum(bool(tint) for tint in tints) >= len(tints) // 2  # half of them or more take another colour
    assert all(len(set(tint)) <= 2 for tint in tints)  # and none takes more than two
    css = (build.ROOT / "static/css/site.css").read_text()
    assert all(f"--{token}:" in css for tint in tints for token in tint)  # each is a colour of the site's palette


def test_the_films_drag_takes_runs_one_at_a_time_then_sweeps_and_waits_where_the_shading_comes_in():
    """tools/social/similarity_clip.py: where the slider's thumb is at each moment of the film."""
    clip, hold = similarity_clip, similarity_clip.HOLD
    assert clip.place(0, hold) == clip.place(clip.T_SLOW - 0.01, hold) == 0  # the article's own run, as the film opens
    steps = [round(clip.RUNS * clip.place(clip.T_SLOW + (k + 0.5) * clip.STEP, hold)) for k in range(clip.SLOW)]
    assert steps == list(range(1, clip.SLOW + 1))
    assert clip.FIRST[-1] <= 0  # the first drag ends back on the article's own run
    assert clip.place(clip.T_MIX - 0.01, hold) == pytest.approx(clip.FIRST[-1])
    assert {clip.place(clip.T_MIX + part * hold, hold) for part in (0, 0.5, 0.99)} == {clip.FIRST[-1]}  # and it waits
    up, click, end = clip.times(hold)
    assert clip.place(up, hold) == pytest.approx(clip.SECOND[-1]) == 1  # the drag ends on run 500
    assert up < click < end
    assert clip.times(0) == pytest.approx([moment - hold for moment in (up, click, end)])  # no wait without shading
    assert clip.place(clip.T_MIX + 0.5, 0) > 0  # the second drag follows the first at once


@pytest.mark.browser
def test_the_card_for_a_post_shows_six_figures_of_the_similarity_article(tmp_path):
    build.build()
    card = tmp_path / "card.png"
    similarity_card.main([str(card), "--any-font"])  # CI's runner has no Inter, and a caption may not fit there
    data = card.read_bytes()
    assert struct.unpack(">II", data[16:24]) == (2 * similarity_card.WIDE, 2 * similarity_card.HIGH)
    assert len(data) > 300_000  # the six pictures are in it
