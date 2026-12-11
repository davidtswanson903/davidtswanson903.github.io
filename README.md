# davidtswanson903.github.io

The site of David T. Swanson's papers, served by GitHub Pages at https://davidtswanson903.github.io/. It has a
publications page and one page per paper, with the paper's abstract, its full citation metadata and its PDF beside
it, so that Google Scholar can index the paper.

Every field a page shows or carries comes from a published source: the paper's Zenodo records, the paper's public
repository at its release tag, and the deposited PDF. The site's own words are its headings and labels.

## Build and check

```
make env      # once: the environment from uv.lock (Python 3.14, PyYAML, pytest)
make fetch    # network: the Zenodo records and PDFs, and the release tags, into records/ (NAME=<name>: one paper)
make build    # offline: site/ from papers.yaml and records/
make check    # offline: every rule below, with a planted fault for each check
make serve    # site/ on http://127.0.0.1:8000/
```

`make build` and `make check` need nothing but this repository and poppler's `pdffonts`, `pdftohtml` and `pdftotext`.
`make fetch` also reads each paper's public repository at its release tag, from a local clone named in `local.yaml`
(ignored by git):

```yaml
clones:
  credit-not-integrity: /path/to/a/clone/of/credit-not-integrity
```

On a push to `main`, `.github/workflows/pages.yml` runs `make check` and then deploys the committed `site/`.

## What a page carries

- **The paper's page**, `papers/<name>/`:
  - the title, the authors with their ORCID iDs, the type and publication date, and links to the PDF, the DOI and
    the Zenodo record;
  - the abstract and the keywords: the record's own abstract, or, where the record carries none, the one page 1 of
    the PDF prints;
  - the repository, where the paper has one, with its DOI, its GitHub address and its licence;
  - the paper's licence.
- **Its head:**
  - Google Scholar's `citation_*` tags, one `citation_author` per author as "Family, Given", the date as
    YYYY/MM/DD, and `citation_pdf_url` absolute and beside the page;
  - Dublin Core and Open Graph tags, and a canonical link;
  - a schema.org `ScholarlyArticle` in JSON-LD, based on the repository, where there is one, as
    `SoftwareSourceCode`;
  - a description, which is the abstract's first sentence.
- **The PDF**, `papers/<name>/<name>.pdf`: the deposited bytes. The `scholar-copy` route, a copy built in the
  paper's own repository with a larger title, enters with ROADMAP operation 2.
- **Around them:** the publications page, `sitemap.xml`, `robots.txt`, `style.css`, `.nojekyll` and a 404 page.
  There is no script, no outside font or stylesheet, and no tracking.

## What `make check` holds

- **The PDF:**
  - its md5 is the record's;
  - it is under 5 MB, with no Type 3 font;
  - its title and authors are found in page 1's text, compared case-folded;
  - the title is page 1's first lines and its largest text, with the authors on the line below; a colon of the
    title may be left out only where it falls at a line break, as when a subtitle begins its own line;
  - a References heading is present;
  - its title ratio, the title's font size over the body's in `pdftohtml`'s thirds of a point, equals the one
    `papers.yaml` records, which on the deposited route is at least 1.5.
- **The page:**
  - every tag is present, once where Scholar wants once, and each equals its source;
  - the date is in Scholar's form, and the PDF's address is absolute and in the page's directory;
  - the abstract equals its source: the record's, which also equals the release tag's source where that is stored,
    or the text page 1 of the PDF prints between the first and last words `papers.yaml` names, paragraph for
    paragraph; either is found in the PDF's text;
  - the JSON-LD parses and each property equals its source;
  - there is no `noindex`.
- **The site:**
  - every internal link resolves;
  - the sitemap lists every page, with no date but a record's;
  - `robots.txt` lets Googlebot in and names the sitemap;
  - there is no script;
  - `site/` is what the build writes now, and two builds give the same bytes.
- **The sources:** each stored record is the one `papers.yaml` names, a paper record and its repository record
  name each other, and the stored source file is the release tag's blob.

Each check is shown to fail on a planted fault and to pass restored.

## Layout

- `papers.yaml`: each paper's public name, its Zenodo records by DOI, its deposited file, its PDF's route and title
  ratio, its public repository and release tag, and where its abstract comes from (with the source file, where one
  is read).
- `records/<name>/`: what `make fetch` stored:
  - each record as Zenodo served it, in its default and InvenioRDM JSON;
  - the deposited PDF;
  - `release.json`: the public repository's address, the release tag and its commit, and the source file's path
    and blob where one is stored, under `source/` at its path in the repository.
- `tools/`:
  - `fetch.py` and `build.py`;
  - `sources.py`, the build's reading of the records;
  - `pdfcheck.py` and `sitecheck.py`, the checks.
- `tests/`: `make check`.
- `site/`: the built site, committed; Pages serves it.
- `plans/`, `DECISIONS.md`, `ROADMAP.md`, `notes/`: how the site is run.

## Licences

The code is under the MIT licence (`LICENSE`). Each paper's text and PDF keep the licence their Zenodo record gives,
which the paper's page states.
