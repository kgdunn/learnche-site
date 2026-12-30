"""Count each page's readers per day, from the server's access logs, for the sparklines.

Runs every hour on the server. It runs the book's own counter,
kgdunn/pid-book scripts/server/build-sparklines.py, with its settings, logs and bot list, and
changes three things:

- which requests count, and under what name: every page in this site's sitemap.xml, named by its
  path (/articles/<slug>/);
- the newest day is today, so far (the book stops at yesterday). static/js/readers.js adds today
  to the totals, and draws only the complete days;
- log files last written before the first day counted are not read: an hourly run would read
  years of them for nothing.

So both count readers the same way: once a day per address, without bots, and no address is kept.
Counting starts on OPENED: before that day the home page was another site's, and robots visited it
by the thousand. Days are in UTC.

    python3 visits.py [--site /var/www/learnche.org] [--output .../_stats/site.json] [book flags]

The output has the book's format, {"/about/": [["2026-12-19", 4], ...], ...}: see the book's
docs/telemetry/sparklines-schema.md.
"""

import argparse
import datetime as dt
import importlib.util
import os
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


def written_since(expand, first: dt.date):
    """The book's expand_globs, without the files last written before `first`: no hit of the days counted is in them."""
    start = dt.datetime.combine(first, dt.time(), dt.UTC).timestamp()
    return lambda globs: [path for path in expand(globs) if os.path.getmtime(path) >= start]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default=SITE, help="the deployed site, with its sitemap.xml")
    parser.add_argument("--output", help="default: <site>/_stats/site.json")
    parser.add_argument("--book-counter", default=BOOK_COUNTER)
    args, book_flags = parser.parse_known_args(argv)
    book = load(args.book_counter)
    book.normalise_pagename = page_name(site_pages(Path(args.site) / "sitemap.xml"))
    # From OPENED to today: --lag-days 0 ends the book's window today and not, as the book has it, yesterday.
    today = dt.datetime.now(dt.UTC).date()
    days = min((today - OPENED).days + 1, 365)
    book.expand_globs = written_since(book.expand_globs, today - dt.timedelta(days=days - 1))
    output = args.output or f"{args.site}/_stats/site.json"
    book.main(["--days", str(days), "--lag-days", "0", *book_flags, "--output", output])


if __name__ == "__main__":
    main()
