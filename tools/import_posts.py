"""Import articles written elsewhere as posts: content/posts/<slug>/index.md plus their images.

    uv run tools/import_posts.py medium https://kgdunn.medium.com/feed      # Medium's feed: the latest 10
    uv run tools/import_posts.py medium saved-feed.xml --force             # a saved copy; overwrite posts

Each article becomes Markdown with its images downloaded next to it, and front matter that records
where it first appeared. A post folder that exists is left alone unless --force is given, so hand
edits (equations, demos) are never overwritten by accident.
"""

import argparse
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

import yaml
from bs4 import BeautifulSoup, Tag
from markdownify import markdownify

ROOT = Path(__file__).parents[1]
POSTS = ROOT / "content/posts"
BROWSER = {"User-Agent": "Mozilla/5.0 (compatible; learnche-import)"}  # Medium refuses Python's default agent


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=BROWSER), timeout=60) as response:
        return response.read()


def save_images(soup: BeautifulSoup, folder: Path) -> None:
    """Download every image next to the post and point the <img> at the local copy."""
    for number, img in enumerate(soup.find_all("img"), start=1):
        # cdn-images-1 now redirects to miro.medium.com, which wants a browser's User-Agent.
        src = re.sub(
            r"https://cdn-images-1\.medium\.com/max/(\d+)/", r"https://miro.medium.com/v2/resize:fit:\1/", img["src"]
        )
        suffix = Path(src.split("?")[0]).suffix.lower()
        name = (
            f"figure-{number:02d}{suffix if suffix in {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp'} else '.png'}"
        )
        (folder / name).write_bytes(fetch(src))
        img["src"] = name


def to_markdown(soup: BeautifulSoup) -> str:
    """HTML to Markdown. Figures stay HTML, so their captions keep links; everything else is Markdown."""
    for br in soup.select("pre br"):
        br.replace_with("\n")
    # markdownify drops <figure> and <figcaption>, so each figure waits behind a placeholder.
    figures = []
    for figure in soup.find_all("figure"):
        img, caption = figure.find("img"), figure.find("figcaption")
        alt = img.get("alt") or (caption.get_text(" ", strip=True) if caption else "")
        alt = alt.replace("[", "").replace("]", "")  # brackets would end the Markdown image early
        html = f"<figure>\n\n![{alt}]({img['src']})\n\n"
        html += f"<figcaption>{caption.decode_contents().strip()}</figcaption>\n" if caption else ""
        figures.append(html + "</figure>")
        figure.replace_with(soup.new_tag("p", string=f"FIGURE-{len(figures) - 1}"))
    markdown = markdownify(str(soup), heading_style="ATX", bullets="-", escape_underscores=False)
    markdown = re.sub(r"FIGURE-(\d+)", lambda m: figures[int(m.group(1))], markdown)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    markdown = markdown.replace("\xa0", " ")  # Medium's anti-widow spaces; CSS text-wrap: pretty does that job
    return re.sub(r"\s*\u2014\s*", " - ", markdown).strip() + "\n"  # house style: no em-dashes


def write_post(slug: str, meta: dict, soup: BeautifulSoup, force: bool) -> bool:
    folder = POSTS / slug
    if folder.exists() and not force:
        print(f"skip   {slug} (exists; --force overwrites it)")
        return False
    folder.mkdir(parents=True, exist_ok=True)
    save_images(soup, folder)
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=100)
    (folder / "index.md").write_text(f"---\n{front}---\n\n{to_markdown(soup)}")
    print(f"wrote  {slug}: {meta['title']}")
    return True


def import_medium(source: str, force: bool) -> None:
    """Medium's RSS feed carries the full HTML of the latest 10 stories."""
    feed = fetch(source) if source.startswith("http") else Path(source).read_bytes()
    namespace = {"content": "http://purl.org/rss/1.0/modules/content/"}
    for item in ET.fromstring(feed).iter("item"):
        url = item.findtext("link").split("?")[0]
        soup = BeautifulSoup(item.find("content:encoded", namespace).text, "html.parser")
        for pixel in soup.select('img[src*="medium.com/_/stat"]'):
            pixel.decompose()
        for paragraph in soup.find_all("p"):  # the footer Medium adds to every story in the feed
            if "was originally published in" in paragraph.get_text():
                paragraph.decompose()
        # The article may open with the title again (h3), a column label such as "Notes from Industry"
        # (h4), then the subtitle (h4). The last h4 is the subtitle and becomes the summary. These
        # opening headings are removed; the first other h3 is a real section, and stops the search.
        title, summary = item.findtext("title").strip(), None
        for tag in [tag for tag in soup.children if isinstance(tag, Tag)]:
            text = tag.get_text(" ", strip=True)
            if tag.name == "h4":
                summary = text
            elif not (tag.name == "h3" and text == title):
                break
            tag.decompose()
        for heading in soup.find_all(["h3", "h4"]):  # Medium's h3/h4 are the article's sections
            heading.name = {"h3": "h2", "h4": "h3"}[heading.name]
        meta = {
            "title": title,
            "date": parsedate_to_datetime(item.findtext("pubDate")).date(),
            "summary": summary,
            "tags": [tag.text.replace("-", " ") for tag in item.findall("category")],
            "original": {"site": "Medium", "url": url},
        }
        meta = {key: value for key, value in meta.items() if value}
        slug = re.sub(r"-[0-9a-f]{10,12}$", "", url.rstrip("/").rsplit("/", 1)[-1])
        write_post(slug, meta, soup, force)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=["medium"], help="where the articles come from")
    parser.add_argument("source", help="a URL or a saved file")
    parser.add_argument("--force", action="store_true", help="overwrite posts that already exist")
    args = parser.parse_args()
    {"medium": import_medium}[args.kind](args.source, args.force)
