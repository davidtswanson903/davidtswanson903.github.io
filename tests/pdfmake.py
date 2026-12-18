"""Small PDFs written by hand for the planted faults: each line of text set in Helvetica (a standard Type 1 font, not
embedded) or in a one-glyph Type 3 font, at a given size and height on the page."""
from __future__ import annotations

from dataclasses import dataclass, field

LOREM = ("The body of the paper runs on for many lines at its own size so that it carries most of the "
         "characters on the page.")


@dataclass
class Doc:
    # (font, size, y, text), set at x = 72, or (font, size, y, text, x)
    pages: list[list[tuple]] = field(default_factory=list)
    pad: int = 0  # bytes of an unused stream, to make the file large
    shapes_only: bool = False  # page 1 drawn with no text at all

    def page(self) -> list[tuple[str, float, float, str]]:
        self.pages.append([])
        return self.pages[-1]


TITLE = "A Synthetic Paper Title"
AUTHOR = "Jane Q. Example"


def paper(title_size: float = 24, body_size: float = 10, date_line: bool = False, references: bool = True,
          type3: bool = False, pad: int = 0, shapes_only: bool = False, title: tuple[str, ...] = (TITLE,),
          author: str = AUTHOR, before: str | None = None, words: dict[str, str] | None = None) -> bytes:
    """A two-page paper: title (one line per entry of `title`), author, body lines, and a References heading over
    entries on page 2; a running head and a page number at the head and foot of each page. `before` sets a line
    above the title; `words` replaces words of the body."""
    doc = Doc(pad=pad, shapes_only=shapes_only)
    body = LOREM
    for old, new in (words or {}).items():
        body = body.replace(old, new)
    p1 = doc.page()
    y = 720.0
    if before:
        p1.append(("F1", 12, y + 30, before))
    for line in title:
        p1.append(("F1", title_size, y, line))
        y -= title_size * 1.4
    if date_line:
        p1.append(("F1", 12, y, "4 December 2026"))
        y -= 18
    p1.append(("F1", 12, y, author))
    y -= 30
    for _ in range(30):
        p1.append(("F1", body_size, y, body))
        y -= body_size * 1.5
    p1.append(("F1", body_size, 40, "1"))
    p2 = doc.page()
    p2.append(("F1", 8, 760, "A SYNTHETIC RUNNING HEAD"))
    p2.append(("F1", body_size, 40, "2"))
    y = 720.0
    if type3:  # on page 2, so that it plants only the font and leaves page 1's sizes alone
        p2.append(("F3", body_size, y, "aaaa"))
        y -= body_size * 3
    for _ in range(20):
        p2.append(("F1", body_size, y, body))
        y -= body_size * 1.5
    if references:
        p2.append(("F1", 14, y - 10, "References"))
        y -= 34
    p2.append(("F1", body_size, y, "Example, J. Q. (2026). A cited work. A Journal."))
    return write(doc, type3=type3)


def columns(headings: int = 0, deposited_heading: bool = False, words: dict[str, str] | None = None) -> bytes:
    """A one-page paper set in two columns, as TeX sets one: its content stream gives the title block, then the
    whole first column, then the whole second, and a page number. Each column's lines are distinct, so that their
    order counts. `headings` sets that many "REFERENCES" lines at the head of the second column, each moving its
    lines one line down, as a copy's added heading does; `deposited_heading` sets one in the first column instead,
    the heading a deposited PDF already has; `words` replaces words of the columns' lines."""
    doc = Doc()
    page = doc.page()
    page.append(("F1", 24, 720, TITLE))
    page.append(("F1", 12, 690, AUTHOR))
    left = [f"Left column line {n} sets words of the first column" for n in range(1, 25)]
    right = [f"Right column entry {n} cites a work of the second column" for n in range(1, 25)]
    if deposited_heading:
        left.insert(12, "REFERENCES")
    for n, text in enumerate(left):
        for old, new in (words or {}).items():
            text = text.replace(old, new)
        page.append(("F1", 9, 650 - 12 * n, text, 72))
    lines = ["REFERENCES"] * headings + right
    for n, text in enumerate(lines):
        for old, new in (words or {}).items():
            text = text.replace(old, new)
        page.append(("F1", 9, 650 - 12 * n, text, 320))
    page.append(("F1", 9, 40, "1"))
    return write(doc)


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write(doc: Doc, type3: bool = False) -> bytes:
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    def stream(data: bytes, extra: str = "") -> bytes:
        return b"<< /Length %d%s >>\nstream\n" % (len(data), extra.encode()) + data + b"\nendstream"

    catalog = add(b"")  # filled in below
    pages_id = add(b"")
    helvetica = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    fonts = f"/F1 {helvetica} 0 R"
    if type3:
        glyph = add(stream(b"1000 0 0 0 750 750 d1\n0 0 750 750 re f"))
        t3 = add(b"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 750 750] /FontMatrix [0.001 0 0 0.001 0 0] "
                 b"/CharProcs << /a %d 0 R >> /Encoding << /Type /Encoding /Differences [97 /a] >> "
                 b"/FirstChar 97 /LastChar 97 /Widths [1000] /Resources << >> >>" % glyph)
        fonts += f" /F3 {t3} 0 R"
    kids = []
    for n, lines in enumerate(doc.pages):
        if n == 0 and doc.shapes_only:
            content = b"0 0 0 rg\n72 600 468 100 re f\n"
        else:
            content = b"".join(b"BT /%s %g Tf %g %g Td (%s) Tj ET\n" % (font.encode(), size, (x or [72])[0], y,
                                                                         _escape(text).encode("latin-1"))
                               for font, size, y, text, *x in lines)
        contents = add(stream(content))
        kids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
                        f"/Resources << /Font << {fonts} >> >> /Contents {contents} 0 R >>".encode()))
    if doc.pad:
        add(stream(b"0" * doc.pad))
    objects[catalog - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
    objects[pages_id - 1] = (f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] "
                             f"/Count {len(kids)} >>").encode()
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, catalog, xref)
    return bytes(out)
