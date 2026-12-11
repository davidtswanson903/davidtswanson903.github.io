# davidtswanson903.github.io

The site of David T. Swanson's papers, served by GitHub Pages at https://davidtswanson903.github.io/. It has a
publications page and one page per paper, with the paper's abstract, its full citation metadata and its PDF beside
it, so that Google Scholar can index the paper.

Every field a page shows or carries comes from a published source: the paper's Zenodo records, the paper's public
repository at its release tag (the abstract), and the deposited PDF. The site's own words are its headings and
labels.

## Build and check

```
make env      # once: the environment from uv.lock (Python 3.14, PyYAML, pytest)
make fetch    # network: the Zenodo records and PDFs, and the abstracts' sources, into records/
make build    # offline: site/ from papers.yaml and records/
make check    # offline: every rule below, with a planted fault for each check
make serve    # site/ on http://127.0.0.1:8000/
```

`make build` and `make check` need nothing but this repository and poppler's `pdfinfo`, `pdffonts` and `pdftotext`.
`make fetch` also reads each paper's public repository at its release tag, from a local clone named in `local.yaml`
(ignored by git):

```yaml
clones:
  credit-not-integrity: /path/to/a/clone/of/credit-not-integrity
```

## Layout

- `papers.yaml`: each paper's public name, its Zenodo records by DOI, its deposited file, its PDF's route, and the
  abstract's source (repository, tag, file).
- `records/<name>/`: what `make fetch` stored. The records as Zenodo served them, the deposited PDF, the abstract's
  source file at the release tag, and `source.json` with the tag's commit and the file's blob.
- `tools/`: the fetch, the build, and the library the checks use.
- `tests/`: `make check`.
- `site/`: the built site, committed; Pages serves it.
- `plans/`, `DECISIONS.md`, `ROADMAP.md`, `notes/`: how the site is run.

## Licences

The code is under the MIT licence (`LICENSE`). Each paper's text and PDF keep the licence their Zenodo record gives,
which the paper's page states.
