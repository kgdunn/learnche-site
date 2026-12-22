"""Count each page's readers per day, from the server's access logs, for the sparklines.

Runs nightly on the server, after the book's statistics. It runs the book's own counter,
kgdunn/pid-book scripts/server/build-sparklines.py, with its settings, logs and bot list, and
changes one thing: which requests count, and under what name. Here that is every page in this
site's sitemap.xml, named by its path (/articles/<slug>/). So both count readers the same way:
once a day per address, without bots, and no address is kept. Counting starts on OPENED: before
that day the home page was another site's, and robots visited it by the thousand.

    python3 visits.py [--site /var/www/learnche.org] [--output .../_stats/site.json] [book flags]

The output has the book's format, {"/about/": [["2026-12-19", 4], ...], ...}: see the book's
docs/telemetry/sparklines-schema.md.
"""

import argparse
import datetime as dt
import importlib.util
from pathlib import Path
from types import ModuleType
from urllib.parse import urlsplit
from xml.etree import ElementTree

BOOK_COUNTER = "/opt/pid-book/scripts/server/build-sparklines.py"
SITE = "/var/www/learnche.org"
OPENED = dt.date(2026, 12, 20)  # templates/stats.html names this day too
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"


def load(path: str) -> ModuleType:
    """The book's counter, imported from its file (its name has a hyphen)."""
    spec = importlib.util.spec_from_file_location("book_counter", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def site_pages(sitemap: Path) -> set[str]:
    return {urlsplit(loc.text).path for loc in ElementTree.parse(sitemap).iter(SITEMAP)}


def page_name(pages: set[str]):
    """The book's normalise_pagename, for this site: a page's path, or None if it is not a page."""

    def name(path: str) -> str | None:
        path = path.split("?", 1)[0].split("#", 1)[0].removesuffix("index.html")
        return path if path in pages else None

    return name


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default=SITE, help="the deployed site, with its sitemap.xml")
    parser.add_argument("--output", help="default: <site>/_stats/site.json")
    parser.add_argument("--book-counter", default=BOOK_COUNTER)
    args, book_flags = parser.parse_known_args(argv)
    book = load(args.book_counter)
    book.normalise_pagename = page_name(site_pages(Path(args.site) / "sitemap.xml"))
    # The book's window ends yesterday, and so has as many days as have passed since OPENED.
    days = min((dt.datetime.now(dt.UTC).date() - OPENED).days, 365)
    book.main(["--days", str(days), *book_flags, "--output", args.output or f"{args.site}/_stats/site.json"])


if __name__ == "__main__":
    main()
