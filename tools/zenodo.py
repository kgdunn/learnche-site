"""Archive an article on Zenodo, which gives it a DOI.

    uv run tools/zenodo.py <slug> --dry-run      # show what would be sent; contacts nobody
    uv run tools/zenodo.py <slug> --sandbox      # rehearse on sandbox.zenodo.org
    uv run tools/zenodo.py <slug>                # reserve the DOI, upload the PDF, leave a draft
    uv run tools/zenodo.py <slug> --publish      # the same, then publish: the DOI goes live

The token is read from ZENODO_TOKEN, or ZENODO_SANDBOX_TOKEN with --sandbox: a personal token
with the deposit:write and deposit:actions scopes (Zenodo, Applications, Personal access tokens).

The first run reserves a DOI and writes it into the article's front matter (doi: ...), so the page
and the PDF both carry it. A later run finds the draft again from that DOI, updates its details and
replaces the PDF. Publishing is permanent: correct a published article with a new version on Zenodo.
Commit the doi: line afterwards, so the site shows the DOI and the "Cite this article" box uses it.
"""

import argparse
import html
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))  # run as a script: the builder and the PDF tool sit one folder up

import build  # noqa: E402
from tools.make_pdfs import make_pdfs  # noqa: E402

API = {False: "https://zenodo.org/api", True: "https://sandbox.zenodo.org/api"}
SANDBOX_DOI = "10.5072/"  # the sandbox's DOIs resolve nowhere, so one must never reach the site


def call(method: str, url: str, token: str, body: dict | bytes | None = None) -> dict:
    """One request to the Zenodo REST API; JSON in and out, raw bytes for a file upload."""
    data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
    kind = "application/octet-stream" if isinstance(body, bytes) else "application/json"
    request = urllib.request.Request(
        url, data, method=method, headers={"Authorization": f"Bearer {token}", "Content-Type": kind}
    )
    try:
        with urllib.request.urlopen(request) as response:
            text = response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"Zenodo refused {method} {url}: {error.code} {error.read().decode()[:500]}")
    return json.loads(text) if text else {}


def metadata(post: build.Post, meta: dict) -> dict:
    """The record's details, from the front matter and data/site.yaml."""
    site = build.SITE
    url = f"{site['url']}{post.url}"
    first, _, last = site["author"].rpartition(" ")
    related = [{"identifier": url, "relation": "isIdenticalTo", "scheme": "url"}]
    if original := (meta.get("original") or {}).get("url"):
        related.append({"identifier": original, "relation": "isVariantFormOf", "scheme": "url"})
    return {
        "upload_type": "publication",
        "publication_type": "other",  # Zenodo has no type for an article on a website
        "title": post.title,
        "creators": [{"name": f"{last}, {first}", "orcid": site["orcid"]}],
        "description": f"<p>{html.escape(post.summary)}</p>"
        f'<p>Read it online, with its interactive figures: <a href="{url}">{url}</a></p>',
        "publication_date": post.date.isoformat(),
        "access_right": "open",
        "license": "cc-by-sa-4.0",
        "keywords": post.tags,
        "language": "eng",
        "related_identifiers": related,
    }


def write_doi(source: Path, doi: str) -> None:
    """Add `doi: ...` as the last line of the front matter."""
    head, separator, body = source.read_text()[4:].partition("\n---\n")
    source.write_text(f"---\n{head}\ndoi: {doi}{separator}{body}")


def archive(slug: str, sandbox: bool, publish: bool, dry_run: bool) -> None:
    source = ROOT / "content/posts" / slug / "index.md"
    if not source.exists():
        sys.exit(f"No article {source.relative_to(ROOT)}")
    meta, _ = build.split_front_matter(source.read_text())
    posts = {post.slug: post for post in build.build(include_drafts=True)}
    details = metadata(posts[slug], meta)
    if dry_run:
        print(json.dumps(details, indent=2))
        return

    doi = meta.get("doi")
    if doi and doi.startswith(SANDBOX_DOI) != sandbox:
        sys.exit(
            f"{slug} carries the DOI {doi}, which is not from {'the sandbox' if sandbox else 'zenodo.org'}. "
            "Delete its doi: line first."
        )
    api = API[sandbox]
    token = os.environ.get("ZENODO_SANDBOX_TOKEN" if sandbox else "ZENODO_TOKEN") or sys.exit("No Zenodo token set")
    if doi:  # a draft from an earlier run: a Zenodo DOI ends in the record's number
        deposition = call("GET", f"{api}/deposit/depositions/{doi.rpartition('.')[2]}", token)
        if deposition["submitted"]:
            sys.exit(f"Already published as https://doi.org/{doi}: make a new version on Zenodo instead.")
        deposition = call("PUT", deposition["links"]["self"], token, {"metadata": details})
    else:
        deposition = call(
            "POST", f"{api}/deposit/depositions", token, {"metadata": {**details, "prereserve_doi": True}}
        )
        doi = deposition["metadata"]["prereserve_doi"]["doi"]
        write_doi(source, doi)
        print(f"Reserved {doi}, written into {source.relative_to(ROOT)}")
        build.build(include_drafts=True)  # again, so the page and the PDF carry the DOI

    pdf = make_pdfs([slug])[0]
    for old in deposition.get("files", []):
        call("DELETE", old["links"]["self"], token)
    call("PUT", f"{deposition['links']['bucket']}/{pdf.name}", token, pdf.read_bytes())
    if publish:
        call("POST", deposition["links"]["publish"], token)
        print(f"Published: https://doi.org/{doi}")
    else:
        print(f"Draft ready to check: {deposition['links']['html']}\nPublish it with --publish, or on that page.")
    print(f"Commit the doi: line in {source.relative_to(ROOT)}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug", help="the article's folder name in content/posts/")
    parser.add_argument("--sandbox", action="store_true", help="use sandbox.zenodo.org, to rehearse")
    parser.add_argument("--publish", action="store_true", help="publish the record: the DOI goes live")
    parser.add_argument("--dry-run", action="store_true", help="print the record's details; send nothing")
    args = parser.parse_args()
    archive(args.slug, args.sandbox, args.publish, args.dry_run)
