"""The builder: Markdown rendering, the built site, its links and feeds, and the house style."""

import gzip
import io
import json
import math
import re
import statistics
import subprocess
import urllib.error
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml

import build

ROOT = Path(build.__file__).parent
CONTENT = [*ROOT.glob("content/**/*.md"), *ROOT.glob("data/*.yaml")]


@pytest.fixture(scope="module")
def site() -> list[build.Post]:
    return build.build()


def render(text: str, tmp_path: Path) -> tuple[str, set[str]]:
    return build.render_markdown(text, tmp_path)


def test_dollar_amounts_are_not_math(tmp_path):
    html, features = render("It costs $5 and $10.", tmp_path)
    assert "math" not in html and "math" not in features


def test_inline_and_display_math_are_marked_for_katex(tmp_path):
    html, features = render("Inline $x_i$.\n\n$$\nR^2 = 1\n$$\n", tmp_path)
    assert 'class="math inline"' in html and 'class="math block"' in html
    assert features == {"math"}


def test_python_run_block_gets_a_run_button_and_others_do_not(tmp_path):
    html, features = render("```python run\nprint(1)\n```\n\n```python\nprint(2)\n```\n", tmp_path)
    assert html.count('class="run-python"') == 1 and features == {"python"}


def test_double_hyphen_stays_two_hyphens(tmp_path):
    html, _ = render("before -- after", tmp_path)
    assert "--" in html and "\u2013" not in html


def test_first_paragraph_skips_images_and_decodes_entities():
    html = '<p><img src="a.png" alt=""></p><p>Q &amp; A about <em>R²</em></p>'
    assert build.first_paragraph(html) == "Q & A about R²"


def test_every_published_post_has_a_page_and_a_feed_entry(site):
    feed = ET.parse(build.OUT / "feed.xml").getroot()
    entries = {e.findtext("{http://www.w3.org/2005/Atom}title") for e in feed}
    for post in site:
        assert (build.OUT / f"articles/{post.slug}/index.html").exists()
        assert post.title in entries or site.index(post) >= 20
    assert not any(post.draft for post in site)


def test_sitemap_lists_every_post(site):
    sitemap = (build.OUT / "sitemap.xml").read_text()
    assert all(f"{build.SITE['url']}{post.url}" in sitemap for post in site)


def test_internal_links_resolve(site):
    """Every link and source into a part of the site this repository builds points at a file."""
    built_roots = {p.name for p in build.OUT.iterdir()}
    missing = []
    for page in build.OUT.rglob("*.html"):
        for link in re.findall(r'(?:href|src)="([^"]+)"', page.read_text()):
            target = re.split(r"[#?]", link)[0]
            if not target or re.match(r"[a-z]+:", target):
                continue  # another site, mailto:, or a place on the same page
            path = build.OUT / target.lstrip("/") if target.startswith("/") else page.parent / target
            first = target.lstrip("/").split("/")[0]
            if target.startswith("/") and first not in built_roots:
                continue  # served by the server, not built here: /pid/, /4C3/, /assets/
            if path.is_dir():
                path /= "index.html"
            if not path.exists() and not target.endswith(".pdf"):  # PDFs are printed after the build
                missing.append(f"{page.relative_to(build.OUT)}: {target}")
    assert not missing, "\n".join(missing)


class LinkInLink(HTMLParser):
    """Finds an <a> inside another <a>: browsers close the outer link early, which breaks the page."""

    def __init__(self) -> None:
        super().__init__()
        self.depth, self.nested = 0, 0

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.nested += self.depth > 0
            self.depth += 1

    def handle_endtag(self, tag):
        if tag == "a":
            self.depth -= 1


def test_no_link_sits_inside_another_link(site):
    nested = []
    for page in build.OUT.rglob("*.html"):
        parser = LinkInLink()
        parser.feed(page.read_text())
        if parser.nested:
            nested.append(str(page.relative_to(build.OUT)))
    assert not nested


def test_links_to_other_sites_open_in_a_new_tab(site):
    tags = [tag for page in build.OUT.rglob("*.html") for tag in re.findall(r"<a [^>]*>", page.read_text())]
    other = [tag for tag in tags if re.search(r'href="https?://(?!(www\.)?learnche\.org[/"])', tag)]
    assert other and all('target="_blank" rel="noopener"' in tag for tag in other)
    assert not [tag for tag in tags if tag not in other and "target=" in tag]  # this site's own links stay in the tab


def test_old_pages_redirect(site):
    for old, new in build.SITE["redirects"].items():
        assert f'url={new}"' in (build.OUT / old).read_text()


def test_articles_live_under_articles_and_the_site_never_says_blog(site):
    for post in site:
        assert post.url == f"/articles/{post.slug}/"
    assert not (build.OUT / "blog").exists()
    assert not [path for path in build.OUT.rglob("*.html") if "/blog/" in path.read_text()]
    own_words = [*ROOT.glob("templates/*"), *ROOT.glob("data/*.yaml"), *ROOT.glob("content/pages/*.md")]
    assert not [path.name for path in own_words if "blog" in path.read_text().lower()]


@pytest.mark.parametrize("file", CONTENT, ids=lambda p: str(p.relative_to(ROOT)))
def test_no_em_dashes(file):
    assert "\u2014" not in file.read_text(), "house style: a hyphen, colon or comma instead"


# The top-level folders on the server that other repositories deploy (`ls` of the site root,
# 20 December 2026). The deploy deletes inside every folder this site builds, so a clash with one
# of these would delete its files: /static/ holds the course wikis' styles.
SERVER_FOLDERS = {
    "3E4", "3K4", "3P4", "4C3", "4G3", "4M3", "4N4", "_stats", "assets", "figures", "images", "latent", "pid",
    "shared", "sphinx_images", "static", "themes", "ulendo", "wiki_3E4", "wiki_3K4", "wiki_3P4", "wiki_4C3",
    "wiki_4G3", "wiki_4M3", "wiki_4N4", "wiki_latent",
}  # fmt: skip


def test_the_build_never_makes_a_folder_another_repository_owns(site):
    built = {path.name for path in build.OUT.iterdir() if path.is_dir()}
    assert built
    assert not built & SERVER_FOLDERS


def test_small_ochre_text_can_be_read_on_the_light_page_and_no_box_has_a_bar_down_one_side():
    """A scan of the design found two things, and the owner asked for both to be fixed (29 December 2026): the ochre
    of small text had a contrast of 4.2:1 on the light page, under the 4.5:1 of WCAG AA, and two rounded boxes had a
    thick bar down their left side."""
    css = (build.ROOT / "static/css/site.css").read_text()
    light = dict(re.findall(r"--([a-z-]+): (#[0-9a-f]{3,6});", css.split(":root {", 1)[1].split("}", 1)[0]))

    def luminance(colour):
        digits = colour[1:] if len(colour) == 7 else "".join(2 * c for c in colour[1:])
        parts = [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        red, green, blue = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    for ground in ("bg", "card"):  # the label on the home page, and a course's code on its card
        lighter, darker = sorted((luminance(light[ground]), luminance(light["ochre"])), reverse=True)
        assert (lighter + 0.05) / (darker + 0.05) >= 4.5, ground
    assert css.count(f"--ochre: {light['ochre']};") == 2  # the PDFs print in the same one
    for box in (".cite {", ".demo .log li {"):
        rule = css.split(box, 1)[1].split("}", 1)[0]
        assert "border: 1px solid var(--line)" in rule and "border-left" not in rule, box


def test_the_two_copies_of_the_dark_colours_agree():
    """Dark is written for the system's choice and for the switch's: the two must not drift apart."""
    css = (ROOT / "static/css/site.css").read_text()
    blocks = re.findall(r'data-theme="(?:light|dark)"\]\)+ \{([^}]*--bg[^}]*)\}', css)
    tokens = [dict(re.findall(r"(--[\w-]+):\s*([^;]+);", block)) for block in blocks]
    assert len(tokens) == 2
    assert tokens[0] == tokens[1]


def test_a_card_carries_the_thumbnail_of_each_mode_and_a_shared_link_shows_the_dark_one(site):
    cards = (build.OUT / "articles/index.html").read_text()
    for post in site:
        assert set(post.thumbnails) == {"dark", "light"}, post.slug
        for mode, file in post.thumbnails.items():
            assert f'<img class="in-{mode}" src="{post.url}{file}"' in cards
        page = (build.OUT / f"articles/{post.slug}/index.html").read_text()
        assert f'<meta property="og:image" content="{build.SITE["url"]}{post.url}{post.thumbnails["dark"]}">' in page


def test_a_tag_links_to_the_list_of_every_article_that_carries_it(site):
    """The owner asked on 26 December 2026 for the tags at an article's foot to lead to such a list."""
    sitemap = (build.OUT / "sitemap.xml").read_text()
    tags = {tag for post in site for tag in post.tags}
    assert tags
    for tag in tags:
        url = build.tag_url(tag)
        page = (build.OUT / url[1:] / "index.html").read_text()
        cards = re.findall(r'<a class="card post-card" href="([^"]+)"', page)
        assert cards == [post.url for post in site if tag in post.tags], tag  # all of them, newest first
        assert 'href="/articles/"' in page  # and the way back to the whole list
        assert all(f'href="{build.tag_url(other)}"' in page for other in tags)  # and on to any other tag
        assert url not in sitemap  # a list of links: the statistics count the articles themselves
        for post in site:
            article = (build.OUT / f"articles/{post.slug}/index.html").read_text()
            assert (f'<a href="{url}">{tag}</a>' in article) == (tag in post.tags), (post.slug, tag)


def test_two_spellings_of_one_tag_fail_the_build(site):
    """Both would be written to one address, and each list would miss the other's articles."""
    first, second = (
        replace(post, tags=[tag]) for post, tag in zip(site[:2], ["Data Science", "data science"], strict=True)
    )
    with pytest.raises(ValueError, match="spell a tag one way"):
        build.by_tag([first, second])
    assert [tag for tag, _ in build.by_tag([first, replace(second, tags=["Data Science"])])] == ["Data Science"]


def test_an_articles_own_picture_follows_the_mode_and_a_feed_gets_one_picture(site):
    """The owner asked on 26 December 2026 for the drawing in the article too, where an AI model's picture stood."""
    slug = "ideal-tooling-required-for-product-improvement-creation"
    page = (build.OUT / f"articles/{slug}/index.html").read_text()
    for mode in ("dark", "light"):
        assert len(re.findall(rf'<img class="in-{mode}" src="thumbnail-{mode}.png" alt="[^"]+"', page)) == 1
    assert not list((ROOT / "content/posts" / slug).glob("figure-*"))  # the old picture is gone, and nothing shows it
    feed = (build.OUT / "feed.xml").read_text()
    assert "in-light" in feed  # a feed reader has no style sheet to hide one of the two
    assert "in-dark" not in feed
    css = (ROOT / "static/css/site.css").read_text()
    assert re.search(r"^\.in-dark \{ display: var\(--in-dark\); \}$", css, re.M)  # for a card and for a figure alike


def test_a_long_title_may_break_after_its_slash(site):
    """On a 390 px phone "improvement/creation" broke inside its last word; a card's title broke the same way."""
    post = next(post for post in site if "/" in post.title)
    page = (build.OUT / f"articles/{post.slug}/index.html").read_text()
    assert f"<h1>{post.title.replace('/', '/<wbr>')}</h1>" in page
    assert f"<title>{post.title} |" in page  # the tab's title is plain text


def test_the_about_page_gives_the_owners_address_as_a_mail_link(site):
    """The owner asked for it on 26 December 2026, once the mailbox at learnche.org worked."""
    page = (build.OUT / "about/index.html").read_text()
    assert '<a href="mailto:Kevin.Dunn@learnche.org">Kevin.Dunn@learnche.org</a>' in page  # opens no new tab


def test_the_table_on_similarity_opens_the_article_and_names_the_ten_ways_as_their_headings_do(site):
    """The owner asked for the table, and then for it at the top, with "trait" defined before it (26 December 2026).

    A row's name is its heading's and links to it, so a heading that is reworded takes its row with it.
    """
    page = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    headings = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', page, re.S)[:10]
    rows = re.findall(r'<tr>\s*<td><a href="#([^"]+)">(.*?)</a></td>', page, re.S)
    assert len(rows) == 10
    assert rows == [(anchor, re.sub(r"<[^>]+>", "", title).strip(" #")) for anchor, title in headings]
    assert page.index("<strong>trait</strong> is") < page.index("<table") < page.index('<h2 id="1-shape"')


def test_the_groups_of_the_animals_come_with_what_500_reruns_say_of_them():
    """The owner asked for hundreds of runs behind the borders, and their uncertainty drawn (27 December 2026)."""
    data = json.loads((build.ROOT / "content/posts/how-to-visualize-similarity/animals.json").read_text())
    assert data["reruns"] == 500 == sum(count for _, count in data["found"])
    assert len({groups for groups, _ in data["found"]}) > 3  # the reruns do not agree on how many groups there are
    # The note of the shading says that most runs found 5, 6 or 7 groups: the three commonest numbers, in most runs.
    commonest = sorted(data["found"], key=lambda found: -found[1])[:3]
    assert sorted(groups for groups, _ in commonest) == [5, 6, 7] and sum(count for _, count in commonest) > 250
    script = (ROOT / "content/posts/how-to-visualize-similarity/animals.js").read_text()
    assert "most of ${reruns} more runs found 5, 6 or 7." in script
    percents = [int(percent) for percent in data["doubt"]]
    assert percents == sorted(percents) and set(percents) <= set(range(5, 101, 5)) and len(percents) > 10
    one_run = data["borders"].count("M")
    assert (
        one_run < sum(path.count("M") for path in data["doubt"].values()) < 300
    )  # also edges that one run did not draw
    sure = [animal[6] for animal in data["animals"]]
    assert len(sure) == 100 and min(sure) < 50 < 90 < max(sure) <= 100  # some animals are firm, some are not
    assert all(
        0 <= group < 7 and group != animal[5] and 0 <= percent <= 100 for *animal, group, percent in data["animals"]
    )
    assert all(animal[6] + animal[8] <= 100 for animal in data["animals"])  # it stays, or it lands elsewhere instead
    assert [pair[2] for pair in data["merged"]] == sorted((pair[2] for pair in data["merged"]), reverse=True)


def test_each_of_the_500_reruns_comes_with_its_own_borders_and_they_add_up_to_the_published_picture(site):
    """The slider that steps through the reruns (the owner asked for it on 28 December 2026) reads borders.json: the
    edges that some rerun drew, and for each rerun one bit for each edge. Counted over the runs, they give the
    percentages of the picture of all 500."""
    folder = build.ROOT / "content/posts/how-to-visualize-similarity"
    data, each = json.loads((folder / "animals.json").read_text()), json.loads((folder / "borders.json").read_text())
    edges, runs = each["edges"], each["runs"]
    assert len(runs) == data["reruns"] == 500 and len(set(runs)) > 400  # nearly every rerun draws its own borders
    assert all(re.fullmatch(r"M[\d.]+ [\d.]+L[\d.]+ [\d.]+", edge) for edge in edges) and len(set(edges)) == len(edges)
    assert {len(run) for run in runs} == {-(-len(edges) // 4)}  # four edges to a hexadecimal digit
    drew = [sum(int(run[at >> 2], 16) >> (at & 3) & 1 for run in runs) for at in range(len(edges))]
    assert min(drew) >= 1  # no edge that no rerun drew
    times = dict(zip(edges, drew, strict=True))
    for percent, path in data["doubt"].items():
        for edge in re.findall(r"M[^M]+", path):
            assert abs(times[edge] / 5 - int(percent)) <= 2.5, (percent, edge, times[edge])
    assert sorted(Counter(each["groups"]).items()) == sorted((groups, count) for groups, count in data["found"])
    assert (folder / "borders.json").stat().st_size < 50_000  # readers on slow connections fetch it, when they ask
    assert (build.OUT / "articles/how-to-visualize-similarity/borders.json").exists()
    script = (folder / "animals.js").read_text()
    assert '"borders.json"' in script and "fetch(new URL(file, import.meta.url))" in script  # by the slider's helper


def test_each_of_the_500_reruns_says_which_group_every_animal_is_with_and_they_add_up(site):
    """The slider of the shading (the owner asked for it on 29 December 2026) reads groups.json: for each rerun, one
    character for each animal. Counted over the runs, the animals that kept their group give the published `sure`."""
    folder = build.ROOT / "content/posts/how-to-visualize-similarity"
    animals = json.loads((folder / "animals.json").read_text())["animals"]
    runs = json.loads((folder / "groups.json").read_text())["runs"]
    assert len(runs) == 500 and {len(run) for run in runs} == {100} and set("".join(runs)) == set("0123456-")
    for at, (*_, group, sure, other, other_sure) in enumerate(animals):
        with_whom = Counter(run[at] for run in runs)
        assert round(100 * with_whom[str(group)] / 500) == sure, at
        assert round(100 * with_whom[str(other)] / 500) <= other_sure, at  # two groups that are one count once here
    new = sum(run.count("-") for run in runs) / 50_000
    assert 0.02 < new < 0.15  # a rerun often has a group that the published run does not have
    # Readers on slow connections fetch it, when they ask. The server compresses it: what travels is what counts.
    raw = (folder / "groups.json").read_bytes()
    assert len(raw) < 60_000 and len(gzip.compress(raw)) < 10_000
    assert (build.OUT / "articles/how-to-visualize-similarity/groups.json").exists()
    assert '"groups.json"' in (folder / "animals.js").read_text()


def test_the_borders_of_the_animals_carry_the_owners_caption(site):
    """The owner gave the first and the last sentence on 27 December 2026, with room for one on the algorithm."""
    page = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    caption = page[page.index("Each run of the boundary discovery algorithm has a random start.") :]
    caption = " ".join(caption[: caption.index("</p>")].split())
    assert caption.endswith("Run it 500 times, and you can show consistent borders with darker and thicker lines.")
    assert caption.count(". ") == 2 and "Louvain</a> algorithm" in caption  # one sentence between the owner's two
    # The owner's words for it. The order is what is random: the clusters themselves are not drawn by chance.
    assert (
        "every animal starts as its own group, and clusters are formed by joining close matches in a random order"
        in caption
    )
    assert "each run also draws the 16 traits and the settings anew" in caption  # the owner asked to keep this clause


def test_the_similarity_article_claims_no_more_than_it_shows(site):
    """Its review found three statements that nothing in the article measures. The owner asked to soften
    them (27 December 2026)."""
    page = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    for strong in ("must unambiguously reveal", "The very best sort of visualization", "blindingly obvious"):
        assert strong not in page
    for soft in (
        "should clearly reveal",
        "That is the sort of visualization to aim for.",
        "make something easy to see.",
    ):
        assert soft in page


def test_the_tree_of_the_animals_carries_the_owners_caption(site):
    """The owner's words, given on 27 December 2026. They said "the prior two methods we showed": the boundaries and
    the shading, which became one way that day, with the heatmap before them. So the caption names the two."""
    page = " ".join((build.OUT / "articles/how-to-visualize-similarity/index.html").read_text().split())
    assert (
        "The tree is built from the 16 traits. It files the tortoise with the mammals, where the boundaries and the"
        " shading had it land up in the cluster with the birds: an animal between two clusters goes either way. A good"
        " visualization shows that ambiguity."
    ) in page
    assert "no longer imagined" not in page


def test_the_similarity_article_answers_two_points_of_its_review(site):
    """The color example named a scale that no color map of the figure shows, and the opening asked about
    outliers without a return to them. The owner asked for both to be fixed (27 December 2026)."""
    page = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    assert "low as blue and high as yellow" in page and "high as red" not in page
    assert (
        "Proximity and lines show dissimilarity and outliers best" in page
    )  # no longer a question that answers itself
    data = json.loads((build.ROOT / "content/posts/how-to-visualize-similarity/animals.json").read_text())
    traits = {name: row for name, row, *_ in data["animals"]}
    nearest = {
        name: max(
            sum(x == y for x, y in zip(row, other, strict=True)) for mate, other in traits.items() if mate != name
        )
        for name, row in traits.items()
    }
    assert nearest["scorpion"] == 12 == min(nearest.values())  # what the text says of the scorpion
    assert sorted(nearest.values())[1] > 12  # and of no other animal


def test_the_similarity_article_ranks_its_ways_and_says_where_an_outlier_shows(site):
    """Three more points of its review, which the owner asked to fix on 28 December 2026. The opening asked about
    86% similarity and no figure answered in those terms: it now asks what strong similarity looks like. Nothing
    ranked the ways: the table's last column does, in the order of Mackinlay's 1986 ranking for categories (his
    figure 15: position, color hue, texture, connection, containment, density, color saturation, shape, and area
    near the end), which has no place for labels and animation. And only the closing came back to outliers: most
    sections now say where one shows, four of them in the owner's words."""
    source = (build.ROOT / "content/posts/how-to-visualize-similarity/index.md").read_text()
    page = " ".join((build.OUT / "articles/how-to-visualize-similarity/index.html").read_text().split())
    assert "<p>What does strong similarity look like? Or how can you visualize" in page and "86%" not in page
    rows = [line.split("|") for line in source.splitlines() if re.match(r"\| \[\d+\. ", line)]
    rank = {re.search(r"\[\d+\. ([^\]]+)\]", row[1]).group(1): row[4].strip() for row in rows}
    assert rank == {
        "Proximity": "A",
        "Color": "B",
        "Textures or icons": "C",
        "Lines": "D",
        "Boundaries and shading": "E",
        "Heatmap": "F",
        "Shape": "G",
        "Size": "H",
        "Labels, as a helper": "-",  # the owner's title, 30 December 2026: a label is no way of its own
        "Temporal animation": "-",
    }
    assert '<th style="text-align:center">Rank</th>' in page and "doi.org/10.1145/22949.22950" in page
    assert '<h2 id="4-labels-as-a-helper">' in page and '#4-labels-as-a-helper">4. Labels, as a helper</a>' in page
    assert "<p>Labels do not show similarity by themselves; they make the other nine ways readable.</p>" in page
    for owners in (
        "Use a distinctive marker (e.g. an empty star) for highlighting outliers.",
        "A color that is noticeably distinct can be used to show unusual items.",
        "Unusual observations can remain static at the bottom right, slightly separated from the rest, to indicate"
        " their unusualness, with a caption that says so.",  # after a review, 29 December 2026: none is left off
        "but not necessarily proportionally further, and say so in the caption.",
        "Outliers can receive their own detached region, labeled and colored.",
    ):
        assert owners in page
    # The two buttons of the map differ in method too, and the section names its sources.
    assert "So the two buttons differ in method as well as in the number of dimensions." in page
    assert "jmlr.org/papers/v9/vandermaaten08a.html" in page and "doi.org/10.23915/distill.00002" in page
    # What the captions say of the scorpion: alone in the tree from 5 groups on, and 12 traits with its closest match.
    data = json.loads((build.ROOT / "content/posts/how-to-visualize-similarity/animals.json").read_text())
    tree, count = data["tree"], len(data["animals"])

    def members(node):
        return [node] if node < count else [leaf for child in tree[node - count][:2] for leaf in members(child)]

    def groups(k):  # as the figure cuts the tree: the last k - 1 merges undone
        nodes = [2 * count - 2]
        while len(nodes) < k:
            top = max(nodes)
            nodes = [node for node in nodes if node != top] + tree[top - count][:2]
        return [[data["animals"][leaf][0] for leaf in members(node)] for node in nodes]

    assert ["scorpion"] in groups(5) and all(len(group) > 1 for group in groups(4))
    # The owner agreed on 29 December 2026 to drop the outlier sentence that closed three captions: with the author's
    # own sentences, eight sections ended in the same way. The closing paragraph keeps the scorpion's number.
    assert "scorpion stands alone</p>" not in page and "An outlier shows there too" not in page
    # What 12 of 16 is worth: the reader gets the usual number beside it.
    traits = [animal[1] for animal in data["animals"]]
    alike = [[sum(x == y for x, y in zip(a, b, strict=True)) for b in traits] for a in traits]
    closest = [max(row[:i] + row[i + 1 :]) for i, row in enumerate(alike)]
    names = [animal[0] for animal in data["animals"]]
    assert sum(best >= 15 for best in closest) == 91 and closest[names.index("scorpion")] == 12
    assert (
        "no other animal matches it on more than 12 of the 16 traits, where 91 of the 100 animals have a match on 15"
        " or more" in page
    )
    assert "These are not the seven classes of the data set, and their names are mine" in page


def test_the_heatmap_is_a_way_of_its_own_and_boundaries_and_shading_are_one(site):
    """The owner asked for the heatmap as a new way, and for boundaries and shading as one way, so that ten remain
    (27 December 2026). The point on the order of a heatmap is theirs; on 28 December 2026 they asked for the
    paragraph at half its length, and for a line that invites the reader to glide over the square."""
    page = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    sections = dict(re.findall(r'<h2 id="([^"]+)">.*?</h2>(.*?)(?=<h2 id=)', page, re.S))
    assert list(sections)[7:10] == ["8-heatmap", "9-boundaries-and-shading", "10-temporal-animation"]
    cues = {anchor: re.findall(r'data-cue="(\w+)"', text) for anchor, text in sections.items()}
    assert cues["8-heatmap"] == ["heatmap"]
    assert cues["9-boundaries-and-shading"] == ["boundaries", "shading"]
    heatmap = " ".join(sections["8-heatmap"].split())
    assert "the order of the rows and columns decides what you see: another order can tell a different story" in heatmap
    assert "Use your finger or mouse to glide over the heatmap." in heatmap
    assert 'href="https://bost.ocks.org/mike/miserables/"' in heatmap  # the example that the owner named
    # What the figure's notes say of the animals holds in the data.
    data = json.loads((build.ROOT / "content/posts/how-to-visualize-similarity/animals.json").read_text())
    names, traits, kinds = zip(*(animal[:3] for animal in data["animals"]), strict=True)
    alike = [[sum(x == y for x, y in zip(a, b, strict=True)) for b in traits] for a in traits]
    between = {
        (p, q): statistics.mean(alike[i][j] for i in range(100) for j in range(100) if (kinds[i], kinds[j]) == (p, q))
        for p in range(5)
        for q in range(p)
    }
    assert max(between, key=between.get) == (3, 2)  # the fish come closest to the reptiles and amphibians
    leaves = data["leaves"]
    assert sorted(leaves) == list(range(100))
    at = leaves.index(names.index("tortoise"))
    assert {kinds[leaves[at - 1]], kinds[leaves[at + 1]]} == {0, 1}  # it lies between a mammal and a bird
    typical = [(sum(row) - 16) / 99 for row in alike]
    assert names[typical.index(max(typical))] == "tuatara" and names[typical.index(min(typical))] == "honeybee"


def test_the_map_of_the_animals_comes_with_60_other_runs_and_says_how_it_was_chosen(site):
    """The review asked how far the one map can be trusted, and how it was chosen. The owner asked to show other
    runs of t-SNE, as the borders show their reruns (27 December 2026)."""
    folder = build.ROOT / "content/posts/how-to-visualize-similarity"
    others = json.loads((folder / "runs.json").read_text())
    assert len(others["runs"]) == 60 and 30 < others["whole"] < 60  # most runs split no group, and not all
    assert all(len(run) == 200 for run in others["runs"])  # x and y of each of the 100 animals
    assert all(
        0 <= x <= 400 and 0 <= y <= 320 for run in others["runs"] for x, y in zip(run[::2], run[1::2], strict=True)
    )
    assert (folder / "runs.json").stat().st_size < 50_000  # readers on slow connections fetch it, when they ask
    assert (build.OUT / "articles/how-to-visualize-similarity/runs.json").exists()
    # The caption says how the map was chosen: of 3 settings times 8 random starts.
    assert "itertools.product((14, 20, 26), range(8))" in (folder / "make_data.py").read_text()
    page = " ".join((build.OUT / "articles/how-to-visualize-similarity/index.html").read_text().split())
    assert "this one was picked from 24 runs, because it keeps every group of section 9 in one piece" in page
    # Its own places lie in the cloud of the other runs: an animal is closer to its own dots than to a far corner.
    places = [(animal[3], animal[4]) for animal in json.loads((folder / "animals.json").read_text())["animals"]]
    moved = [
        math.hypot(run[2 * i] - x, run[2 * i + 1] - y) for run in others["runs"] for i, (x, y) in enumerate(places)
    ]
    assert 40 < statistics.median(moved) < 120


def test_a_section_on_similarity_ends_with_its_references_and_each_links_to_its_doi(site):
    """The owner asked for a section's references as smaller text at its end, linked by DOI (27 December 2026)."""
    page = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    sections = dict(re.findall(r'<h2 id="([^"]+)">.*?</h2>(.*?)(?=<h2 id=)', page, re.S))
    expected = {
        "1-shape": 2,
        "2-color": 1,
        "3-textures-or-icons": 1,
        "5-size": 2,
        "7-lines": 1,
        "8-heatmap": 2,
        "10-temporal-animation": 2,
    }
    for anchor, count in expected.items():
        last = re.search(r'<p class="sources">(.*?)</p>\s*$', sections[anchor], re.S)
        assert last, anchor
        links = re.findall(r'<a class="doi" href="https://doi.org/([^"]+)"[^>]*>doi:([^<]+)</a>', last.group(1))
        assert len(links) == count == last.group(1).count("<a "), anchor
        assert all(href == shown and href.startswith("10.") for href, shown in links), anchor
    # Two general references close the article: the owner wanted few citations in the text (27 December 2026).
    close = re.findall(r'<p class="sources">(.*?)</p>', page, re.S)[-1]
    assert close.startswith("General references:") and close.count('<a class="doi"') == 2 == close.count("<a ")
    assert page.index("Thank you to Oh-hyeon") < page.index(close) < page.index('<footer class="post-foot">')
    assert "Thank you to Oh-hyeon Choung and Wiktor Olszowy for reviewing this article." in page  # as both asked


def test_every_shell_step_of_the_workflow_parses():
    """A quote that bash cannot close fails only on main, at deploy time: catch it here."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/site.yml").read_text())
    for step in workflow["jobs"]["site"]["steps"]:
        if "run" in step:
            check = subprocess.run(["bash", "-n"], input=step["run"], text=True, capture_output=True, check=False)
            assert check.returncode == 0, f"{step.get('name')}: {check.stderr}"


def test_a_publication_with_a_doi_links_to_it(site):
    sections = yaml.safe_load((ROOT / "data/publications.yaml").read_text())
    page = (build.OUT / "publications/index.html").read_text()
    for item in (item for section in sections for item in section["items"]):
        if doi := item.get("doi"):
            assert re.fullmatch(r"10\.\d{4,9}/\S+", doi), doi
            doi = re.escape(doi)
            assert re.search(rf'<a class="doi" href="https://doi.org/{doi}"[^>]*>doi:{doi}</a>', page), doi


def test_every_article_gives_one_citation_at_its_head_and_at_its_foot(site):
    """Under "Cite this article", right after the PDF link, and in the box at the foot, where that link goes
    without JavaScript. A title that ends in a mark of its own takes no full stop after it."""
    for post in site:
        page = (build.OUT / post.url.strip("/") / "index.html").read_text()
        head = page.split('<p class="meta">')[1].split("</header>")[0]
        assert head.index("Download PDF") < head.index('<a href="#cite"') < head.index('<span class="cite-text">')
        at_head = head.split('<span class="cite-text">')[1].split("</span>")[0]
        at_foot = page.split('<aside class="cite" id="cite">')[1].split("<p>")[1].split("</p>")[0]
        assert at_head == at_foot, post.slug
        assert at_head.startswith(f"Dunn, K. G. ({post.date.year}). "), post.slug
        address = f"https://doi.org/{post.doi}" if post.doi else f"https://learnche.org{post.url}"
        assert f'<i>learnche.org</i>. <a href="{address}"' in at_head and at_head.endswith(f">{address}</a>"), post.slug
        assert not re.search(r"[?!.]\. <i>", at_head), at_head
    asked = (build.OUT / "articles/how-to-visualize-similarity/index.html").read_text()
    assert asked.count("How to visualize similarity? <i>learnche.org</i>.") == 2
    # On screen an article with a DOI shows it as text, in the line after "Cite this article"; one without has no
    # such line.
    for post in site:
        page = (build.OUT / post.url.strip("/") / "index.html").read_text()
        after = page.split('<p class="meta">')[1].split("</p>", 1)[1].split('<p class="print-only">')[0]
        shown = re.findall(r'<p class="doi-shown on-screen">DOI: ([^<]+)</p>', after)
        assert shown == ([post.doi] if post.doi else []), post.slug
        assert page.count("doi-shown") == len(shown), post.slug
    assert '<p class="doi-shown on-screen">DOI: 10.5281/zenodo.25730653</p>' in asked
    # On paper the line under the title keeps the license's name whole: a DOI starts a line of its own.
    for post in site:
        page = (build.OUT / post.url.strip("/") / "index.html").read_text()
        line = " ".join(page.split('<p class="print-only">')[1].split("</p>")[0].split())
        where = f"Kevin Dunn · https://learnche.org{post.url}"
        assert line == (f"{where}<br>doi:{post.doi} · CC BY-SA 4.0" if post.doi else f"{where} · CC BY-SA 4.0"), (
            post.slug
        )


def test_the_strip_of_sections_has_one_word_for_each_heading_and_links_to_it(site):
    for post in site:
        page = (build.OUT / "articles" / post.slug / "index.html").read_text()
        strip = re.findall(r'<nav class="sections[^>]*>(.*?)</nav>', page, flags=re.S)
        if not post.sections:
            assert not strip, post.slug
            continue
        links = re.findall(r'<a href="#([^"]+)">([^<]+)</a>', strip[0])
        assert links == post.sections, post.slug
        assert [link for link, _ in links] == re.findall(r'<h2 id="([^"]+)"', page), post.slug
        assert all(" " not in word for _, word in links), post.slug
    assert any(post.sections for post in site)


def test_the_build_stops_when_the_sections_do_not_match_the_headings():
    html = '<h2 id="1-power">1. Power</h2><h2 id="2-precision">2. Precision</h2>'
    assert build.section_links(["Power", "Precision"], html, "an-article") == [
        ("1-power", "Power"),
        ("2-precision", "Precision"),
    ]
    assert build.section_links([], html, "an-article") == []
    for words in (["Power"], ["Power", "Precision", "Prediction"], ["Power", "How precise"]):
        with pytest.raises(ValueError, match="an-article: `sections` takes one word for each of the 2"):
            build.section_links(words, html, "an-article")


def test_every_script_has_a_hash_of_its_content_in_its_address(site):
    """Scripts are kept for hours on the way to the reader: a changed one needs a new address."""
    page = (build.OUT / "articles/interviewing-my-house/index.html").read_text()
    for wanted in (
        r'data-demo="suspects\.js\?v=\w{10}"',  # a figure of the article
        r'data-worker="/site-assets/js/python-worker\.js\?v=\w{10}"',
        r'"/site-assets/js/plot\.js": "/site-assets/js/plot\.js\?v=\w{10}"',  # the import map
    ):
        assert re.search(wanted, page), wanted
    ours = re.findall(r'<script[^>]+src="(/[^"]+)"', page)
    assert ours and all(re.search(r"\?v=\w{10}$", src) for src in ours), ours


def test_a_film_downloads_only_when_the_reader_plays_it(site):
    """Many readers have a slow connection: until they press play, a film costs them its poster and no more."""
    films = [tag for page in build.OUT.rglob("*.html") for tag in re.findall(r"<video[^>]*>", page.read_text())]
    assert films
    for tag in films:
        assert 'preload="none"' in tag and "poster=" in tag and "autoplay" not in tag, tag
    for film in build.OUT.rglob("*.mp4"):
        assert film.stat().st_size < 4_000_000, f"{film.name} is {film.stat().st_size / 1e6:.1f} MB"


def test_every_page_links_the_icon_as_a_browser_and_a_phone_ask_for_it(site):
    """The server answers /favicon.ico with an empty file, so each page names the icon itself, under /site-assets/."""
    home = (build.OUT / "index.html").read_text()
    size = {"favicon-32.png": 32, "apple-touch-icon.png": 180}
    asked = {"favicon-32.png": "icon", "favicon.svg": "icon", "apple-touch-icon.png": "apple-touch-icon"}
    for name, rel in asked.items():
        assert re.search(rf'<link rel="{rel}" href="/site-assets/{name}\?v=\w{{10}}"', home), name
        assert (build.OUT / "site-assets" / name).stat().st_size > 0
    assert all("/site-assets/favicon.svg?v=" in page.read_text() for page in build.OUT.rglob("index.html"))
    for name, pixels in size.items():  # a PNG states its width, height, bit depth and colour type in bytes 16 to 26
        header = (ROOT / "static" / name).read_bytes()[:26]
        assert header[:8] == b"\x89PNG\r\n\x1a\n", name
        assert (int.from_bytes(header[16:20]), int.from_bytes(header[20:24])) == (pixels, pixels), name
    # Colour type 2 is RGB, with no transparency: a phone paints transparent corners black.
    assert (ROOT / "static/apple-touch-icon.png").read_bytes()[25] == 2


def test_the_summary_of_the_concept_map_adds_up():
    folder = ROOT / "content/posts/can-a-knowledge-graph-measure-how-similar-two-documents-are"
    data = json.loads((folder / "map.json").read_text())
    topics = data["topics"]
    assert sum(topic["terms"] for topic in topics) == data["terms"]
    assert sum(topic["same"] for topic in topics) == data["same"]
    assert all(len(topic["only"]) == topic["terms"] - topic["same"] for topic in topics)
    assert len(data["pairs"]) == 5 and all(term != other for term, other in data["pairs"])


def test_no_sandbox_doi_reaches_the_site():
    for source in ROOT.glob("content/posts/*/index.md"):
        meta, _ = build.split_front_matter(source.read_text())
        assert not str(meta.get("doi", "")).startswith("10.5072/"), source


def test_a_busy_server_is_asked_again_and_a_missing_file_is_not(monkeypatch):
    """GitHub answered one figure with 503 on 25 December 2026, and that alone stopped a deploy."""
    asked = []

    def answer(*codes):
        replies = iter(codes)

        def urlopen(url, timeout):
            asked.append(url)
            code = next(replies)
            if code == 200:
                return io.BytesIO(b"figure")
            raise urllib.error.HTTPError(url, code, "", None, None)

        monkeypatch.setattr(build.urllib.request, "urlopen", urlopen)

    answer(503, 429, 200)
    assert build.download("https://example.com/a.png", waits=(0, 0, 0)) == b"figure" and len(asked) == 3
    asked.clear()
    answer(404)
    with pytest.raises(urllib.error.HTTPError):
        build.download("https://example.com/b.png", waits=(0, 0, 0))
    assert len(asked) == 1
    answer(503, 503)
    with pytest.raises(urllib.error.HTTPError):
        build.download("https://example.com/c.png", waits=(0,))


def test_a_slider_is_drawn_alike_for_both_browser_engines():
    """The style sheet draws a slider itself, so that it looks alike in every browser: the owner asked for that on
    28 December 2026. Each engine has its own names for the track and the thumb, and a rule that lists both names
    is void in both. So there are two rules for each part, and the two must say the same."""
    css = re.sub(r"/\*.*?\*/", "", (build.ROOT / "static/css/site.css").read_text(), flags=re.S)
    found = re.findall(r'input\[type="range"\]::([\w-]+) \{(.*?)\}', css, re.S)
    rules = {part: {line.strip() for line in body.split(";") if line.strip()} for part, body in found}
    assert rules["-webkit-slider-runnable-track"] == rules["-moz-range-track"]
    own = {line for line in rules["-webkit-slider-thumb"] if line.startswith(("-webkit-appearance", "margin-top"))}
    assert len(own) == 2 and rules["-webkit-slider-thumb"] - own == rules["-moz-range-thumb"]
    # No figure styles a slider of its own, and none leaves its color to the system (accent-color).
    assert not re.search(r"range[^{]*\{[^}]*accent-color", css)
    for script in (build.ROOT / "content/posts").glob("*/*.js"):
        assert "slider-thumb" not in script.read_text(), script


def test_every_slider_of_a_figure_says_what_it_does():
    """A slider carries a line that the page shows above its thumb for as long as the reader holds it (motion.js):
    asked for on every article, on 27 December 2026. A new slider comes with its line."""
    sliders = [
        (script.name, tag)
        for script in sorted((build.ROOT / "content/posts").glob("*/*.js"))
        for tag in re.findall(r"<input[^>]*type=\"range\"[^>]*>", script.read_text())
    ]
    assert len(sliders) >= 14
    assert not [name for name, tag in sliders if "data-hint=" not in tag]
