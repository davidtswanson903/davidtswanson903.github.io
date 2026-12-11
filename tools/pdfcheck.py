"""A PDF against Google Scholar's rules for the file, read with poppler's pdffonts and pdftotext only.

Scholar asks for a PDF under 5 MB with searchable text, the title in a large font at the top of page 1, the authors
on the line below it, and a References heading over the entries. What is measured:

- the words' boxes from `pdftotext -bbox-layout`, grouped into poppler's lines and sorted top to bottom;
- the title: the first lines of page 1, whose words read as the record's title;
- the title's height: its tallest word box, which must be the tallest on page 1;
- the body's height: the word-box height carried by the most characters in the whole document;
- the title ratio: the title's height over the body's, rounded to two decimals when compared with the ratio
  recorded in papers.yaml, so a changed PDF is caught.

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
DEPOSITED_FLOOR = 1.5  # the lowest recorded title ratio the deposited route takes (DECISIONS row 7)

_LINE = re.compile(r"<line [^>]*>(.*?)</line>", re.S)
_WORD = re.compile(r'<word xMin="([-\d.]+)" yMin="([-\d.]+)" xMax="([-\d.]+)" yMax="([-\d.]+)">(.*?)</word>')
_HEADING = re.compile(r"^(?:\d+\.?\s+)?References$")


@dataclass(frozen=True)
class Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass(frozen=True)
class Line:
    words: tuple[Word, ...]

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def top(self) -> float:
        return min(w.y0 for w in self.words)

    @property
    def left(self) -> float:
        return min(w.x0 for w in self.words)


@dataclass
class Profile:
    """What the checks read off one PDF."""

    size: int
    fonts: list[tuple[str, str]] = field(default_factory=list)  # (name, type)
    title_lines: list[Line] = field(default_factory=list)
    line_below: Line | None = None
    title_height: float = 0.0
    largest_height: float = 0.0
    body_height: float = 0.0
    body_chars: int = 0
    total_chars: int = 0
    headings: list[str] = field(default_factory=list)
    page1_text: str = ""

    @property
    def ratio(self) -> float:
        return self.title_height / self.body_height if self.body_height else 0.0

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


def pages(pdf: Path) -> list[list[Line]]:
    """Every page's lines, as poppler groups them, top to bottom."""
    out = []
    for page in _run("pdftotext", "-enc", "UTF-8", "-bbox-layout", str(pdf), "-").split("<page ")[1:]:
        lines = []
        for body in _LINE.findall(page):
            words = tuple(Word(float(a), float(b), float(c), float(d), html.unescape(t))
                          for a, b, c, d, t in _WORD.findall(body))
            if words:
                lines.append(Line(words))
        lines.sort(key=lambda line: (round(line.top, 1), line.left))
        out.append(lines)
    return out


def text(pdf: Path, first: int | None = None, last: int | None = None) -> str:
    args = ["pdftotext", "-enc", "UTF-8"]
    if first:
        args += ["-f", str(first)]
    if last:
        args += ["-l", str(last)]
    return _run(*args, str(pdf), "-")


def normalize(s: str) -> str:
    """Text as words: ligatures and typographic quotes unfolded, runs of white space made one space."""
    s = unicodedata.normalize("NFKC", s)
    s = s.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0xA0: " ", 0xAD: None})
    return re.sub(r"\s+", " ", s).strip()


def squeeze(s: str) -> str:
    """Text compared word for word allowing hyphenation and spacing: normalized, then without white space or
    hyphens, so a word broken at a line's end reads as the word."""
    return re.sub(r"[\s\-‐‑]", "", normalize(s))


def profile(pdf: Path, title: str) -> Profile:
    p = Profile(size=pdf.stat().st_size, fonts=fonts(pdf))
    every = pages(pdf)
    if not every:
        return p
    page1 = every[0]
    p.page1_text = text(pdf, 1, 1)
    words1 = [w for line in page1 for w in line.words]
    p.largest_height = max((w.height for w in words1), default=0.0)
    # The title: page 1's first lines, as many as it takes for their words to read as the title.
    wanted, got = squeeze(title), ""
    for i, line in enumerate(page1):
        got += squeeze(line.text)
        if got == wanted:
            p.title_lines = page1[:i + 1]
            p.line_below = page1[i + 1] if i + 1 < len(page1) else None
            break
        if not wanted.startswith(got):
            break
    p.title_height = max((w.height for line in p.title_lines for w in line.words), default=0.0)
    chars: Counter[float] = Counter()
    for lines in every:
        for line in lines:
            for w in line.words:
                chars[round(w.height, 4)] += len(w.text)
    if chars:
        p.body_height, p.body_chars = chars.most_common(1)[0]
        p.total_chars = sum(chars.values())
    p.headings = [line.text for lines in every for line in lines if _HEADING.match(normalize(line.text))]
    return p


def problems(p: Profile, *, title: str, authors: list[str], route: str, recorded_ratio: float | None) -> list[str]:
    """Each of Scholar's PDF rules this profile breaks, and a measured ratio that is not the recorded one."""
    out = []
    if p.size >= MAX_BYTES:
        out.append(f"the PDF is {p.size} bytes, not under {MAX_BYTES}")
    if p.type3:
        out.append(f"Type 3 fonts: {', '.join(p.type3)}")
    page1 = squeeze(p.page1_text)
    if squeeze(title) not in page1:
        out.append("the title is not in page 1's text")
    for name in authors:
        if squeeze(name) not in page1:
            out.append(f"the author {name} is not in page 1's text")
    if not p.title_lines:
        out.append("the title is not the first text on page 1")
    else:
        if p.title_height + 1e-6 < p.largest_height:
            out.append(f"the title ({p.title_height:.4f}) is not the largest text on page 1 ({p.largest_height:.4f})")
        below = normalize(p.line_below.text) if p.line_below else ""
        for name in authors:
            if squeeze(name) not in squeeze(below):
                out.append(f"the author {name} is not on the line below the title (it reads {below!r})")
    if not p.headings:
        out.append("no References heading")
    if recorded_ratio is None:
        out.append(f"no title ratio recorded; measured {p.ratio:.2f}")
    else:
        if round(p.ratio, 2) != recorded_ratio:
            out.append(f"the title ratio measures {p.ratio:.4f} ({p.ratio:.2f}); papers.yaml records {recorded_ratio}")
        if route == "deposited" and recorded_ratio < DEPOSITED_FLOOR:
            out.append(f"the recorded title ratio {recorded_ratio} is below {DEPOSITED_FLOOR}: the paper takes the "
                       f"scholar-copy route")
    return out
