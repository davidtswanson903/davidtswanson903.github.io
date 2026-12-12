# Site operation 5: a paper on its own site, and the refresh that brings it in

Planned by the managing session on 11 December 2026, for one executor. This copy differs from the working plan only
where the working plan named machine paths.

Repository: `davidtswanson903.github.io` (public; the managing session pushes, never the executor).

## Why

- At Swanson's word (11 December 2026) the GitHub About descriptions of credit-not-integrity and
  a-shortage-called-a-standard were set; their code pages gain a lead and a meta description at the next fetch.
- `make fetch-code` was run once by the managing session for that. It also brought in a newly public repository,
  `nested-flow-equations-deposit` (tag v0.1.0, commit 83759be, 207 files), so the stored list now holds it. The working
  tree carries that fetch uncommitted: three changed records and the new folder `records/code/nested-flow-equations-deposit/`.
- `make build` then stopped, as designed: that README carries GitHub's `<math-renderer>` (10 of them, each holding
  the formula's TeX source as text, e.g. `$\xi = 1$`), which the whitelist does not carry.
- That repository is a paper with its own site, live at https://davidtswanson903.github.io/nested-flow-equations-deposit/
  (its paper page `paper/`, its `sitemap.xml` and `robots.txt` answer 200). Its release checklist's step 10 asks
  this site for two additions, and ROADMAP's row "A paper's own site, where one exists, linked from the publications
  page" anticipated them:
  1. `robots.txt` names that site's sitemap, `https://davidtswanson903.github.io/nested-flow-equations-deposit/sitemap.xml`,
     beside this site's own;
  2. the front page's Publications list links that site's paper page, with no second page for the paper here.
- Its Zenodo records (from its README): the archive 10.5281/zenodo.25112507, the paper 10.5281/zenodo.25112521
  (its page's `citation_doi`; published 2026-12-11), the blueprint 10.5281/zenodo.25112567.
- Its GitHub About line, topics and website are still empty (its checklist's step 9, Swanson's act). Its code page
  therefore has no lead until a later fetch; that is expected, not a fault.

## Parts

### A. The math in a README

- `<math-renderer>` is carried as `<code>` holding its text exactly as stored (the TeX source with its `$` delimiters),
  every attribute dropped like any other. No script, no MathJax, no image.
- List it with its reason beside row 44's list (a new DECISIONS row), and in the README reduction's code.
- The README's words on the page still equal the stored README's (markup as spaces): the check is unchanged and must
  pass on all five pages.
- Plant: a formula's text changed on the page fails the words check; restored, it passes.

### B. The deposit's code page

- It is paged by the existing rule (tag v0.1.0). Tie its archive in papers.yaml (the `code` section, or the own-site
  entry of part C if that reads better; say which in the DECISIONS row): 10.5281/zenodo.25112507. `make fetch` stores
  it and the archive check holds it: published, with the repository's zip at v0.1.0.
- If the archive check fails, stop and report; do not loosen it.
- Under Papers, the page lists the deposit's paper, linking its own site's paper page (part C), and its JSON-LD
  gives it as `subjectOf`, a ScholarlyArticle identified by that page's address.

### C. A paper on its own site

- papers.yaml gains a section for papers whose page lives on a site of their own under this site's base, one entry
  per paper: its name (the repository's), its paper record's DOI (10.5281/zenodo.25112521), and its site's address
  (`https://davidtswanson903.github.io/nested-flow-equations-deposit/`), with the paper page and sitemap at the paths
  that site serves (`paper/`, `sitemap.xml`). Name the section plainly; record the choice.
- `make fetch` stores, as served:
  - the paper's Zenodo record, default and InvenioRDM JSON, as for every paper;
  - the own site's paper page and its sitemap. These come from this site's own host only
    (`davidtswanson903.github.io`), GET only, generic user agent, no redirect followed, no other host. Any other address
    is refused, as fetch.py already refuses any host but Zenodo's API.
- A fetch-time tie, which stops `make fetch` and `make build` (as row 41's archive check does):
  - the stored page's canonical link is the paper page's address;
  - its `citation_doi` is the record's DOI;
  - its `citation_title` is the record's title, case-folded as row 17 matches;
  - the stored sitemap lists the page.
- Build:
  - the Publications list gains the entry by the existing rule: title, the type word and the date, all from the
    stored record, in the list's existing order. It links the own site's paper page by its absolute address;
  - `robots.txt` gains `Sitemap: <own site>sitemap.xml` after this site's own line, one per own-site entry, in name
    order;
  - this site makes no page for the paper: no `papers/<name>/`, no PDF, no citation or Dublin Core tags for it. This
    site's `sitemap.xml` does not list the own site's pages.
- Checks in `make check`, apart from the build (row 12's principle), each with a planted fault that fails and passes
  restored:
  - `robots.txt` names this site's sitemap and each own site's, and no other;
  - the home entry: title, type and date from the stored record, linking the page;
  - no `papers/<name>/` page and no PDF for an own-site paper;
  - the stored page's tie (canonical, DOI, title) and the sitemap's listing of the page;
  - the code page's Papers entry and JSON-LD `subjectOf` for it.
  - Plants include: the robots line removed; the home entry linking elsewhere; a stored page whose `citation_doi`
    differs (the build stops); a page made under `papers/<name>/`.

### D. Refresh, docs, close

- Commit the refreshed records with the parts they need. The two descriptions show as leads on their code pages and
  in the home page's Code section; check them against the stored records, as the checks already do.
- If a refetch is needed, `make fetch-code` allows 60 unauthenticated requests an hour; 26 remained at the last fetch.
  Fetch by name where that keeps the list's tie (row 46), or wait.
- DECISIONS rows for every choice; ROADMAP: the "—" row becomes operation 5's, with its state; README's description
  of papers.yaml and records; `notes/release.md` gets operation 5's steps:
  - the managing session pushes and checks live: the home page's entry, `robots.txt` naming both sitemaps, the five
    code pages;
  - Swanson's are in the deposit's own checklist (step 11, Search Console's submission of its sitemap). Nothing new
    for Swanson here.
- Copy this plan into `plans/` as op 4's was.

## Checks before reporting

- `make check` passes. A clean export of HEAD (`git archive`, outside the repository, no `local.yaml`), run with the
  same environment as CI, passes.
- The email check (row 47) passes over the new records and pages.
- No private path, no working name, no "the author" outside labels, no he or she for Swanson in any added line.
- Every built page: no image, no svg, no script but JSON-LD, no relative link (the existing checks).

## Rules

- Commit locally only. Never push, never run `gh` against any repository, never change any GitHub or Zenodo setting.
- Network only through the repository's tools (`make fetch`, `make fetch-code`): Zenodo's API, GitHub's API and this
  site's own host as part C allows. Generic user agent, nothing personal, no login, no token.
- Read-only everywhere else. Never write to another repository.
- No email address in any stored record or file (row 47's check enforces it). Never print one.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Git Bash for make, `set -o pipefail`. Anything with a backslash, scratch scripts included, goes through the Write or
  Edit tool, never a heredoc, `sed`, `printf` or `python -c`. Python on downloaded data runs with `-I`.
- No reset, amend, rebase or stash of committed work.
- Launch no agents.
- Where a step cannot be done as written, stop on it and report.

## Report

Each part's outcome and commits; the DECISIONS rows; `make check` counts, local and in the clean export; each plant's
result; what the five code pages and the home page now show (the leads, the deposit's entry and link, robots.txt);
anything decided that this plan left open.
