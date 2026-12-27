"""Each PDF the site carries against Scholar's rules for the file, and the measured title ratio against the one
papers.yaml records; then each rule's planted fault, in hand-made PDFs and in a copy of the deposited one."""
from __future__ import annotations

import copy

import pytest

import common
import pdfcheck
import pdfmake
import sitecheck
from plant import IDS, PAPERS, has, planted

TITLE = pdfmake.TITLE
AUTHOR = pdfmake.AUTHOR


@pytest.mark.parametrize("entry", PAPERS, ids=IDS)
def test_pdf(entry):
    problems, profile = sitecheck.pdf_problems(common.SITE, entry, common.Stored.of(entry))
    assert problems == [], (f"title {profile.title_size}, body {profile.body_size} in thirds of a point "
                            f"({profile.body_chars} of {profile.total_chars} characters), ratio {profile.ratio:.4f}")


def synthetic(tmp_path, recorded: float | None = None, record_title: str = TITLE, **kw) -> list[str]:
    """The rules on a hand-made paper whose record has `record_title`; `kw` sets the paper (pdfmake.paper)."""
    pdf = tmp_path / "synthetic.pdf"
    pdf.write_bytes(pdfmake.paper(**kw))
    profile = pdfcheck.profile(pdf, record_title)
    ratio = recorded if recorded is not None else round(profile.ratio, 2)
    return pdfcheck.problems(profile, title=record_title, authors=[AUTHOR], route="deposited", recorded_ratio=ratio)


def test_synthetic_paper_passes(tmp_path):
    """The hand-made paper the plants start from passes every rule, its title 2.4 times its body (72 against 30
    thirds of a point)."""
    assert synthetic(tmp_path, recorded=2.4) == []


def test_title_matching_allowances(tmp_path):
    """Title and author set in capitals pass, case-folded; so does a colon of the title left out where the title
    breaks into a subtitle on its own line, and one kept at the end of a line."""
    capitals = dict(title=("A SYNTHETIC PAPER:", "TITLE"), author="JANE Q. EXAMPLE")
    assert synthetic(tmp_path, recorded=2.4, record_title="A Synthetic Paper: Title", **capitals) == []
    subtitle = dict(title=("A Synthetic Paper", "Title"))
    assert synthetic(tmp_path, recorded=2.4, record_title="A Synthetic Paper: Title", **subtitle) == []


PLANTS = {
    "title not the largest (a Type 3-free PDF with a small title)":
        (dict(title_size=10, body_size=12), "is not the largest text on page 1"),
    "a title that does not start page 1": (dict(before="Preprint"), "the title is not the first text on page 1"),
    "a colon dropped within a line": (dict(title=("A Synthetic Paper Title",), record_title="A Synthetic: Paper Title"),
                                      "the title is not the first text on page 1"),
    "a colon dropped within a line, before a line break":
        (dict(title=("A Synthetic Paper", "Title"), record_title="A Synthetic: Paper Title"),
         "the title is not in page 1's text"),
    "a Type 3 font": (dict(type3=True), "Type 3 fonts"),
    "no searchable text on page 1": (dict(shapes_only=True), "the title is not in page 1's text"),
    "a date line between the title and the author": (dict(date_line=True), "is not on the line below the title"),
    "no References heading": (dict(references=False), "no References heading"),
    "5 MB or more": (dict(pad=pdfcheck.MAX_BYTES), "not under"),
}


@pytest.mark.parametrize("plant", PLANTS, ids=list(PLANTS))
def test_plant_synthetic(tmp_path, plant):
    kw, phrase = PLANTS[plant]
    assert has(synthetic(tmp_path, **kw), phrase)
    assert synthetic(tmp_path, recorded=2.4) == []


def test_heading_in_a_column(tmp_path):
    """A References heading set at the head of a page's second column is found, a line of its own in the content
    streams' order, where pdftohtml's lines join it to the first column's line beside it; a page without one has
    none."""
    pdf = tmp_path / "columns.pdf"
    pdf.write_bytes(pdfmake.columns(headings=1))
    assert pdfcheck.headings(pdf) == ["REFERENCES"]
    assert not [line for lines in pdfcheck.pages(pdf) for line in lines if pdfcheck.is_heading(line.text)]
    pdf.write_bytes(pdfmake.columns())
    assert pdfcheck.headings(pdf) == []


def test_plant_changed_byte(site_copy):
    """A changed byte in the site's PDF fails the md5, and passes restored."""
    entry = PAPERS[0]
    stored = common.Stored.of(entry)
    pdf = site_copy / "papers" / entry["name"] / f"{entry['name']}.pdf"
    assert sitecheck.pdf_problems(site_copy, entry, stored)[0] == []
    with planted(pdf, b"%%EOF", b"%%EOG"):
        assert has(sitecheck.pdf_problems(site_copy, entry, stored)[0], "md5")
    assert sitecheck.pdf_problems(site_copy, entry, stored)[0] == []


@pytest.mark.parametrize("recorded, phrase", [(1.45, "is below 1.5"), (1.60, "papers.yaml records 1.6")],
                         ids=["recorded ratio below 1.5 on the deposited route", "measured ratio not the recorded"])
def test_plant_ratio(recorded, phrase):
    entry = copy.deepcopy(PAPERS[0])
    stored = common.Stored.of(entry)
    entry["title_ratio"] = recorded
    assert has(sitecheck.pdf_problems(common.SITE, entry, stored)[0], phrase)
    assert sitecheck.pdf_problems(common.SITE, PAPERS[0], stored)[0] == []


def test_ratio_floors():
    """The deposited route's floor is 1.5 and a Scholar copy's 1.8: a ratio of 1.6 passes the first and fails the
    second."""
    p = pdfcheck.Profile(size=1, title_size=48, body_size=30)
    assert not has(pdfcheck.problems(p, title="", authors=[], route="deposited", recorded_ratio=1.6), "below")
    assert has(pdfcheck.problems(p, title="", authors=[], route="scholar-copy", recorded_ratio=1.6),
               "below 1.8, a Scholar copy's floor")
    p = pdfcheck.Profile(size=1, title_size=42, body_size=30)
    assert has(pdfcheck.problems(p, title="", authors=[], route="deposited", recorded_ratio=1.4), "below 1.5")
