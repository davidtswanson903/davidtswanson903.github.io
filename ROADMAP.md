# Roadmap

Each operation has its plan in `plans/`. A paper joins the site when it has a published Zenodo deposit.

| Operation | Builds | State |
| --- | --- | --- |
| 1 | The repository seeded; `papers.yaml`, `make fetch`, `make build` and `make check`; credit-not-integrity's page and its deposited PDF (title ratio 1.57 by word-box heights, DECISIONS row 7; 1.58 in point sizes, row 16); the Pages workflow; the release steps in `notes/release.md` | live since 11 December 2026: release steps 1 to 3 done (DECISIONS row 15); steps 4 to 7 are Swanson's, the Scholar search about six weeks on |
| 2 | Three papers: a-shortage-called-a-standard and The Failure That Did Not Happen on the deposited route (each 1.58 in point sizes, DECISIONS row 19), and the book's mathematical companion on the `scholar-copy` route: its title is the body's size (1.00), so `make scholar-copy` builds a copy here from the public release its record deposits, with only the title set larger (1.88), checked against the deposited PDF (rows 25 to 28). The title ratio measured in point sizes (row 16); titles and authors matched case-folded (row 17); a zip member (row 23), a paper licence apart from its deposit's (row 24), the abstract from the PDF (row 21), and related works between the site's papers (row 31). credit-not-integrity, a-shortage-called-a-standard and the book each get a larger-title copy, swapped in at the same address, if Scholar has not listed the paper about six weeks after its page goes live | built and checked 11 December 2026 (`make check` passing); the push and the live check are the managing session's, then Swanson's steps (`notes/release.md`, operation 2) |
| 3 | cut-structure and the papers released after it, each at its release | at the releases |
| — | A paper's own site, where one exists, linked from the publications page | when one exists |
