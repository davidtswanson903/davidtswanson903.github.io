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

TITLE = "A Synthetic Paper Title"
AUTHOR = "Jane Q. Example"


@pytest.mark.parametrize("entry", PAPERS, ids=IDS)
def test_pdf(entry):
    problems, profile = sitecheck.pdf_problems(common.SITE, entry, common.Stored.of(entry))
    assert problems == [], (f"title {profile.title_height:.4f}, body {profile.body_height:.4f} "
                            f"({profile.body_chars} of {profile.total_chars} characters), ratio {profile.ratio:.4f}")


def synthetic(tmp_path, recorded: float | None = None, **kw) -> list[str]:
    pdf = tmp_path / "synthetic.pdf"
    pdf.write_bytes(pdfmake.paper(**kw))
    profile = pdfcheck.profile(pdf, TITLE)
    ratio = recorded if recorded is not None else round(profile.ratio, 2)
    return pdfcheck.problems(profile, title=TITLE, authors=[AUTHOR], route="deposited", recorded_ratio=ratio)


def test_synthetic_paper_passes(tmp_path):
    """The hand-made paper the plants start from passes every rule, its title 2.4 times its body."""
    assert synthetic(tmp_path, recorded=2.4) == []


PLANTS = {
    "title not the largest (a Type 3-free PDF with a small title)":
        (dict(title_size=10, body_size=12), "is not the largest text on page 1"),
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


def test_ratio_floor_only_binds_deposited():
    """The 1.5 floor is the deposited route's; a Scholar copy's ratio is held only to its recorded value."""
    p = pdfcheck.Profile(size=1, title_height=14.0, body_height=10.0)
    assert not has(pdfcheck.problems(p, title="", authors=[], route="scholar-copy", recorded_ratio=1.4), "below")
    assert has(pdfcheck.problems(p, title="", authors=[], route="deposited", recorded_ratio=1.4), "below")
