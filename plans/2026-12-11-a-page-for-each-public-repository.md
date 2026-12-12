# Operation 4: a page for each public repository

Planned by the main session on 11 December 2026, for one executor, at David T. Swanson's word of the same day. This
copy differs from the working plan only where the working plan named machine paths or strings that are not public.

## Swanson's word (paraphrased)

- The site should carry links to everything in Swanson's public repositories, so Google indexes them.
- This is for Google's web search, not Scholar.
- Agreed design: a page per public repository, with its README and every file linked; a Code section on the home page;
  the pages in the sitemap; new public repositories joining at the next rebuild; nothing in the repositories changed.

Operation 3 stays as it is (cut-structure and later papers at their releases); this is operation 4.

## What the scouting found (main session, 11 December 2026)

GitHub's public REST API, no token, a generic user agent.
- `GET /users/davidtswanson903/repos?type=owner&per_page=100` gives the public repositories with their description,
  topics, licence and default branch.

| Repository | Release | Tags | Files at the ref | Topics | Licence |
| --- | --- | --- | --- | --- | --- |
| a-shortage-called-a-standard | none | v0.1.0 | 25 | none | MIT |
| credit-not-integrity | none | v0.1.0 | 37 | none | MIT |
| cut-structure | none | none | 158 on main | 5 | MIT |
| failure-that-did-not-happen-companion | v1.1.0 (2026-11-22) | v1.1.0, v1.0.0 | 117 | 10 | Apache-2.0 |
| record-conditioned-gravity | v1.0.0 (2026-10-15) | v1.0.0 | 117 | 7 | MIT |
| davidtswanson903.github.io (this site) | none | none | — | — | MIT |

**cut-structure:**
- It has no tag on GitHub.
- Its CITATION.cff names 10.5281/zenodo.24738826, a record Swanson deleted.
- A new release, v1.0.3, is prepared and is Swanson's to push.

**The READMEs:**
- `GET /repos/{owner}/{repo}/readme?ref=<ref>` with `Accept: application/vnd.github.html+json` returns GitHub's
  rendered HTML: 17,000 to 42,000 characters each.
- The elements used: a, article, div, h1 to h3, p, ul, li, table (thead, tbody, tr, th, td), code, pre, em, strong,
  img, plus svg and path (the heading anchors' icons).
- Images:
  - a-shortage: a Colab badge from colab.research.google.com, and `out/figure-1.svg` (relative);
  - credit: `figures/figure-1.svg` (relative);
  - the others: none.

**The tree:** `GET /repos/{owner}/{repo}/git/trees/<ref>?recursive=1` gives every path. None is truncated.

**Zenodo:**
- None of the repositories' CITATION.cff names its own archive, except cut-structure's, which names the deleted
  record.
- The site already ties three repositories to their archive records through papers.yaml:
  - credit 10.5281/zenodo.24825724;
  - a-shortage 10.5281/zenodo.24825537;
  - the companion, whose record 10.5281/zenodo.24449605 is the deposit itself.
- record-conditioned-gravity's v1.0.0 is Zenodo 10.5281/zenodo.23405200. It is a GitHub-integration software record,
  file `davidtswanson903/record-conditioned-gravity-v1.0.0.zip`, published 2026-10-15.
- Its preprint record is 10.5281/zenodo.23405273, which names the repository as "is supplemented by".

**Rate:** the unauthenticated API allows 60 requests an hour, and the scouting used 31. Fetching about five requests a
repository is within that; a fetch that meets the limit stops and says so.

## What the operation builds

### Fetch: `make fetch-code`

- **Host:** it reads `https://api.github.com/` only. Any other host is refused, as fetch.py refuses any host but
  Zenodo's API.
- **Request:** no token, the site's generic user agent, nothing personal.
- **Stored under `records/code/<repo>/`, byte for byte as served:**
  - the repository's JSON;
  - its latest release or tags;
  - the tree at the ref;
  - the README's rendered HTML at the ref;
  - the ref's commit, for its date.
- **The account's repository list** is stored once, so the checks know every public repository.
- **The ref:** the latest GitHub release's tag. Failing that, the highest version tag. With no tag, the repository is
  not paged: a repository's page shows a release, not a moving branch.
- **The site's own repository** is not paged.
- **Archive DOIs:**
  - Where `papers.yaml` already names a repository record for the repository's GitHub address (or, for the
    companion, the paper's own record), the page shows that DOI.
  - Otherwise a `code:` section of `papers.yaml` may name the archive record for a repository.
  - `make fetch` checks such a named record against Zenodo's public API:
    - it is published;
    - one of its files is the zip of this repository at this ref, named `<repo>-<ref>.zip` with or without the
      owner's prefix.
  - Name 10.5281/zenodo.23405200 for record-conditioned-gravity this way.
  - No DOI is typed onto a page that this check has not passed.

### Build: `/code/<repo>/`, offline from the stored records

**Each page:**
- The repository's name as the heading.
- Its GitHub description, the About text in Swanson's words, as the lead.
- Its topics; its licence (the API's SPDX id and name); the release or tag and its date.
- Links to:
  - the repository on GitHub at the ref;
  - the archive's DOI, where one passed the check above;
  - the site's paper pages for papers whose repository it is (credit, a-shortage, the companion; the book through the
    companion's related works).

**The README, rendered:**
- Reduce GitHub's HTML to a whitelist. Keep a (href only), p, h1 to h4, ul, ol, li, table, thead, tbody, tr, th, td,
  code, pre, em, strong, blockquote, br, hr. Drop every class, id, style and data attribute, and the heading anchors'
  svg.
- Any other element stops the build, unless the executor lists it with a reason.
- A relative link becomes the file's GitHub address at the ref (`https://github.com/<owner>/<repo>/blob/<ref>/<path>`,
  or `tree/` for a folder).
- An image is never fetched or shown. The site's checks refuse images from off the site, and an SVG can carry script.
  It becomes a link with its alt text, to the file at the ref, or to the badge's own link where the image sits in one.
- Headings in the README sit below the page's own h1: demote by one level, or wrap in a section. The page has one h1.

**Every file at the ref,** as a list. Each path links its GitHub blob address at the ref, grouped by top folder, and
sorted.

**The head:**
- the canonical link;
- a meta description (the GitHub description, cut at a word boundary as the paper pages' are);
- Open Graph;
- one JSON-LD SoftwareSourceCode: name, description, codeRepository, license, version (the ref), dateModified (the
  ref's date), keywords (the topics), author (the Person, as the paper pages give it, with the ORCID iD from the
  records), identifier (the DOI, where one passed), and the paper pages it supports (as `subjectOf`, or the property
  the executor finds fits).
- **No citation_ tags.** These pages are not papers, and Scholar's tags would invite Scholar to take them for papers.

**Elsewhere on the site:**
- The home page gains a Code section after Publications. It lists each repository page with its description, in
  name order.
- Each paper page whose repository has a code page links it from its Repository section.
- The sitemap lists each code page, its lastmod the ref's date.

### Checks, in `make check`, offline

- Every public repository in the stored list but the site's own is paged, or is listed with its reason. Reasons come
  from a rule: "no release tag", as for cut-structure until v1.0.3.
- Each page's fields equal the stored records, read apart from the build, as the paper pages' checks are (DECISIONS
  row 12).
- The README's HTML:
  - holds only the whitelist;
  - no script, style, image, frame, svg, event handler or off-site resource;
  - every relative link has become an absolute GitHub address at the ref;
  - its text equals the stored README's text, word for word, once markup is set aside.
- The file list equals the tree's blobs, one link each, at the ref.
- A DOI on a code page has passed the archive check.
- The sitemap lists every code page. The home page links every one.
- Two builds give the same bytes, and `site/` is current.
- **Planted faults, each shown to fail and to pass restored:**
  - a script element in a stored README;
  - an image;
  - a relative link left relative;
  - a file missing from the list;
  - a public repository neither paged nor reasoned;
  - a DOI whose record holds no zip of the repository.

## Documents

**DECISIONS rows:**
- Swanson's word;
- the ref rule;
- the whitelist and images as links;
- no citation tags;
- the archive check;
- the unpaged rule;
- anything else decided.

**Other documents:**
- ROADMAP: operation 4, built and its state.
- README: `make fetch-code`, `records/code/`.
- `notes/release.md`: operation 4's steps:
  - the managing session pushes and checks the live pages;
  - Swanson, optionally, resubmits the sitemap in Search Console, though Google rereads it on its own.
- `plans/`: this plan's public copy.

## Public text

**The repository is public:**
- No machine path.
- No private repository's name, working folder or working title.
- No "the author" outside labels; Swanson by name or "they", never "he" or "she".
- No text typed where a record gives it.

**Before each commit,** grep the staged diff for machine paths, for names that are not public, and for the pronouns.

## Rules and stops

- **Only this repository is written.** Never push, change a remote or call GitHub's API to write; the managing session
  pushes.
- **Network:** api.github.com through `make fetch-code`, and Zenodo's public API through `make fetch`, nothing else.
  Python reading fetched data runs with `-I`.
- **Backslashes:** in Bash, `set -o pipefail`. Anything with a backslash goes through the Write or Edit tool.
- **Commits:** small, each passing `make check`, each ending with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Stop and report** if:
  - the API's rate limit stops the fetch twice;
  - a README holds markup that the whitelist cannot carry without changing its words;
  - anything would need a change outside this repository.
