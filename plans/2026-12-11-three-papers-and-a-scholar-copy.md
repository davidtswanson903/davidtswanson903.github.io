# Operation 2: a-shortage-called-a-standard, The Failure That Did Not Happen, and its companion

Planned by the main session on 11 December 2026, for one executor, at David T. Swanson's word of the same day. This
copy differs from the working plan only where the working plan named machine paths or strings that are not public.

## Swanson's word (paraphrased)

- Execute operation 2.
- Add the Failure book too.
- Standing (DECISIONS row 2): the managing session manages this repository publicly. The paper repositories, their
  Zenodo records and their GitHub About lines are not this repository's. Nothing is committed, pushed or changed
  there; they are only read.

## What the scouting found (main session, 11 December 2026)

All the records are published, read from Zenodo's public API with no token.

| Paper (site name) | Paper record | Deposited file | md5 | Date | Licence | Related |
| --- | --- | --- | --- | --- | --- | --- |
| a-shortage-called-a-standard | 10.5281/zenodo.24828356, Preprint | `a-shortage-called-a-standard-v0.1.0.pdf`, 328,235 bytes | 6c80d99c151dd4472fe26aff23034c2c | 2026-12-04 | CC BY 4.0 | isSupplementedBy 10.5281/zenodo.24825537 (Software, MIT, 0.1.0) |
| failure-that-did-not-happen (the book) | 10.5281/zenodo.24449243, Preprint, version 1.0 | `The-Failure-That-Did-Not-Happen.pdf`, 1,015,097 bytes | 8836c8eb0bcd83b9ee56bd656f7957a1 | 2026-11-22 | CC BY 4.0 | isSupplementedBy 10.5281/zenodo.24449003, the companion's concept DOI |
| failure-that-did-not-happen-companion | 10.5281/zenodo.24449605, Software, 1.1.0, concept 10.5281/zenodo.24449003 | `davidtswanson903/failure-that-did-not-happen-companion-v1.1.0.zip`, 3,532,419 bytes | b065502d8105011c77a4fbadb7f1ecbc | 2026-11-22 | Apache-2.0 on the record; its notes say the paper and the figures are CC BY 4.0 | isSupplementTo 10.5281/zenodo.24449243 |

**The companion's PDF:**
- It is the zip's member `davidtswanson903-failure-that-did-not-happen-companion-60bcd49/paper/companion.pdf`, md5
  d81ecb623792e487e7e323e07d668fb0.
- That equals `v1.1.0:paper/companion.pdf` in the companion's public repository.

**The abstracts:**
- a-shortage's record has a description of type abstract. It matches the abstract printed in the PDF.
- The book's record has only its main description. That is a summary, not the abstract printed on page 1. The
  printed one runs from after the label "Abstract." to "anyone in it cares.", before "Keywords:". It is one paragraph.
- The companion's record has only the deposit's description. Its abstract is the quote block under the title on page
  1, in two paragraphs:
  - the first from "This paper takes a reader" to "its standing and its theorem.";
  - the second from "The theorems are in Lean 4" to "for that purpose.".

  It carries the citation numbers [14], [4] and [15] as printed.
- Neither page-1 abstract has a line-end hyphen.

**The sources:**
- a-shortage's public repository holds no paper source.
- The book has no public repository.
- The companion's public repository at v1.1.0 holds its full source (`paper/companion.tex`, `claims.tex`,
  `numbers.tex`, `references.bib`). That is the same tree as the zip.

**Page 1 of each PDF, by poppler:**
- a-shortage: the title is two lines, then "David T. Swanson", then "4 December 2026".
- The book: "The Failure That Did Not Happen" (17.28 pt), then the subtitle "Prevention, Reform and the Limits of
  Institutional Response" on its own line (12 pt), then "David T. Swanson".
- The companion (amsart): "THE FAILURE THAT DID NOT HAPPEN:" and "MATHEMATICAL COMPANION" in bold capitals at the
  body's size, then "DAVID T. SWANSON" at 9 pt.
- All four PDFs have a References heading and no Type 3 font.

## The title measure is replaced

**What fails:**
- credit-not-integrity and a-shortage set their titles identically: LM Roman 17 at 17.28 pt over an 11 pt body (the
  article class's `\LARGE`; same template).
- By word-box heights, row 7's measure, credit is 1.57 and a-shortage 1.07. A word box's height is the font's size
  times the ascent and descent its font file declares. The body's font in a-shortage declares a taller box, so the
  ratio moves with the font file, not with the type's size.

**The new measure:**
- Read point sizes from poppler's `pdftohtml -xml -i -zoom 3`: each text run's `fontspec` size, in thirds of a point,
  since 3 is pdftohtml's largest zoom.
- The ratio is the title's size over the body's size. The body's size is the one carrying the most characters in the
  whole document.
- Measured so:

  | PDF | Title / body | Ratio |
  | --- | --- | --- |
  | credit | 52 / 33 | 1.58 |
  | a-shortage | 52 / 33 | 1.58 |
  | the book | 52 / 33 | 1.58 |
  | the companion | 33 / 33 | 1.00 |

- The ratio is recorded to two decimals, as now, and checked against the measurement. The deposited route's floor
  stays 1.5.
- credit is re-recorded at the new measure; its route and bytes are unchanged.
- The new row supersedes row 7's measure only, not its rule or its routes.
- The executor confirms each figure above with the new code and records what it measures.
- Title and body are read from the same tool's output, so the title's size is the size of the very text matched as
  the title. pdftotext may still give lines and the abstract text.
- Row 3's list of poppler tools gains `pdftohtml`. It ships in Ubuntu's `poppler-utils`, which the workflow already
  installs.

**What follows:**
- a-shortage takes the deposited route, like credit. Its title is credit's, and Swanson's earlier word was to try
  without a copy first. The ROADMAP's operation 2 had put it on the copy route by the box measure.
- The book takes the deposited route.
- Only the companion needs a Scholar copy.
- If Scholar has not listed credit, a-shortage or the book about six weeks after its page goes live, that paper gets a
  larger-title copy at the same address.

## Title and author matching

- Compare case-folded. amsart prints the title and the author in capitals.
- A colon in the record's title may fall at a line break, where a subtitle begins its own line, as the book's does.
- The title is page 1's first lines, read as the record's title under those two allowances.
- The author must be on the line right after the last title line.
- Planted faults:
  - a title that does not start page 1 fails;
  - an author not on the next line fails;
  - a colon dropped anywhere but at a line break fails.

## The companion's Scholar copy, built here from its public release

**Where it is built:**
- Row 1 placed copies in each paper's own repository. The companion's released tree is public and complete (the
  Zenodo zip, the same tree as its repository's v1.1.0 tag).
- So the copy is built in this repository from that zip, with one added file, and anyone can rebuild it from public
  files.
- Row 1's substance is kept: the same source, a flag, the differences listed and checked.
- A managing-session row records the departure.
- Do not name any private repository or working name in it (see Public text, below).

**The flag:** `scholar/failure-that-did-not-happen-companion/scholar.tex`.
- It changes only the title's size, to `\huge` (20.74 pt in the 11 pt class). By the new measure that is about 1.89
  times the body, about twice.
- amsart's capitals, bold weight and centring stay.
- Then it inputs `companion.tex`.
- Copy amsart's own `\@settitle` from the installed `amsart.cls` and change only the size and the baselineskip. For
  example:
  - put `\makeatletter` and `\AddToHook{class/amsart/after}{\def\@settitle{...}}` before `\input{companion}`;
  - give a baselineskip of about 1.2 times the size.
- The file opens with a comment saying what it is and what it changes. It names no private repository.

**`make scholar-copy NAME=<name>`:**
- It needs TeX and latexmk, and is never part of `make check` or the workflow.
- `make fetch` keeps the record's zip in an ignored `cache/<name>/`, its md5 checked. `scholar-copy` checks it again.
- The zip is unpacked into a fresh temporary directory, read as data.
- **First, the plain rebuild:**
  - Rebuild the deposited PDF from the tree as it is: `latexmk -pdf companion.tex` in `paper/`.
  - Set `SOURCE_DATE_EPOCH` and `FORCE_SOURCE_DATE=1` from the deposited PDF's CreationDate (pdfinfo).
  - On MiKTeX, call pdflatex with `-disable-installer`, so a missing package fails rather than installing silently.
  - Compare the bytes with the deposited PDF's and record whether they are identical. Either way, the plain rebuild's
    words must equal the deposited PDF's words (furniture aside, below). Otherwise stop: the copy would not be from
    the same source.
- **Then the copy:**
  - Put the flag file in `paper/`.
  - Run `latexmk -pdf -jobname=failure-that-did-not-happen-companion-scholar scholar.tex` in the same environment.
- **It writes two files:**
  - `records/<name>/scholar/<name>.pdf`;
  - `records/<name>/scholar/copy.json`: the zip's key and md5, the flag file's sha256, the commands, the engine (the
    copy's Producer), and whether the plain rebuild reproduced the deposited bytes.

**`make check` on a copy, offline, from committed files:**
- Scholar's PDF rules.
- The title ratio, recorded in `papers.yaml`, at least 1.8. The 1.5 floor is the deposited route's; a copy's is about
  twice.
- The copy's words equal the deposited PDF's words, in order, once furniture is set aside: the lines repeated at the
  heads and feet of pages (running heads, page numbers). The executor defines furniture by rule, not by a per-paper
  list if a rule suffices.
- The page-1 title words are the same.
- The flag file's sha256 equals copy.json's.
- Planted faults:
  - a body word changed in the copy fails;
  - a copy ratio under 1.8 fails;
  - a changed flag file fails.

**The page** of a paper on the copy route says, in one sentence, that its PDF is the paper as deposited with only its
title set larger. It links the Zenodo record for the deposited file.

## The data model

**`file`:**
- A file of the paper record, by key, as now.
- Or the key of a zip file of the record with `member:`, the member's path suffix (`paper/companion.pdf`; exactly one
  match), for the companion.
- For a member, fetch checks the zip's md5 and size against the record, then stores the member as the paper's PDF. It
  writes `member.json` beside it: the zip's key and md5, and the member's full path, size, CRC-32 and md5.
- The offline check ties the stored PDF to member.json.

**`repository_record`:** optional.
- Present for credit and a-shortage, each its software record.
- Absent for the book, whose deposit holds no code (its companion is linked as related, below).
- Absent for the companion, whose record is itself the deposit.

**The GitHub address and tag:**
- Where a paper has a public repository (credit, a-shortage, the companion), `papers.yaml` gives its GitHub address
  and release tag.
- `make fetch` checks them against the local clone's origin and stores the tag's commit. Clones are named in the
  ignored `local.yaml`.
- `source` (the abstract's source file) becomes optional. credit keeps its own. The others have none the build can
  read as is.

**`abstract`:**
- `record`: the record's description of type abstract, as now (credit, a-shortage).
- `pdf`: the text on page 1 between first and last words named in `papers.yaml`, its paragraphs named by their first
  words (the book, the companion).
  - Lines are joined with a space. A line ending in a hyphen stops the build.
  - The page shows plain paragraphs, the citation numbers as printed.
  - `make check` finds it in the PDF word for word (as now) and holds its first and last words to page 1.
  - For the companion, the PDF read is the deposited one, not the copy.

**The licence:**
- The paper record's, as now.
- For the companion, the paper's licence is not the deposit's. `papers.yaml` gives `paper_licence: cc-by-4.0`.
  `make check` holds it to the record's notes, which name CC BY 4.0 for the paper.
- Its title and address are taken from a stored record carrying that licence id (the book's), never typed.

**Related works:**
- Where a paper record names another paper of the site among its related identifiers, by DOI or concept DOI, the two
  pages link each other with the relation's name and the DOI:
  - the book: "Supplemented by" the companion;
  - the companion: "Supplement to" the book.
- The labels come from the relation ids by a table, any other id stopping the build.

**The companion's page:**
- The type line must be true of a paper published inside a software deposit.
- JSON-LD: a ScholarlyArticle whose `isBasedOn` is the deposit: SoftwareSourceCode, its DOI, its GitHub address,
  Apache-2.0, version 1.1.0.
- The book stays a ScholarlyArticle, its record being a Preprint.
- `citation_doi` is each paper record's DOI. For the companion, that is the version DOI 10.5281/zenodo.24449605.

## Pages and names

- **The site names:**
  - `a-shortage-called-a-standard`;
  - `failure-that-did-not-happen` (the book);
  - `failure-that-did-not-happen-companion`.
- Each page is at `papers/<name>/`, with its PDF `papers/<name>/<name>.pdf`.
- The publications page lists the four, newest first, then by title.
- The sitemap lists the four.

## Documents

**DECISIONS rows** (appended, never rewritten):
- the measure (superseding row 7's measure, keeping its rule and routes);
- the title and author matching;
- the zip member;
- the abstract from the PDF;
- the companion's paper licence;
- the related links;
- the copy built here from the public release (departing from row 1's placement);
- a-shortage and the book on the deposited route;
- anything else the executor decides.

**Other documents:**
- `ROADMAP.md`: operation 2 says what it built and its state.
  - credit, a-shortage and the book: a larger-title copy if not listed about six weeks after going live.
  - Operation 3 is unchanged.
- `README.md`: the new target and `cache/`.
- `notes/release.md`: operation 2's steps.
  - The managing session's push and live check.
  - Swanson's steps:
    - Zenodo related works ("Is documented by") on a-shortage's two records, the book's record and the companion's
      record;
    - the About websites of `a-shortage-called-a-standard` and `failure-that-did-not-happen-companion`;
    - the Scholar search for each new title about six weeks after it goes live.
  - Search Console is as before; the sitemap carries every page.
- `plans/`: this plan's public copy.

## Public text

**The repository is public:**
- No machine path.
- No name of any private repository, working folder or working title. The book is "The Failure That Did Not Happen"
  or "the book", never a working name.
- No "the author" outside labels; Swanson by name, or "they". No pronoun is stated, so never "he" or "she".
- Quote no one but the records.

**Before each commit:** grep the staged diff for machine paths and for any name that is not public.

## Checks to pass at the end

- `make check` all pass.
- Two builds byte-identical.
- `site/` current.
- credit's PDF bytes unchanged.
- The tests that need a local clone, the cache or TeX are skipped where those are absent, as in the workflow.
- Run the workflow's steps locally as far as they go: `uv sync --frozen`, `make check`.

## Stops (report and stop, do not work around)

- Served bytes differ from an md5 above.
- The plain rebuild's words differ from the deposited PDF's.
- The new measure gives a deposited paper under 1.5.
- Anything would need a change in a paper repository, on Zenodo or on GitHub.

Commits go on `main`. Each is small, passes `make check`, and ends with the co-author line. Never push: the managing
session verifies and pushes.
