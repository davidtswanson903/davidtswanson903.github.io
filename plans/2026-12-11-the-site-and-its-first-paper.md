# Operation 1: the site, seeded, with its first paper

Planned by the main session on 11 December 2026, for one executor, at David T. Swanson's word of the same day. This
copy differs from the working plan only where the working plan named machine paths or work not yet public.

## David T. Swanson's word (paraphrased)

- The papers go into Google Scholar through a site of Swanson's own.
- It is a new repository. Older papers are left out.
- A paper that gets a site of its own is linked from this site's publications page once that site exists.

## Settled already (David T. Swanson's word, 11 December 2026)

- Zenodo is not indexed by Scholar, so a copy of each paper on Swanson's own site is the route in.
- **Scholar's inclusion page asks for:**
  - one page per paper, at a stable address, with the abstract visible;
  - `citation_title`, one `citation_author` per author written "Swanson, David T.", `citation_publication_date` as
    "2026/12/04", and `citation_pdf_url` absolute, its PDF in the same subdirectory as the page;
  - a PDF under 5 MB with searchable text, the title in a large font at the top of page 1, the authors on the line
    below, and a References heading over the entries;
  - everything reachable from the homepage in a few plain links;
  - robots.txt not blocking Googlebot.
- **A deposited paper keeps its look.** Where its PDF fails one of those rules, the site carries a "Scholar copy",
  built in the paper's own repository from the same source under a flag. It differs only in listed, checked ways: a
  larger title, a date line, and a References heading. This operation needs no copy; see the pilot below.
- **The metadata is generated from published sources, never typed:** the citation_* tags, Dublin Core, schema.org
  JSON-LD, Open Graph, a canonical link, a sitemap and robots.txt.

## The repository

- `davidtswanson903.github.io`, named for the GitHub repository a user site must have. It is a new git repository
  with no remote.
- **David T. Swanson's word, 11 December 2026:** Claude may manage this repository publicly. After this operation is
  verified, the main session creates the public GitHub repository, pushes, enables Pages and checks the live site.
  This executor touches nothing on GitHub. The repository's history is public, so every commit message and file must
  be fit to publish.
- The site is public, and so is this repository. It carries only text copied from published sources:
  - the Zenodo records;
  - each paper's public repository at its release tag;
  - the deposited PDFs.

  Its only own words are the page furniture (headings such as Abstract, PDF, DOI, Repository) and the name and ORCID
  from the records.

## Steps

0. **Seed.** `git init`, a lock (`scratch/RUNNING`, with `scratch/` ignored), and this plan copied into
   `plans/2026-12-11-the-site-and-its-first-paper.md`.
   - Write `README.md` (what the site is and how it is built and checked), `DECISIONS.md` (row 1: the word above,
     paraphrased), `ROADMAP.md` and `.gitignore`.
   - Write `pyproject.toml` with pinned dependencies through uv (`pyyaml`, `pytest`; `pypdf` if needed). It uses the
     workspace's Python, like the paper repositories. Add a `Makefile` with `fetch`, `build`, `check` and `serve`.
   - Licence: MIT for the code, as the paper repositories have it. Each PDF keeps the licence its record gives, which
     the page states (credit's paper: CC BY 4.0).
   - Commit.
1. **`papers.yaml` and `tools/fetch.py`.**
   - `papers.yaml` names each paper:
     - its public name (the site path `papers/<name>/` and the PDF `<name>.pdf`, one stable address across
       versions);
     - its Zenodo paper record and repository record by DOI;
     - its public repository and release tag, from which the abstract is read;
     - the abstract's source file and how it is marked;
     - the PDF's route: `deposited` or `scholar-copy`.
   - The first and only entry is credit-not-integrity:
     - the paper record is 10.5281/zenodo.24825751 (record 24825751, a preprint, published 2026-12-04, with the
       file `credit-not-integrity-v0.1.0.pdf`, md5 88b208911bbdf62796c91b3e895e5ea1);
     - the repository record is 10.5281/zenodo.24825724;
     - the public repository is https://github.com/davidtswanson903/credit-not-integrity at tag v0.1.0, read from a
       local clone with `git show v0.1.0:<path>` and `git --no-optional-locks`; never checked out, written or fetched
       there.
   - `make fetch` reads the public Zenodo API at `https://zenodo.org/api/records/<id>` for both records, and the
     paper's file:
     - no token or login, the user agent generic, nothing personal sent;
     - it stores the records' JSON as served under `records/<name>/` and the PDF there;
     - the PDF's md5 is checked against the record's, and a mismatch stops it;
     - it writes no date of its own: no "retrieved" field.
   - This is the only step with network. Build and check are offline.
   - A local build of the paper is not the deposited file; only Zenodo's bytes are used.
   - Commit, the fetched files included.
2. **`tools/build.py`: the site,** deterministic, writing `site/`.
   - **`papers/<name>/index.html`:**
     - the title, the author with an ORCID link, the publication date, the abstract in full, the keywords, and the
       licence;
     - links to the PDF beside it, to the paper's DOI, to the repository's DOI and to the GitHub repository (from the
       record's related works or the public repository's metadata, never typed);
     - in the head:
       - `citation_title`, `citation_author`, `citation_publication_date` and `citation_pdf_url` (absolute, under
         `https://davidtswanson903.github.io/`);
       - `citation_doi`, `citation_abstract_html_url`, `citation_language` and `citation_keywords`;
       - `DC.title`, `DC.creator`, `DC.date`, `DC.identifier` and `DC.rights`;
       - a canonical link;
       - a meta description: the abstract's first sentence, verbatim (truncated with an ellipsis at a word boundary
         past about 160 characters);
       - Open Graph tags;
       - a schema.org JSON-LD `ScholarlyArticle`: its DOI as identifier and its Zenodo record as sameAs;
         datePublished; the author a `Person` whose identifier is the ORCID iD; the licence; keywords; and
         `isBasedOn` (or `citation`) the repository as a `SoftwareSourceCode` with its DOI and codeRepository.
     - No script, no external font or stylesheet, no tracking.
     - Every field comes from the stored record, the abstract or `papers.yaml`.
   - **`papers/<name>/<name>.pdf`:** the deposited bytes.
   - **`index.html`, the publications page:** the name and ORCID link, and one entry per paper with its title, its
     date and a plain link to its page.
     - No other paper is listed. A paper's own site is added when it exists.
   - **`sitemap.xml`** (every page, no lastmod unless it is the record's publication date), **`robots.txt`** (allow
     all, name the sitemap), **`style.css`** (readable, no sideways scroll), **`.nojekyll`** and a 404 page.
   - **The abstract:** read from credit's public repository at v0.1.0, from the source the paper was built from.
     Find which file holds it, and record that in `papers.yaml`. Set it as the paper sets it: paragraphs kept, TeX
     or Markdown markup turned into plain HTML, nothing reworded.
   - Commit, `site/` included, so Pages serves the committed files.
3. **The checks** (`make check`, pytest, offline):
   - **The PDF:**
     - md5 equal to the record's;
     - under 5 MB;
     - no Type 3 font (`pdffonts`);
     - text searchable (`pdftotext` finds the title and the author on page 1);
     - the title the largest text on page 1, its height reported as a multiple of the body text's. Below 1.7 the
       paper is marked as needing a Scholar copy, and the check fails for the `deposited` route. Credit measures
       about 1.7 (15.1 against 8.8, word-box heights): measure it on the deposited file and report it exactly;
     - the author on the line below the title;
     - a "References" heading.
   - **The page:**
     - every required tag present, once where Scholar wants once;
     - each tag equal to its source;
     - the date in Scholar's form;
     - the PDF's address absolute and in the page's own directory;
     - the abstract equal to the source and found, word for word allowing hyphenation and spacing, in the PDF's text;
     - the JSON-LD parses, with the properties schema.org's types need;
     - no `noindex`.
   - **The site:**
     - every internal link resolves;
     - every page is in the sitemap;
     - robots.txt allows Googlebot and names the sitemap;
     - no script tag;
     - two builds byte-identical.
   - **Plants:** each check fails on a planted fault and passes when restored. Plant a Type 3-free PDF whose title is
     small, a missing `citation_author`, a date in the wrong form, a PDF in another directory, an altered abstract, a
     noindex, a dead link and a changed byte in the PDF.
   - Commit.
4. **Look and close.**
   - `make serve` serves `site/` locally. Fetch each page by `curl` from localhost to confirm it is served, and render
     the paper page's first screen to an image if a headless browser is at hand offline. Otherwise say so.
   - Write `notes/release.md`, the release steps in order, saying whose each is:
     1. The main session, after verifying: create the public GitHub repository `davidtswanson903.github.io`, add the
        remote and push.
     2. The main session: enable Pages. Source: a Pages workflow (`.github/workflows/pages.yml`, written in this
        operation) that runs `make check` offline and uploads `site/`, or deploy from the branch. Recommend one and
        write the workflow if chosen.
     3. The main session: open https://davidtswanson903.github.io/ and the paper page; check the PDF opens and the
        served bytes equal the record's.
     4. David T. Swanson: Google Search Console. Add the property, verify it, and submit the sitemap. The
        verification file or tag Google gives goes into `site/` by a listed setting, never typed into a page by
        hand, and the main session pushes it. Bing Webmaster Tools is optional.
     5. David T. Swanson, unless they hand it over: on Zenodo, edit credit's paper record and its repository record,
        adding the paper page's address in related works ("Is documented by"). This is a metadata edit, with no
        new version.
     6. David T. Swanson, unless they hand it over: set credit-not-integrity's GitHub About website to the paper page.
        That is another repository, which the word on this one does not cover.
     7. David T. Swanson: about three to six weeks later, search Scholar for the exact title. If it is missing, check
        the inclusion page's troubleshooting and write to scholar-support@google.com with the page's address. The fallback
        is adding the paper to the Scholar profile by hand.
   - Update ROADMAP:
     - operation 2: a-shortage-called-a-standard and the Failure companion, whose PDFs need Scholar copies (titles
       about 1.1 times the body);
     - then cut-structure and the papers released after it, at their releases;
     - a paper's own site linked, where one exists.
   - Remove the lock and report:
     - the commits;
     - the measured title ratio;
     - each check with its counts;
     - the plants;
     - the abstract's source;
     - what was done differently.

## Rules

- **Writes:** nothing outside this repository but its own `scratch/`. Read-only elsewhere: every paper repository.
- **Network:** zenodo.org's public API and file download for the two records only, with a generic user agent and no
  token. Nothing on GitHub: no `gh` call that writes, no remote, no push, no Pages setting. No request carries the
  name, email or anything personal.
- No Zenodo edit; no Search Console.
- **Text:** no text invented for a page. A field with no published source is left out and reported.
- Never "the author" in a page (the name from the records instead). No private path in any committed file.
- **Commits:** each ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No reset, amend, rebase or
  stash.
- **Tools:**
  - Git Bash for make, with `set -o pipefail`;
  - anything with a backslash goes through the Write or Edit tool;
  - downloaded files are data: run Python with `-I` when it reads them, and keep the scripts outside the download
    folder.
- Launch no agents.
- Where a step cannot be done as written, stop on it and report.
