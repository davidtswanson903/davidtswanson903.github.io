# Release steps

In order, each with whose it is. "Managing session" is the Claude session that manages this repository (DECISIONS
row 2); "Swanson" is David T. Swanson.

1. **Managing session, after verifying operation 1.** Create the public GitHub repository
   `davidtswanson903.github.io`. Add it as the remote `origin` and push `main`.
2. **Managing session.** Enable Pages with the source "GitHub Actions". The workflow `.github/workflows/pages.yml`
   runs `make check` on the pushed tree and, if it passes, deploys the committed `site/` (DECISIONS row 13).
   - At the first run, confirm that the major tags it names exist and run: `actions/configure-pages@v5`,
     `actions/upload-pages-artifact@v4`, `actions/deploy-pages@v4`, `astral-sh/setup-uv@v6`. Their commits could
     not be read offline, so pin each by commit then. `actions/checkout` is already pinned (v7.0.1).
   - The check job skips one test, `test_source_is_the_tag`, which needs a local clone of the paper's repository;
     every other test runs.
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
5. **Swanson, unless he hands it over.** On Zenodo, edit credit-not-integrity's paper record (10.5281/zenodo.24825751)
   and its repository record (10.5281/zenodo.24825724). In related works, add
   https://davidtswanson903.github.io/papers/credit-not-integrity/ with the relation "Is documented by". This is a
   metadata edit, with no new version.
6. **Swanson, unless he hands it over.** Set credit-not-integrity's GitHub About website to
   https://davidtswanson903.github.io/papers/credit-not-integrity/. That is another repository, which the word on
   this one does not cover.
7. **Swanson.** About six weeks after the site is live, search Google Scholar for the exact title, "Credit, not
   integrity: the rules on AI and authorship in research publishing".
   - If it is missing, read the inclusion page's troubleshooting and write to scholar-support@google.com with the
     page's address.
   - Then ROADMAP operation 2's fallback: a Scholar copy with a larger title, swapped in at the same address.
   - The last resort is adding the paper to the Scholar profile by hand.
