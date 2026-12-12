# Release steps

In order, each with whose it is. "Managing session" is the Claude session that manages this repository (DECISIONS
row 2); "Swanson" is David T. Swanson.

## Operation 1

1. **Managing session, after verifying operation 1.** Create the public GitHub repository
   `davidtswanson903.github.io`. Add it as the remote `origin` and push `main`.
2. **Managing session.** Enable Pages with the source "GitHub Actions". The workflow `.github/workflows/pages.yml`
   runs `make check` on the pushed tree and, if it passes, deploys the committed `site/` (DECISIONS row 13).
   - Every action is pinned by the commit of its latest release, read from GitHub before the first push:
     checkout v7.0.1, setup-uv v10.4.2, configure-pages v6.0.0, upload-pages-artifact v5.0.0, deploy-pages
     v5.0.1.
   - The check job skips the tests that need what only a local machine holds: `test_release_is_the_tag`, which
     reads a local clone of each paper's repository, and `test_cached_zip`, which reads the zip `make fetch`
     keeps in `cache/`. Every other test runs.
3. **Managing session.** Open https://davidtswanson903.github.io/ and
   https://davidtswanson903.github.io/papers/credit-not-integrity/. Check:
   - the PDF opens, and the served bytes' md5 is the record's, 88b208911bbdf62796c91b3e895e5ea1;
   - `robots.txt` and `sitemap.xml` are served, and an unknown address gives the 404 page.
4. **Swanson.** Google Search Console:
   - Add the URL-prefix property https://davidtswanson903.github.io/ and choose verification by HTML file.
   - Put the file's name, as Google gives it, in `papers.yaml` under `site.google_verification_file`. The build
     writes the file into `site/`; nothing is typed into a page. Then run `make build` and `make check`, and commit;
     the managing session pushes.
   - Verify, then submit `sitemap.xml`. Bing Webmaster Tools is optional.
5. **Swanson, unless they hand it over.** On Zenodo, edit credit-not-integrity's paper record (10.5281/zenodo.24825751)
   and its repository record (10.5281/zenodo.24825724). In related works, add
   https://davidtswanson903.github.io/papers/credit-not-integrity/ with the relation "Is documented by". This is a
   metadata edit, with no new version.
6. **Swanson, unless they hand it over.** Set credit-not-integrity's GitHub About website to
   https://davidtswanson903.github.io/papers/credit-not-integrity/. That is another repository, which the word on
   this one does not cover.
7. **Swanson.** About six weeks after the site is live, search Google Scholar for the exact title, "Credit, not
   integrity: the rules on AI and authorship in research publishing".
   - If it is missing, read the inclusion page's troubleshooting and write to scholar-support@google.com with the
     page's address.
   - Then ROADMAP operation 2's fallback: a Scholar copy with a larger title, swapped in at the same address.
   - The last resort is adding the paper to the Scholar profile by hand.

## Operation 2

1. **Managing session, after verifying operation 2.** Push `main`. The workflow runs `make check` on the pushed
   tree and, if it passes, deploys the committed `site/`.
2. **Managing session.** Open the publications page and the three new pages:
   - https://davidtswanson903.github.io/papers/a-shortage-called-a-standard/
   - https://davidtswanson903.github.io/papers/failure-that-did-not-happen/
   - https://davidtswanson903.github.io/papers/failure-that-did-not-happen-companion/

   Check:
   - the publications page lists the four papers, newest first, then by title;
   - each PDF opens, and the served bytes' md5 is the committed one: a-shortage-called-a-standard
     6c80d99c151dd4472fe26aff23034c2c and the book 8836c8eb0bcd83b9ee56bd656f7957a1, the records'; the
     companion's Scholar copy 3a67a93a5c8a697f1bf8aaa71539ea1e; credit-not-integrity's is still
     88b208911bbdf62796c91b3e895e5ea1;
   - the book's and the companion's pages link each other under Related works;
   - `sitemap.xml` lists the four pages.
3. **Swanson, unless they hand it over.** On Zenodo, in related works, add each paper's page with the relation "Is
   documented by", a metadata edit with no new version:
   - a-shortage-called-a-standard's paper record (10.5281/zenodo.24828356) and its repository record
     (10.5281/zenodo.24825537): https://davidtswanson903.github.io/papers/a-shortage-called-a-standard/;
   - the book's record (10.5281/zenodo.24449243):
     https://davidtswanson903.github.io/papers/failure-that-did-not-happen/;
   - the companion's record (10.5281/zenodo.24449605):
     https://davidtswanson903.github.io/papers/failure-that-did-not-happen-companion/.
4. **Swanson, unless they hand it over.** Set the GitHub About website of `a-shortage-called-a-standard` and of
   `failure-that-did-not-happen-companion` to its page. Those are other repositories, which the word on this one
   does not cover.
5. **Swanson.** Search Console is as in operation 1, step 4: the sitemap carries every page, so there is nothing
   more to submit.
6. **Swanson.** About six weeks after each new page goes live, search Google Scholar for its exact title:
   - "A shortage called a standard: scholarly publishing's answer to AI-assisted submissions";
   - "The Failure That Did Not Happen: Prevention, Reform and the Limits of Institutional Response";
   - "The Failure That Did Not Happen: Mathematical Companion".

   If a-shortage-called-a-standard or the book is missing, ROADMAP operation 2's fallback: a larger-title copy at
   the same address. If any is missing, read the inclusion page's troubleshooting and write to
   scholar-support@google.com with the page's address; the last resort is adding the paper to the Scholar profile
   by hand.

## Operation 4

1. **Managing session, after verifying operation 4.** Push `main`. The workflow runs `make check` on the pushed
   tree and, if it passes, deploys the committed `site/`. Nothing in the paper repositories, on Zenodo or on GitHub
   but this repository changes.
2. **Managing session.** Open the home page and the four repositories' pages:
   - https://davidtswanson903.github.io/code/a-shortage-called-a-standard/
   - https://davidtswanson903.github.io/code/credit-not-integrity/
   - https://davidtswanson903.github.io/code/failure-that-did-not-happen-companion/
   - https://davidtswanson903.github.io/code/record-conditioned-gravity/

   Check:
   - the home page's Code section lists the four, in name order, after Publications;
   - each page equals the committed file byte for byte, and its README, its file list and a few of its links to
     GitHub open at the ref;
   - each of the three paper pages with a repository links its repository's page under Repository;
   - `sitemap.xml` lists the four pages with the five it listed before.
3. **Swanson, optionally.** In Search Console, resubmit `sitemap.xml`. Google rereads it on its own, so this only
   hastens it.
4. **Swanson, optionally.** credit-not-integrity and a-shortage-called-a-standard had no GitHub About description,
   so their pages had no lead and no meta description. A description set on GitHub joins at the next rebuild
   (below). Done: both were set at Swanson's word on 11 December 2026 and joined in operation 5 (DECISIONS row 50).

**Later, at each rebuild.** When a public repository gains a release tag (cut-structure, when its v1.0.3 is pushed),
a new public repository appears, or a description or release changes: `make fetch-code`, `make build`,
`make check`, and commit; the managing session pushes. Where papers.yaml ties the repository to an archive record,
that record must hold the repository's zip at the new ref, or `make fetch` and `make build` stop until papers.yaml
names the record that does.

## Operation 5

1. **Managing session, after verifying operation 5.** Push `main`. The workflow runs `make check` on the pushed
   tree and, if it passes, deploys the committed `site/`. Nothing in any other repository, on Zenodo or on GitHub
   but this repository changes.
2. **Managing session.** Open the home page, `robots.txt` and the five repositories' pages:
   - https://davidtswanson903.github.io/code/a-shortage-called-a-standard/
   - https://davidtswanson903.github.io/code/credit-not-integrity/
   - https://davidtswanson903.github.io/code/failure-that-did-not-happen-companion/
   - https://davidtswanson903.github.io/code/nested-flow-equations-deposit/
   - https://davidtswanson903.github.io/code/record-conditioned-gravity/

   Check:
   - each equals the committed file byte for byte, and so does `sitemap.xml`;
   - the publications page's first entry is "The Einstein, Maxwell, Schrödinger and Schrödinger–Newton equations
     derived from the nested-flow equations", Preprint, 2026-12-11, and its link opens
     https://davidtswanson903.github.io/nested-flow-equations-deposit/paper/, the paper's page on its own site;
   - `robots.txt` names https://davidtswanson903.github.io/sitemap.xml and then
     https://davidtswanson903.github.io/nested-flow-equations-deposit/sitemap.xml;
   - the Code section lists the five, credit-not-integrity and a-shortage-called-a-standard with their
     descriptions, which are also their pages' leads;
   - nested-flow-equations-deposit's page shows tag v0.1.0, the DOI 10.5281/zenodo.25112507, its paper under Papers
     linking that page, and its README's formulas as their TeX source;
   - https://davidtswanson903.github.io/papers/nested-flow-equations-deposit/ gives the 404 page.
3. **Swanson.** Nothing new. Submitting the paper's own site's sitemap in Search Console is a step of that
   repository's own release checklist.

**Later.** When a paper's own site changes its page or sitemap, or another paper gets a site of its own: papers.yaml's
`own_sites` names it, then `make fetch NAME=<name>`, `make build`, `make check`, and commit; the managing session
pushes. The page's canonical link, `citation_doi` and `citation_title` must tie to the record and the sitemap must list
the page, or `make fetch` and `make build` stop.
