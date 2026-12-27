# davidtswanson903.github.io

The site of David T. Swanson's papers, served by GitHub Pages at https://davidtswanson903.github.io/. It has a
publications page and one page per paper, with the paper's abstract, its full citation metadata and its PDF beside
it, so that Google Scholar can index the paper. A paper whose page lives on a site of its own, a repository's Pages
site under this one's address, is linked from the publications page instead, with that site's sitemap named in
`robots.txt`. It also has one page per public repository, with its README and every file at its release tag linked,
so that Google's web search can index them.

Every field a page shows or carries comes from a published source: the paper's Zenodo records, the paper's public
repository at its release tag, and the deposited PDF; for a repository's page, its GitHub records at its release tag
and its archive's Zenodo record; for a paper on its own site, its Zenodo record, tied to the page and sitemap that
site serves. The site's own words are its headings and labels, and the one sentence a Scholar copy's page adds.

## Build and check

```
make env      # once: the environment from uv.lock (Python 3.14, PyYAML, pytest)
make build    # offline: site/, .zenodo.json and CITATION.cff from papers.yaml, records/ and this README
make check    # offline: every rule below, with a planted fault for each check
make serve    # site/ on http://127.0.0.1:8000/
```

`make build` and `make check` need nothing but this repository and poppler's `pdffonts`, `pdftohtml` and `pdftotext`.

## Where the records come from

Each stored record is kept byte for byte as its public address served it, so that it can be checked against that
address:

- a paper's Zenodo records, in Zenodo's default JSON and in its InvenioRDM JSON: https://zenodo.org/api/records/<id>,
  the second with `Accept: application/vnd.inveniordm.v1+json`; its deposited file, from the record's file link,
  with the md5 and size the record states;
- a paper's release: the release tag's commit in the paper's public repository on GitHub, and the abstract's source
  file as the blob at that tag;
- a public repository's GitHub records, from GitHub's public REST API, https://api.github.com/ (`repos.json` from
  `/users/<account>/repos?type=owner&per_page=100`; for each repository `/repos/<account>/<repo>`, its releases and
  tags, and at its ref the commit, `git/commits/<sha>`, the tree, `git/trees/<sha>?recursive=1`, and the README
  as GitHub renders it, `readme?ref=<ref>` as `application/vnd.github.html+json`), the commit's two emails alone
  set to null;
- a paper on its own site: its Zenodo record, as above, and its page and its site's sitemap as that site serves
  them, under https://davidtswanson903.github.io/.

On a push to `main`, `.github/workflows/pages.yml` runs `make check` and then deploys the committed `site/`.

## What a page carries

- **The paper's page**, `papers/<name>/`:
  - the title, the authors with their ORCID iDs, the type and publication date, and links to the PDF, the DOI and
    the Zenodo record; a paper whose record is a software deposit it is published in is typed "Paper in a software
    deposit";
  - on the `scholar-copy` route, one sentence saying that the PDF is the paper as deposited with only its title set
    larger, and a References heading added where the deposited PDF has none, linking the record that holds the
    deposited file;
  - the abstract and the keywords: the record's own abstract, or, where the record carries none, the one page 1 of
    the PDF prints;
  - related works: each other paper of the site that the record relates the paper to, by that paper's DOI or
    concept DOI, with the relation ("Supplemented by", "Supplement to"), a link to its page and the DOI;
  - the repository, where the paper has one, with its DOI, its GitHub address, its licence and its page on this
    site; for a paper inside a software deposit, the deposit itself;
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
  title is not large enough or which has no References heading, a copy built from the public release the paper's
  records deposit: the paper record's zip that holds the paper, or, where the paper record deposits the PDF alone,
  the repository record's zip, whose member with the deposited PDF's bytes marks the source's folder. The zip, its
  md5 its record's, is unpacked as data into a fresh temporary folder; the paper's source is rebuilt as released,
  with the deposited PDF's creation date, and must have the deposited PDF's words; then the source is built again
  under the flag file `scholar/<name>/scholar.tex`, which sets the title larger and, where the deposited PDF has no
  References heading, sets one over the bibliography, and changes nothing else. `copy.json` records how: the
  record and its zip, the flag file's sha256, the release's own flag file where it carries one, the commands, the
  TeX engine and the creation date.
- **A repository's page**, `code/<repo>/`, for each of the account's public repositories with a release tag but the
  site's own:
  - the repository's name; its GitHub description, where it has one; the ref, the latest release's tag or else the
    highest version tag, with the date of its commit; links to the repository's tree at the ref and to its
    archive's DOI, where papers.yaml ties a Zenodo record to it that holds the repository's zip at the ref; its
    topics and licence;
  - under Papers, each paper of the site whose repository it is, with that paper's related works, and the paper
    whose page lives on the repository's own site, linking that page;
  - the README as GitHub renders it at the ref, reduced to a whitelist of elements, with no attribute but a link's
    address: its headings one level down, relative links made the files' GitHub addresses at the ref, images made
    links with their alt text, never shown, and formulas carried as code holding their TeX source;
  - every file at the ref, linked at its GitHub address there, grouped by top folder and sorted.
- **Its head:** a canonical link, a description, Open Graph tags and a schema.org `SoftwareSourceCode` in JSON-LD,
  whose `subjectOf` gives its papers; no `citation_*` tag, since the page is not a paper.
- **A paper on its own site:** the publications page lists it by its record's title, type and date, among the
  others in their order, linking its page on its own site by its address; `robots.txt` names that site's sitemap
  after this site's; its repository's page lists it. This site makes no page, PDF, citation or Dublin Core tag for
  it, and its sitemap lists none of that site's pages.
- **Around them:** the publications page, with a Code section listing the repositories' pages, `sitemap.xml`,
  `robots.txt`, `style.css`, `.nojekyll` and a 404 page. Each paper page links its repository's page. There is no
  script, no outside font or stylesheet, and no tracking.

## What `make check` holds

- **The PDF:**
  - its md5 is the record's, or, on the `scholar-copy` route, it is the stored copy;
  - it is under 5 MB, with no Type 3 font;
  - its title and authors are found in page 1's text, compared case-folded;
  - the title is page 1's first lines and its largest text, with the authors on the line below; a colon of the
    title may be left out only where it falls at a line break, as when a subtitle begins its own line;
  - a References heading is present: a line reading "References", read in the order the PDF's content streams set
    the text, in which a page set in two columns gives one column and then the other;
  - its title ratio, the title's font size over the body's in `pdftohtml`'s thirds of a point, equals the one
    `papers.yaml` records, which on the deposited route is at least 1.5 and for a Scholar copy at least 1.8.
- **A Scholar copy:**
  - `copy.json` names the zip it was built from and its md5, as the stored record that holds it gives them (and
    that record), the stored member, and the flag file, whose sha256 is the committed flag file's; where the
    release carries a file of the flag file's name beside the member, its sha256 is the flag file's too; the
    stored copy is the one it records;
  - the copy's words are the deposited PDF's, in the order the content streams set them, the title's included,
    with the lines repeated at the heads and feet of pages (running heads, page numbers, a long table's repeated
    head) set aside; where the deposited PDF has no References heading, the copy's one heading line is set aside
    too, and nothing else; the lines read as the title at the top of page 1 carry the same words in both;
  - the page's sentence names the References heading exactly where the copy adds one.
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
- **A repository's page:**
  - every public repository of the stored list but the site's own has a page, or the rule gives the reason it has
    none ("no release tag"), and no page is for anything else;
  - each field equals the stored records, the page has one h1 and no `citation_*` tag, and the JSON-LD's properties
    equal their sources;
  - the README holds only the whitelist, with no script, style, image, frame, svg, event handler or outside
    resource; every link is absolute and leads where the stored README's link leads, a relative one to its GitHub
    address at the ref; and its words are the stored README's, word for word;
  - the file list is the tree's files at the ref, one link each;
  - a DOI shown has passed the archive check: its record is published and holds the repository's zip at the ref;
  - under Papers and in `subjectOf`, its papers, a paper on the repository's own site by its page's address there;
  - the home page links every repository's page, and each paper page its repository's.
- **A paper on its own site:**
  - its site is its repository's under this site's address, and its stored record is the one `papers.yaml` names;
  - the stored page's canonical link is its address, its `citation_doi` the record's DOI and its `citation_title`
    the record's title, case-folded, and the stored sitemap lists the page; otherwise `make build` stops as
    well;
  - this site has no `papers/<name>/`, no PDF of it, nothing where its own site is served and no tag naming it.
- **The site:**
  - every internal link resolves, a link to a paper's own site leaving the site;
  - the publications page lists every paper, newest first, then by title, each with its record's title, type and
    date;
  - the sitemap lists every page, with no date but a record's or a repository's ref's;
  - `robots.txt` lets Googlebot in and names the sitemaps: this site's, then each paper's own site's in name order,
    and no other;
  - there is no script;
  - `site/` is what the build writes now, and two builds give the same bytes;
  - `.zenodo.json` is what the build writes now, in the fields of Zenodo's deposit metadata only;
  - `CITATION.cff` is what the build writes now, in the Citation File Format 1.2.0, its DOI the site's concept
    DOI, its title and author `.zenodo.json`'s.
- **The sources:**
  - each stored record is the one `papers.yaml` names, and a paper record and its repository record name each
    other;
  - the stored source file is the blob `release.json` names;
  - a PDF taken from a zip is the member `member.json` describes (size, CRC-32, md5), from the record's zip by its
    md5; for a copy built from the repository record's zip, `member.json` names that zip and its md5, and a member
    whose md5 is the paper record's file's;
  - a paper licence other than the deposit's is named, with the paper, in a sentence of the record's notes.

Each check is shown to fail on a planted fault and to pass restored.

## Layout

- `papers.yaml`: each paper's public name, its Zenodo records by DOI, its deposited file (and the member of a zip),
  its PDF's route and title ratio (and a copy's source zip, where the paper record has none), its public repository
  and release tag, its own licence where the deposit's is
  another, and where its abstract comes from (with the source file, where one is read); in `code`, the archive
  record of a public repository that no paper's records name; and in `own_sites`, each paper whose page lives on a
  site of its own: its repository's name, its Zenodo record, its site's address and the paths of its page and its
  sitemap there.
- `records/code/`: byte for byte as GitHub's API served it: `repos.json`, the
  account's public repositories; and for each, in `<repo>/`, its JSON, releases and tags, and at its ref the commit,
  the tree and the README (`readme.html`); with `archive.json` and `archive.rdm.json`, the record a `code` entry
  names, as Zenodo served it. The commit alone is changed: its author's and committer's emails are null, and
  `make check` finds no email address in the records or the site but GitHub's own.
- `records/<name>/`:
  - each record as Zenodo served it, in its default and InvenioRDM JSON;
  - the deposited PDF, and for a zip member `member.json`: the zip's key and md5, and the member's path, size,
    CRC-32 and md5 (for a copy built from the repository record's zip, its member with the deposited PDF's bytes);
  - `release.json`: the public repository's address, the release tag and its commit, and the source file's path
    and blob where one is stored, under `source/` at its path in the repository;
  - `scholar/`, on the `scholar-copy` route: the copy, and `copy.json`, with the record and its zip, the
    flag file's sha256 and the release's own (`zip_flag`), the commands, the TeX engine, the creation date used,
    whether the plain rebuild gave the deposited bytes, and the copy's md5.
- `records/own_sites/<name>/`: a paper on its own site: its record, in its default and
  InvenioRDM JSON (`paper.json`, `paper.rdm.json`), and the paper page and the sitemap as its site served them
  (`page.html`, `sitemap.xml`).
- `scholar/<name>/scholar.tex`: a Scholar copy's flag file: the release's own, byte for byte, where the release
  carries one beside the paper's source, and otherwise the only file of the copy's source not in the release.
- `tools/`:
  - `build.py`, which writes `site/`, `zenodo.py`, `.zenodo.json`, and `citation.py`, `CITATION.cff`;
  - `sources.py` and `repos.py`, the build's reading of the records;
  - `pdfcheck.py`, `sitecheck.py` and `repocheck.py`, the checks.
- `tests/`: `make check`.
- `site/`: the built site, committed; Pages serves it.
- `.zenodo.json`: the site's own archive record on Zenodo, in the fields of Zenodo's deposit metadata: its title,
  creator and description from this README and the papers' records, its licence, and each paper's DOI as a work the
  site documents.
- `CITATION.cff`: the site's citation file, in the Citation File Format 1.2.0: the archive record's title and author,
  and the site's archive on Zenodo by its concept DOI, which `papers.yaml` gives and which resolves to the latest
  version.

## Licences

The code is under the MIT licence (`LICENSE`). Each paper's text and PDF keep the licence their Zenodo record gives,
which the paper's page states. A repository's README, on its page, keeps the repository's licence, which the page
states.
