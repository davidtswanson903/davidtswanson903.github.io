# davidtswanson903.github.io

The site of David T. Swanson's papers, served by GitHub Pages at https://davidtswanson903.github.io/. It has a
publications page and one page per paper, with the paper's abstract, its full citation metadata and its PDF beside
it, so that Google Scholar can index the paper.

Every field a page shows or carries comes from a published source: the paper's Zenodo records, the paper's public
repository at its release tag, and the deposited PDF. The site's own words are its headings and labels, and the
one sentence a Scholar copy's page adds.

## Build and check

```
make env      # once: the environment from uv.lock (Python 3.14, PyYAML, pytest)
make fetch    # network: the Zenodo records and PDFs, and the release tags, into records/ (NAME=<name>: one paper)
make scholar-copy NAME=<name>   # offline: a paper's Scholar copy, built with TeX from the zip make fetch kept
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

`make scholar-copy` needs TeX (`pdflatex` and `latexmk`) as well; it is never part of `make check` or the workflow.

On a push to `main`, `.github/workflows/pages.yml` runs `make check` and then deploys the committed `site/`.

## What a page carries

- **The paper's page**, `papers/<name>/`:
  - the title, the authors with their ORCID iDs, the type and publication date, and links to the PDF, the DOI and
    the Zenodo record; a paper whose record is a software deposit it is published in is typed "Paper in a software
    deposit";
  - on the `scholar-copy` route, one sentence saying that the PDF is the paper as deposited with only its title set
    larger, linking the record that holds the deposited file;
  - the abstract and the keywords: the record's own abstract, or, where the record carries none, the one page 1 of
    the PDF prints;
  - related works: each other paper of the site that the record relates the paper to, by that paper's DOI or
    concept DOI, with the relation ("Supplemented by", "Supplement to"), a link to its page and the DOI;
  - the repository, where the paper has one, with its DOI, its GitHub address and its licence; for a paper inside
    a software deposit, the deposit itself;
  - the paper's licence: its record's, or, where the record is a deposit under another licence, the paper's own,
    which the record's notes state.
- **Its head:**
  - Google Scholar's `citation_*` tags, one `citation_author` per author as "Family, Given", the date as
    YYYY/MM/DD, and `citation_pdf_url` absolute and beside the page;
  - Dublin Core and Open Graph tags, and a canonical link;
  - a schema.org `ScholarlyArticle` in JSON-LD, based on the repository, where there is one, as
    `SoftwareSourceCode`;
  - a description, which is the abstract's first sentence.
- **The PDF**, `papers/<name>/<name>.pdf`: the deposited bytes; or, on the `scholar-copy` route, for a PDF whose
  title is not large enough, a copy that `make scholar-copy` builds here from the public release the record
  deposits. It unpacks the record's zip as data into a fresh temporary folder, rebuilds the paper's source as
  released, with the deposited PDF's creation date, and stops unless the rebuild has the deposited PDF's words; then
  it builds the source again under the flag file `scholar/<name>/scholar.tex`, which sets the title larger and
  changes nothing else.
- **Around them:** the publications page, `sitemap.xml`, `robots.txt`, `style.css`, `.nojekyll` and a 404 page.
  There is no script, no outside font or stylesheet, and no tracking.

## What `make check` holds

- **The PDF:**
  - its md5 is the record's, or, on the `scholar-copy` route, it is the stored copy;
  - it is under 5 MB, with no Type 3 font;
  - its title and authors are found in page 1's text, compared case-folded;
  - the title is page 1's first lines and its largest text, with the authors on the line below; a colon of the
    title may be left out only where it falls at a line break, as when a subtitle begins its own line;
  - a References heading is present;
  - its title ratio, the title's font size over the body's in `pdftohtml`'s thirds of a point, equals the one
    `papers.yaml` records, which on the deposited route is at least 1.5 and for a Scholar copy at least 1.8.
- **A Scholar copy:**
  - `copy.json` names the record's zip and its md5, the member `make fetch` stored, and the flag file, whose
    sha256 is the committed flag file's; the stored copy is the one it records;
  - the copy's words are the deposited PDF's, in order, the title's included, with the lines repeated at the heads
    and feet of pages (running heads, page numbers, a long table's repeated head) set aside, and the lines read
    as the title at the top of page 1 carry the same words in both;
  - where `make fetch` kept the zip, its md5 is the record's and its member is the stored PDF.
- **The page:**
  - every tag is present, once where Scholar wants once, and each equals its source;
  - the date is in Scholar's form, and the PDF's address is absolute and in the page's directory;
  - the abstract equals its source: the record's, which also equals the release tag's source where that is stored,
    or the text page 1 of the PDF prints between the first and last words `papers.yaml` names, paragraph for
    paragraph; either is found in the PDF's text;
  - the JSON-LD parses and each property equals its source;
  - the type line is the record's resource type, or "Paper in a software deposit", with the publication date;
  - the related works are the record's relations to the site's other papers, in its order, and a relation to one
    of them that no page shows is refused;
  - there is no `noindex`.
- **The site:**
  - every internal link resolves;
  - the sitemap lists every page, with no date but a record's;
  - `robots.txt` lets Googlebot in and names the sitemap;
  - there is no script;
  - `site/` is what the build writes now, and two builds give the same bytes.
- **The sources:**
  - each stored record is the one `papers.yaml` names, and a paper record and its repository record name each
    other;
  - the stored source file is the release tag's blob; where `local.yaml` names a clone, the tag's commit, the
    source file and a zip member are read from it again;
  - a PDF taken from a zip is the member `member.json` describes (size, CRC-32, md5), from the record's zip by its
    md5;
  - a paper licence other than the deposit's is named, with the paper, in a sentence of the record's notes.

Each check is shown to fail on a planted fault and to pass restored.

## Layout

- `papers.yaml`: each paper's public name, its Zenodo records by DOI, its deposited file (and the member of a zip),
  its PDF's route and title ratio, its public repository and release tag, its own licence where the deposit's is
  another, and where its abstract comes from (with the source file, where one is read).
- `records/<name>/`: what `make fetch` stored:
  - each record as Zenodo served it, in its default and InvenioRDM JSON;
  - the deposited PDF, and for a zip member `member.json`: the zip's key and md5, and the member's path, size,
    CRC-32 and md5;
  - `release.json`: the public repository's address, the release tag and its commit, and the source file's path
    and blob where one is stored, under `source/` at its path in the repository;
  - `scholar/`, on the `scholar-copy` route: the copy `make scholar-copy` built, and `copy.json`, with the zip, the
    flag file's sha256, the commands, the TeX engine, the creation date used, whether the plain rebuild gave the
    deposited bytes, and the copy's md5.
- `scholar/<name>/scholar.tex`: a Scholar copy's flag file, the only file of the copy's source not in the release.
- `cache/` (ignored): the zips `make fetch` kept for `make scholar-copy`.
- `tools/`:
  - `fetch.py`, `scholarcopy.py` and `build.py`;
  - `sources.py`, the build's reading of the records;
  - `pdfcheck.py` and `sitecheck.py`, the checks.
- `tests/`: `make check`.
- `site/`: the built site, committed; Pages serves it.
- `plans/`, `DECISIONS.md`, `ROADMAP.md`, `notes/`: how the site is run.

## Licences

The code is under the MIT licence (`LICENSE`). Each paper's text and PDF keep the licence their Zenodo record gives,
which the paper's page states.
