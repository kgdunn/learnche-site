---
title: Privacy
description: What this site records about its readers, and what it publishes.
---

These pages set no cookies and load no trackers or analytics scripts. Your browser keeps two
choices, and only if you make them with the switches at the top of the page: light or dark, and
whether the figures move. They stay in your browser and are never sent to the server. The book,
[Process Improvement using Data](/pid/), has its own [privacy page](/pid/privacy).

## What the server records

Like every web server, the server keeps a log of the requests it answers: the address that asked,
the time, the page, and the name your browser gives itself. The logs are kept for up to five years
and are never published.

Every hour the server counts, from these logs, how many people read each page on each day: an address
counts once a day for each page, and search engines and other robots are left out. The counts keep
no addresses. They are public, on the [statistics page](/stats/), as small charts under each
article, and as a file, [site.json](/_stats/site.json). The script that counts them is
[in this site's repository](https://github.com/kgdunn/learnche-site/blob/main/tools/visits.py).

## Other services your browser contacts

- **Cloudflare** passes every request on to the server, so it handles your request too.
- **jsDelivr**, a public file server, sends the files that typeset equations, on pages that have
  them. On pages with Python code, it also sends Python itself, but only once you click a
  **Run** button; **PyPI**, the Python package index, then sends any package the code imports. The
  code runs in your browser, and nothing is sent back.

Questions: please open an issue at <https://github.com/kgdunn/learnche-site/issues>.
