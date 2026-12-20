# learnche.org: how I run it

The source of learnche.org: my profile, courses, publications and writing. A pull request into
`main` publishes, once its checks are green. Agents read `AGENTS.md`; this file is for me.

## Preview on my Mac

```bash
uv sync --dev                       # once
uv run build.py --drafts --serve    # http://localhost:8000, drafts and future articles included
```

## Write and publish an article

1. Make a folder `content/posts/<slug>/`: the slug becomes the address, `/blog/<slug>/`.
2. Put `index.md` in it, with any images, and start it with:

   ```markdown
   ---
   title: Running a model backwards for design
   date: 2027-01-15
   summary: One sentence for the list of articles and for LinkedIn's preview.
   tags: [designed experiments, PLS]
   draft: true
   ---
   ```

3. Preview it, then remove `draft: true`.
4. Open a pull request and merge it once it is green. A future `date` waits: the site is rebuilt
   every morning and the article appears on that day.
5. Share the address on LinkedIn: the preview card comes from the title, summary and first image.

What an article can hold:

| I write | Readers get |
|---|---|
| `$x_i$`, and `$$ ... $$` on lines of their own | Typeset equations |
| `![Caption](figures:least-squares/fit.png)` | A figure from my figures repository, fetched at build time |
| A code block that opens with ` ```python run ` | A Run button; the code runs in their browser, process-improve included |
| `<div class="scrolly">` around several images | A figure that changes frame as they scroll; each alt text is its caption |
| `<div class="demo" data-demo="my-demo.js">` | An interactive figure from a JavaScript file in the article's folder |
| `[^1]` and `[^1]: The note.` | Footnotes |

The R-squared article uses each of these: copy from it.

## Give an article a DOI

Needs a Zenodo personal token (Zenodo, Applications, Personal access tokens; scopes
`deposit:write` and `deposit:actions`) in `ZENODO_TOKEN`. Rehearse on sandbox.zenodo.org with its
own token in `ZENODO_SANDBOX_TOKEN`.

```bash
uv run tools/zenodo.py <slug> --dry-run    # what would be sent
uv run tools/zenodo.py <slug> --sandbox    # rehearse; then delete the doi: line it wrote
uv run tools/zenodo.py <slug>              # reserve the DOI and upload the PDF: a draft to check
uv run tools/zenodo.py <slug> --publish    # publish: permanent
```

Commit the `doi:` line it writes. The page's "Cite this article" box and the PDF then carry the DOI.

## Other changes

- Profile: `content/pages/about.md`. Courses, publications, projects: `data/*.yaml`.
- Menu, links, redirects from the old site's pages: `data/site.yaml`.
- Articles from Medium: `uv run tools/import_posts.py medium https://kgdunn.medium.com/feed`.
  It skips articles already here, so my edits to them are safe.

## One-time setup (to do)

- [ ] **Make `main` the default branch:** GitHub, the repository, Settings, General, Default branch.
- [ ] **Deploy key.** Reuse the book's key file if I still have it. Otherwise, on the Mac:

  ```bash
  ssh-keygen -t ed25519 -N "" -C "learnche-site deploy" -f ~/.ssh/learnche_site_deploy
  cat ~/.ssh/learnche_site_deploy.pub
  ```

  On the server, as `deploy`, add one line to `~/.ssh/authorized_keys`:

  ```bash
  ssh deploy@178.104.167.195
  ```

  ```bash
  nano ~/.ssh/authorized_keys
  ```

  The line, with the public key printed above in place of `ssh-ed25519 AAAA...`:

  ```
  restrict,command="/usr/bin/rrsync -wo /home/deploy/learnche/site" ssh-ed25519 AAAA... learnche-site deploy
  ```

  Then, on the Mac, the three repository secrets:

  ```bash
  gh secret set LEARNCHE_SSH_KEY -R kgdunn/learnche-site < ~/.ssh/learnche_site_deploy
  gh secret set LEARNCHE_SSH_USER -R kgdunn/learnche-site --body deploy
  ssh-keyscan -H 178.104.167.195 | gh secret set LEARNCHE_KNOWN_HOSTS -R kgdunn/learnche-site
  ```

  Record the new key in the hetzner-server README, in the same change.
- [ ] **Email `Kevin.Dunn@learnche.org`** (Migadu, as for factori.al): add learnche.org in Migadu,
  enter the DNS records it lists in Cloudflare (two MX, SPF, its verification TXT, three DKIM
  CNAMEs, DMARC), then create the mailbox `kevin.dunn`. Then add the address to the About page.
- [ ] **LinkedIn posts:** LinkedIn, Settings, Data privacy, Get a copy of your data: Articles and
  Posts. The zip goes into an importer still to write.
- [ ] **Page views at `/stats/`.** `tools/visits.py` runs the book's nightly counter over the same
  logs, for this site's pages, and writes `/_stats/site.json`. Until it runs, the counts stay
  hidden. On the server:

  ```bash
  ssh deploy@178.104.167.195
  sudo -v
  ```

  ```bash
  sudo git clone https://github.com/kgdunn/learnche-site.git /opt/learnche-site
  ```

  ```bash
  sudo nano /etc/cron.d/learnche-site-stats
  ```

  The one line, 20 minutes after the book's count:

  ```
  37 4 * * *  root  cd /opt/learnche-site && git pull -q --ff-only && python3 tools/visits.py >> /var/log/learnche-site-stats.log 2>&1
  ```

  Try it once, then check the file is served:

  ```bash
  sudo python3 /opt/learnche-site/tools/visits.py
  curl -s https://learnche.org/_stats/site.json | head -c 300
  ```

  Record the cron file in the hetzner-server README, in the same change.
- [ ] **Page-not-found page.** In the learnche.org site file under `/etc/caddy/` (find it with
  `sudo grep -rl "learnche.org" /etc/caddy/`), inside the site block:

  ```bash
  sudo nano /etc/caddy/<the site file>
  ```

  ```
  handle_errors {
      @missing expression {err.status_code} == 404
      handle @missing {
          rewrite * /404.html
          file_server
      }
  }
  ```

  Then validate as the caddy user and restart (never reload: the admin API is off):

  ```bash
  sudo -u caddy caddy validate --config /etc/caddy/Caddyfile
  sudo systemctl restart caddy
  ```

## Reminders

- [ ] **Medium, "Avoid R-squared":** the R comments say `R^2 = 0.657`. That is R's adjusted
  R-squared; R-squared is 0.691. Corrected here on 20 December 2026; correct it on Medium too.
- [ ] **Medium, "6 designs, 5 factors":** the OMARS design in kgdunn/figures was rebuilt on
  23 June 2026, the day after the article. The numbers now match the book: main-effect power 0.96,
  quadratic power 0.53 (was 0.46), information 10.0 (was 9.82), per-run D-efficiency 40.1% (was
  39.3%, so OMARS now ranks first), and the largest scaled prediction variance is lowest for OMARS
  (12.7), then the definitive screening design (13.6), against 38.8 for Box-Behnken. Swap in the
  three new figures. In the bonus code, `center_points=6` is now `n_center_points=6`.
- [ ] **Medium, "Same performance, different operating point":** the design table and FDS plot
  come from an earlier version of the case study; use the table and figure in the book.
- [ ] **Medium, "Why product development is difficult":** "an optimal solution is always in a
  nonlinear region" holds only without constraints; it now says "unconstrained".
- [ ] **Medium, typos fixed here:** "has be shown" and "compliment" (one extra experiment),
  "could only measure ... only" (keeping a model current), "the test of this article" (ideal
  tooling), "U$2,000" and "miniscule" (corporate training), "is often separate role" and
  "depending our roles" (data scientists), and seven in "Why product development is difficult".

## If a deploy goes wrong

Revert the change on `main` with a pull request: the workflow redeploys the version before. It
never deletes `/pid/`, the course wikis or `/ulendo/`, which other repositories deploy.

## License

Everything here, code and text and figures, is licensed
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as the book is: see `LICENSE`.
