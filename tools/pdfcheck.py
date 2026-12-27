"""A PDF against Google Scholar's rules for the file, read with poppler's pdffonts, pdftohtml and pdftotext only.

Scholar asks for a PDF under 5 MB with searchable text, the title in a large font at the top of page 1, the authors
on the line below it, and a References heading over the entries. What is measured:

- the text runs of `pdftohtml -xml -i -zoom 3 -noroundcoord`, each with its box (unrounded) and its font's size,
  both in thirds of a point (3 is the largest zoom pdftohtml takes); a page's runs are grouped into lines, top to
  bottom, a run joining a line when its middle lies within the height of the line's first run;
- the title: page 1's first lines, read as the record's title, case-folded, where a colon of the title may fall at
  a line break and be left out there, as when a subtitle begins its own line;
- the title's size: the largest size among its runs, which must be the largest on page 1;
- the body's size: the size carried by the most characters in the whole document;
- the title ratio: the title's size over the body's, rounded to two decimals when compared with the ratio recorded
  in papers.yaml, so a changed PDF is caught;
- the References heading: a line of the text in the order the PDF's content streams set it (`pdftotext -raw`,
  `stream_pages`) that reads "References", with or without a section number. In that order a page set in two
  columns gives its first column and then its second, so a heading set in one column is a line of its own, where
  pdftohtml's lines, grouped by height, join it to the other column's line beside it.

The title's size is thus the size of the very text matched as the title. pdftotext gives page 1's plain text, in
which the title and the authors must be found, and the text an abstract is read from.

A Scholar copy is held to the deposited PDF by their words (`words`): every page's lines in the content streams'
order, the furniture set aside, which is the lines repeated at the heads and feet of pages (`furniture`). A copy is
built by TeX from the deposited PDF's own source, so its streams set the text in the deposited PDF's order wherever
the two set the same text, whether the page has one column or two, however its page breaks fall.

The PDF is read as data; nothing in it is run.
"""
from __future__ import annotations

import html
import re
import subprocess
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

MAX_BYTES = 5_000_000  # Scholar's 5 MB, read as decimal megabytes so the check is never looser than the rule
DEPOSITED_FLOOR = 1.5  # the lowest title ratio the deposited route takes
COPY_FLOOR = 1.8  # the lowest recorded title ratio a Scholar copy takes: its title about twice the body
ZOOM = 3  # pdftohtml's largest zoom: sizes and boxes in thirds of a point
# The Latin ligatures a PDF's text may carry, unfolded into their letters where a page shows the text.
LIGATURES = {0xFB00: "ff", 0xFB01: "fi", 0xFB02: "fl", 0xFB03: "ffi", 0xFB04: "ffl", 0xFB05: "st", 0xFB06: "st"}

_FONTSPEC = re.compile(r'<fontspec id="(\d+)" size="(-?\d+)"')
_PAGE = re.compile(r"<page number=\"\d+\"[^>]*>(.*?)</page>", re.S)
_NUMBER = r"(-?[\d.]+)"
_RUN = re.compile(rf'<text top="{_NUMBER}" left="{_NUMBER}" width="{_NUMBER}" height="{_NUMBER}" font="(\d+)">'
                  r"(.*?)</text>", re.S)
_TAG = re.compile(r"<[^>]*>")
_HEADING = re.compile(r"^(?:\d+\.?\s+)?references$")


@dataclass(frozen=True)
class Run:
    """One text run of pdftohtml's XML: its box and its font's size in thirds of a point, and its text."""

    top: float
    left: float
    width: float
    height: float
    size: int
    text: str

    @property
    def middle(self) -> float:
        return self.top + self.height / 2


@dataclass(frozen=True)
class Line:
    runs: tuple[Run, ...]

    @property
    def text(self) -> str:
        return " ".join(r.text for r in self.runs)

    @property
    def size(self) -> int:
        return max(r.size for r in self.runs)


@dataclass
class Profile:
    """What the checks read off one PDF."""

    size: int
    fonts: list[tuple[str, str]] = field(default_factory=list)  # (name, type)
    title_lines: list[Line] = field(default_factory=list)
    line_below: Line | None = None
    title_size: int = 0
    largest_size: int = 0
    body_size: int = 0
    body_chars: int = 0
    total_chars: int = 0
    headings: list[str] = field(default_factory=list)
    page1_text: str = ""

    @property
    def ratio(self) -> float:
        return self.title_size / self.body_size if self.body_size else 0.0

    @property
    def type3(self) -> list[str]:
        return [name for name, kind in self.fonts if kind.startswith("Type 3")]


def _run(*args: str) -> str:
    result = subprocess.run(args, capture_output=True, check=True)
    return result.stdout.decode("utf-8", errors="replace")


def fonts(pdf: Path) -> list[tuple[str, str]]:
    """pdffonts' table: each font's name and type, the columns cut where the header's dashes are."""
    rows = _run("pdffonts", str(pdf)).splitlines()
    if len(rows) < 2:
        return []
    spans = [(m.start(), m.end()) for m in re.finditer(r"-+", rows[1])]
    out = []
    for row in rows[2:]:
        if row.strip():
            name = row[spans[0][0]:spans[0][1]].strip()
            kind = row[spans[1][0]:spans[1][1]].strip()
            out.append((name, kind))
    return out


def lines_of(runs: list[Run]) -> list[Line]:
    """A page's runs as lines, top to bottom, each line's runs left to right."""
    out: list[list[Run]] = []
    for run in sorted(runs, key=lambda r: (r.top, r.left)):
        first = out[-1][0] if out else None
        if first is not None and first.top <= run.middle <= first.top + first.height:
            out[-1].append(run)
        else:
            out.append([run])
    return [Line(tuple(sorted(line, key=lambda r: r.left))) for line in out]


def pages(pdf: Path) -> list[list[Line]]:
    """Every page's lines, from pdftohtml's XML at zoom 3, images left out."""
    xml = _run("pdftohtml", "-q", "-xml", "-i", "-zoom", str(ZOOM), "-noroundcoord", "-stdout", str(pdf))
    sizes = {int(i): int(s) for i, s in _FONTSPEC.findall(xml)}
    out = []
    for body in _PAGE.findall(xml):
        runs = []
        for top, left, width, height, font, inner in _RUN.findall(body):
            text = html.unescape(_TAG.sub("", inner))
            if text.strip():
                runs.append(Run(float(top), float(left), float(width), float(height), sizes[int(font)],
                                text.strip()))
        out.append(lines_of(runs))
    return out


def text(pdf: Path, first: int | None = None, last: int | None = None) -> str:
    args = ["pdftotext", "-enc", "UTF-8"]
    if first:
        args += ["-f", str(first)]
    if last:
        args += ["-l", str(last)]
    return _run(*args, str(pdf), "-")


def stream_pages(pdf: Path) -> list[list[str]]:
    """Every page's lines in the order the PDF's content streams set the text (`pdftotext -raw`), each normalized,
    empty lines left out; pages are split at pdftotext's form feeds."""
    pages = _run("pdftotext", "-raw", "-enc", "UTF-8", str(pdf), "-").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()  # the form feed after the last page
    return [[line for line in (normalize(raw) for raw in page.splitlines()) if line] for page in pages]


def is_heading(line: str) -> bool:
    """A line that reads as a References heading: "References", any case, with or without a section number."""
    return _HEADING.match(normalize(line).casefold()) is not None


def headings(pdf: Path) -> list[str]:
    """The lines that read as a References heading, in the content streams' order. One such line is never
    furniture, which is a bare number or a line repeated at the heads or feet of pages."""
    return [line for lines in stream_pages(pdf) for line in lines if is_heading(line)]


def normalize(s: str) -> str:
    """Text as words: ligatures and typographic quotes unfolded, runs of white space made one space."""
    s = unicodedata.normalize("NFKC", s)
    s = s.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0xA0: " ", 0xAD: None})
    return re.sub(r"\s+", " ", s).strip()


def squeeze(s: str) -> str:
    """Text compared word for word allowing hyphenation and spacing: normalized, then without white space or
    hyphens, so a word broken at a line's end reads as the word."""
    return re.sub(r"[\s\-‐‑]", "", normalize(s))


def fold(s: str) -> str:
    """Squeezed and case-folded, as a title or a name set in capitals is compared."""
    return squeeze(s).casefold()


def title_lines(lines: list[Line], title: str) -> int:
    """How many of the page's first lines read as the title, or 0 if they do not: their text, folded, is the
    title's, save that a colon of the title may fall at a line break and be left out there."""
    want, at = fold(title), 0
    for i, line in enumerate(lines):
        got = fold(line.text)
        if i and want[at:at + 1] == ":" and not want.startswith(got, at):
            at += 1
        if not got or not want.startswith(got, at):
            return 0
        at += len(got)
        if at == len(want):
            return i + 1
    return 0


def in_text(title: str, page_text: str) -> bool:
    """The title is in the text, folded, under the same allowance: a colon may be left out only at a line break."""
    lines = "\n".join(f for f in (fold(line) for line in page_text.splitlines()) if f)
    pattern = "\n?".join("(?::|(?=\n))" if c == ":" else re.escape(c) for c in fold(title))
    return re.search(pattern, lines) is not None


def _masked(line: str) -> str:
    """A line's text with each run of digits as one #, so that running heads and page numbers read alike."""
    return re.sub(r"\d+", "#", normalize(line))


def furniture(every: list[list[str]]) -> list[set[int]]:
    """The lines repeated at the heads and feet of pages (running heads, page numbers, a long table's repeated
    head), page by page, by their place on the page. Each page's first line is furniture when it is a bare number
    or when, its numbers masked, it is also the first line of another page; on the pages where it was, the next line
    is held to the same test among those pages' next lines, and so on down. The feet are taken likewise, from each
    page's last line up."""
    out: list[set[int]] = [set() for _ in every]
    for step in (1, -1):
        depth = {n: 0 for n, lines in enumerate(every) if lines}
        while depth:
            at = {n: (d if step == 1 else len(every[n]) - 1 - d) for n, d in depth.items()}
            at = {n: i for n, i in at.items() if 0 <= i < len(every[n]) and i not in out[n]}
            seen = Counter(_masked(every[n][i]) for n, i in at.items())
            depth = {}
            for n, i in at.items():
                text = _masked(every[n][i])
                if text == "#" or seen[text] > 1:
                    out[n].add(i)
                    depth[n] = (i + 1) if step == 1 else (len(every[n]) - i)
    return out


def words(pdf: Path, without_headings: bool = False) -> list[str]:
    """The PDF's words, page by page and line by line in the content streams' order, furniture set aside; and, with
    `without_headings`, the lines that read as a References heading too."""
    every = stream_pages(pdf)
    out = []
    for lines, aside in zip(every, furniture(every)):
        for i, line in enumerate(lines):
            if i not in aside and not (without_headings and is_heading(line)):
                out += line.split()
    return out


def profile(pdf: Path, title: str) -> Profile:
    p = Profile(size=pdf.stat().st_size, fonts=fonts(pdf))
    every = pages(pdf)
    if not every:
        return p
    page1 = every[0]
    p.page1_text = text(pdf, 1, 1)
    p.largest_size = max((line.size for line in page1), default=0)
    n = title_lines(page1, title)
    if n:
        p.title_lines = page1[:n]
        p.line_below = page1[n] if n < len(page1) else None
        p.title_size = max(line.size for line in p.title_lines)
    chars: Counter[int] = Counter()
    for lines in every:
        for line in lines:
            for run in line.runs:
                chars[run.size] += len(re.sub(r"\s", "", run.text))
    if chars:
        p.body_size, p.body_chars = chars.most_common(1)[0]
        p.total_chars = sum(chars.values())
    p.headings = headings(pdf)
    return p


def problems(p: Profile, *, title: str, authors: list[str], route: str, recorded_ratio: float | None) -> list[str]:
    """Each of Scholar's PDF rules this profile breaks, and a measured ratio that is not the recorded one."""
    out = []
    if p.size >= MAX_BYTES:
        out.append(f"the PDF is {p.size} bytes, not under {MAX_BYTES}")
    if p.type3:
        out.append(f"Type 3 fonts: {', '.join(p.type3)}")
    page1 = fold(p.page1_text)
    if not in_text(title, p.page1_text):
        out.append("the title is not in page 1's text")
    for name in authors:
        if fold(name) not in page1:
            out.append(f"the author {name} is not in page 1's text")
    if not p.title_lines:
        out.append("the title is not the first text on page 1")
    else:
        if p.title_size < p.largest_size:
            out.append(f"the title ({p.title_size}) is not the largest text on page 1 ({p.largest_size})")
        below = normalize(p.line_below.text) if p.line_below else ""
        for name in authors:
            if fold(name) not in fold(below):
                out.append(f"the author {name} is not on the line below the title (it reads {below!r})")
    if not p.headings:
        out.append("no References heading")
    floor = DEPOSITED_FLOOR if route == "deposited" else COPY_FLOOR
    if recorded_ratio is None:
        out.append(f"no title ratio recorded; measured {p.ratio:.2f}")
    else:
        if round(p.ratio, 2) != recorded_ratio:
            out.append(f"the title ratio measures {p.title_size}/{p.body_size} = {p.ratio:.4f} ({p.ratio:.2f}); "
                       f"papers.yaml records {recorded_ratio}")
        if recorded_ratio < floor:
            if route == "deposited":
                out.append(f"the recorded title ratio {recorded_ratio} is below {floor}: the paper takes the "
                           f"scholar-copy route")
            else:
                out.append(f"the recorded title ratio {recorded_ratio} is below {floor}, a Scholar copy's floor")
    return out
