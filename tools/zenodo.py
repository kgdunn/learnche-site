"""Archive an article on Zenodo, which gives it a DOI.

    uv run tools/zenodo.py <slug> --dry-run      # show what would be sent; contacts nobody
    uv run tools/zenodo.py <slug> --reserve      # reserve the DOI and write it into the article
    uv run tools/zenodo.py <slug> --pdf <file>   # put that PDF, the source and the details in the draft
    uv run tools/zenodo.py <slug> --publish      # publish the draft as it stands: the DOI goes live
    uv run tools/zenodo.py <slug>                # as --pdf, with a PDF printed here
    ... --sandbox                                # any of these on sandbox.zenodo.org, to rehearse

The token is read from ZENODO_TOKEN, or ZENODO_SANDBOX_TOKEN with --sandbox: a personal token
with the deposit:write and deposit:actions scopes (Zenodo, Applications, Personal access tokens).

The steps, in order. --reserve makes a draft on Zenodo and writes two lines into the article's front
matter. `doi:` is the DOI of all versions, which always resolves to the latest: the page and the
PDF cite it (the owner chose that on 30 December 2026). `doi_version:` is this version's own, and
a later run finds the draft again from it. Open a pull request with those lines: CI prints the PDF,
in the fonts the site's own PDFs have. --pdf puts that file in the draft, and replaces the details
and the files.

With the PDF goes the article's source, as a zip: its text, and the data and the code of its
figures. The owner asked on 28 December 2026 whether the code goes in too: a link to GitHub is not
an archive. The zip is made from what is committed, and its note names the commit.

The owner checks the draft on Zenodo. --publish then sends nothing new: what was checked is what
goes live. Publishing is permanent: correct a published article with a new version on Zenodo. Merge
the pull request after it, so the site never shows a DOI that does not resolve.
"""

import argparse
import html
import io
import json
import os
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))  # run as a script: the builder and the PDF tool sit one folder up

import build  # noqa: E402
from tools.make_pdfs import make_pdfs  # noqa: E402

API = {False: "https://zenodo.org/api", True: "https://sandbox.zenodo.org/api"}
SANDBOX_DOI = "10.5072/"  # the sandbox's DOIs resolve nowhere, so one must never reach the site
REPOSITORY = "https://github.com/kgdunn/learnche-site"
SHARED = re.compile(r'from "/site-assets/(js/[\w.-]+)"')  # a script of the site that an article's figure imports
NOTE = """{title}
{author}, {date}. {url}
doi:{doi}. License: CC BY-SA 4.0 (see LICENSE).

The source of this article, as in {repository} at commit {commit}.

content/posts/{slug}/
    The text (index.md), with the data and the code of its figures. A Python file says at its top
    how to run it.
static/js/
    The site's own code that those figures import, where they import any.

To build the page as the site shows it, with its templates and styles, get the repository at that
commit and run: uv run build.py
"""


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
        f'<p>Read it online, with its interactive figures: <a href="{url}">{url}</a></p>'
        "<p>The zip file is the article's source: its text, and the data and the code of its figures.</p>",
        "publication_date": post.date.isoformat(),
        "access_right": "open",
        "license": "cc-by-sa-4.0",
        "keywords": post.tags,
        "language": "eng",
        "related_identifiers": related,
    }


def write_doi(source: Path, doi: str, version: str) -> None:
    """Add `doi: ...` (all versions, cited) and `doi_version: ...` (this one) as the last lines of the front matter."""
    head, separator, body = source.read_text()[4:].partition("\n---\n")
    source.write_text(f"---\n{head}\ndoi: {doi}\ndoi_version: {version}{separator}{body}")


def all_versions(version: str, deposition: dict) -> str:
    """The DOI that resolves to the latest version: Zenodo's prefix with the number of the record of all versions."""
    return f"{version.rpartition('.')[0]}.{deposition['conceptrecid']}"


def commit(paths: list[Path]) -> str:
    """The commit that holds these files as they are now. A published record cannot change, so it must match one."""

    def git(*words: str) -> str:
        return subprocess.run(["git", *words], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()

    if changed := git("status", "--porcelain", "--", *map(str, paths)):
        sys.exit(f"Commit these first, so that the archive matches a commit:\n{changed}")
    return git("rev-parse", "HEAD")


def source_zip(post: build.Post, doi: str) -> bytes:
    """The article's source as a zip: its folder, the site's scripts that its figures import, the license and a note."""
    folder = ROOT / "content/posts" / post.slug
    own = sorted(path for path in folder.rglob("*") if path.is_file() and "__pycache__" not in path.parts)
    # One level deep is enough: no script of the site imports another.
    shared = {name for path in own if path.suffix == ".js" for name in SHARED.findall(path.read_text())}
    files = [*own, *(ROOT / "static" / name for name in sorted(shared)), ROOT / "LICENSE"]
    note = NOTE.format(
        title=post.title,
        author=build.SITE["author"],
        date=f"{post.date.day} {post.date:%B %Y}",
        url=f"{build.SITE['url']}{post.url}",
        doi=doi,
        repository=REPOSITORY,
        commit=commit(files),
        slug=post.slug,
    )
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as packed:
        for name, content in [
            ("README.txt", note.encode()),
            *((str(f.relative_to(ROOT)), f.read_bytes()) for f in files),
        ]:
            # ZipInfo carries no time of day: the same commit gives the same bytes
            packed.writestr(zipfile.ZipInfo(name), content, zipfile.ZIP_DEFLATED)
    return data.getvalue()


def archive(
    slug: str,
    sandbox: bool = False,
    dry_run: bool = False,
    reserve: bool = False,
    publish: bool = False,
    pdf: Path | None = None,
) -> None:
    source = ROOT / "content/posts" / slug / "index.md"
    if not source.exists():
        sys.exit(f"No article {source.relative_to(ROOT)}")
    meta, _ = build.split_front_matter(source.read_text())
    posts = {post.slug: post for post in build.build(include_drafts=True)}
    details = metadata(posts[slug], meta)
    if dry_run:
        print(json.dumps(details, indent=2))
        return

    doi, version = meta.get("doi"), meta.get("doi_version")
    if bool(doi) != bool(version):
        sys.exit(f"{slug} needs both doi: (all versions) and doi_version: (this version), or neither.")
    if doi and doi.startswith(SANDBOX_DOI) != sandbox:
        sys.exit(
            f"{slug} carries the DOI {doi}, which is not from {'the sandbox' if sandbox else 'zenodo.org'}. "
            "Delete its doi: line first."
        )
    api = API[sandbox]
    token = os.environ.get("ZENODO_SANDBOX_TOKEN" if sandbox else "ZENODO_TOKEN") or sys.exit("No Zenodo token set")
    body = {"metadata": {**details, "prereserve_doi": True}}
    if version:  # a draft from an earlier run: a Zenodo DOI ends in the record's number
        deposition = call("GET", f"{api}/deposit/depositions/{version.rpartition('.')[2]}", token)
        if deposition["submitted"]:
            sys.exit(f"Already published as https://doi.org/{version}: make a new version on Zenodo instead.")
        if doi != all_versions(version, deposition):  # checked before anything is sent: the PDF cites `doi`
            sys.exit(f"{slug} cites {doi}, and Zenodo's DOI of all versions is {all_versions(version, deposition)}.")
    elif publish or pdf:  # a PDF printed before the DOI was reserved does not carry it
        sys.exit(f"{slug} has no DOI yet: reserve one first, with --reserve.")
    else:
        deposition = call("POST", f"{api}/deposit/depositions", token, body)
        version = deposition["metadata"]["prereserve_doi"]["doi"]
        doi = all_versions(version, deposition)
        write_doi(source, doi, version)
        print(f"Reserved {doi} (this version: {version}), written into {source.relative_to(ROOT)}")

    names = (f"{slug}.pdf", f"{slug}-source.zip")
    if publish:  # nothing is sent again: what the owner checked in the draft is what goes live
        if {held["filename"] for held in deposition.get("files", [])} != set(names):
            sys.exit(f"The draft should hold two files, the PDF and the source: see {deposition['links']['html']}")
        live = call("POST", deposition["links"]["publish"], token)
        if live.get("conceptdoi") != doi:  # Zenodo names it only now: the site must not cite another
            sys.exit(f"Published, but Zenodo's DOI of all versions is {live.get('conceptdoi')}, not {doi}: no merge.")
        print(f"Published: https://doi.org/{doi} (this version: https://doi.org/{version})")
        return
    if reserve:
        print(f"Commit the doi lines in {source.relative_to(ROOT)}; then upload the PDF that CI prints, with --pdf.")
        return
    packed = source_zip(posts[slug], doi)  # first: it stops here when the article is not committed
    deposition = call("PUT", deposition["links"]["self"], token, body)
    if not pdf:
        build.build(include_drafts=True)  # again, so the page and the PDF carry the DOI
        pdf = make_pdfs([slug])[0]
    for old in deposition.get("files", []):
        call("DELETE", old["links"]["self"], token)
    for name, content in zip(names, (pdf.read_bytes(), packed), strict=True):
        call("PUT", f"{deposition['links']['bucket']}/{name}", token, content)
    print(f"Draft ready to check: {deposition['links']['html']}\nPublish it with --publish, once it is checked.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug", help="the article's folder name in content/posts/")
    parser.add_argument("--sandbox", action="store_true", help="use sandbox.zenodo.org, to rehearse")
    step = parser.add_mutually_exclusive_group()
    step.add_argument("--dry-run", action="store_true", help="print the record's details; send nothing")
    step.add_argument("--reserve", action="store_true", help="reserve the DOI and write it into the article")
    step.add_argument("--pdf", type=Path, help="upload this PDF, as CI printed it, in place of one printed here")
    step.add_argument("--publish", action="store_true", help="publish the draft as it stands: the DOI goes live")
    args = parser.parse_args()
    archive(args.slug, args.sandbox, args.dry_run, args.reserve, args.publish, args.pdf)
