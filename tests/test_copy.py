"""Each Scholar copy against the deposited PDF it copies: copy.json tied to the zip it was built from, the stored
member and the committed flag file, and the copy's words the deposited PDF's; then each check's planted fault."""
from __future__ import annotations

import copy
import json
import shutil

import pytest

import common
import pdfcheck
import pdfmake
import sitecheck
from plant import PAPERS, has, planted

COPIES = [p for p in PAPERS if p["route"] == "scholar-copy"]
MEMBERS = [p for p in PAPERS if p.get("member")]
ZIPPED = [p for p in PAPERS if p.get("copy_zip")]


@pytest.mark.parametrize("entry", COPIES, ids=[p["name"] for p in COPIES])
def test_copy(entry):
    assert sitecheck.copy_problems(entry, common.Stored.of(entry)) == []


def _pair(tmp_path, **copy) -> tuple:
    deposited, copied = tmp_path / "deposited.pdf", tmp_path / "copy.pdf"
    deposited.write_bytes(pdfmake.paper())
    copied.write_bytes(pdfmake.paper(**copy))
    return deposited, copied


def test_words_allow_a_larger_title(tmp_path):
    """A copy whose title alone is larger, and so set on more lines, has the deposited PDF's words and title
    words."""
    pair = _pair(tmp_path, title_size=36, title=("A Synthetic Paper", "Title"))
    assert sitecheck.copy_words_problems(*pair) == []
    assert sitecheck.copy_title_problems(*pair, pdfmake.TITLE) == []


def test_plant_copy_words(tmp_path):
    """A copy with a word of its body changed fails."""
    assert has(sitecheck.copy_words_problems(*_pair(tmp_path, words={"body": "bodies"})),
               "the copy's words are not the deposited PDF's")


def _columns(tmp_path, deposited: dict | None = None, **copied) -> tuple:
    pair = tmp_path / "deposited.pdf", tmp_path / "copy.pdf"
    pair[0].write_bytes(pdfmake.columns(**(deposited or {})))
    pair[1].write_bytes(pdfmake.columns(**copied))
    return pair


def test_words_read_columns_in_stream_order(tmp_path):
    """A page set in two columns is read a column at a time, in its content stream's order: a copy whose second
    column runs a line lower, under the References heading the deposited page lacks, has the deposited page's
    words with that one heading line set aside. Read line by line across both columns, the two would part at the
    first line the heading moved."""
    pair = _columns(tmp_path, headings=1)
    assert sitecheck.heading_added(*pair)
    assert sitecheck.copy_words_problems(*pair) == []
    across = [[w for lines in pdfcheck.pages(pdf) for line in lines for w in line.text.split()] for pdf in pair]
    assert across[0] != [w for w in across[1] if w != "REFERENCES"]


COLUMN_PLANTS = {
    "a body word changed beside the added heading": (None, dict(headings=1, words={"cites": "quotes"}),
                                                     "the copy's words are not the deposited PDF's"),
    "two headings added": (None, dict(headings=2), "the copy's words are not the deposited PDF's"),
    "a heading added where the deposited PDF has one": (dict(deposited_heading=True),
                                                        dict(headings=1, deposited_heading=True),
                                                        "the copy's words are not the deposited PDF's"),
}


@pytest.mark.parametrize("deposited, copied, phrase", COLUMN_PLANTS.values(), ids=COLUMN_PLANTS.keys())
def test_plant_heading_allowance(tmp_path, deposited, copied, phrase):
    """The copy may add one References heading, where the deposited PDF has none, and nothing else: a changed word
    beside it, a second heading, or a heading added to a PDF that has one fails; the copy with one heading passes."""
    assert has(sitecheck.copy_words_problems(*_columns(tmp_path, deposited, **copied)), phrase)
    assert sitecheck.copy_words_problems(*_columns(tmp_path, headings=1)) == []


def test_plant_copy_title(tmp_path):
    """A copy whose page 1 does not start with the title fails the title words."""
    assert has(sitecheck.copy_title_problems(*_pair(tmp_path, before="Preprint"), pdfmake.TITLE),
               "the copy's page-1 title words")


def test_plant_copy_ratio():
    """A copy's recorded title ratio under 1.8 fails, and passes restored."""
    entry = copy.deepcopy(COPIES[0])
    stored = common.Stored.of(entry)
    entry["title_ratio"] = 1.75
    assert has(sitecheck.pdf_problems(common.SITE, entry, stored)[0], "below 1.8, a Scholar copy's floor")
    assert sitecheck.pdf_problems(common.SITE, COPIES[0], stored)[0] == []


def test_plant_flag_file(tmp_path):
    """A flag file changed after the copy was built fails, and passes restored."""
    entry = COPIES[0]
    stored = common.Stored.of(entry)
    scholar = tmp_path / "scholar"
    shutil.copytree(common.SCHOLAR, scholar)
    check = lambda: sitecheck.copy_problems(entry, stored, scholar)  # noqa: E731
    assert check() == []
    with planted(common.flag_file(entry, scholar), "baselineskip25", "baselineskip26"):
        assert has(check(), "is not the one copy.json records"), check()
    assert check() == []


def test_plant_copy_record(records_copy):
    """A stored copy that is not the one copy.json describes fails, and so does copy.json naming another member or
    another zip; each passes restored."""
    entry = COPIES[0]
    stored = common.Stored.of(entry, records_copy)
    check = lambda: sitecheck.copy_problems(entry, stored)  # noqa: E731
    assert check() == []
    for path, old, new, phrase in (
            (stored.copy, b"%%EOF", b"%%EOG", "the stored copy is not the one copy.json records"),
            (stored.copy_ids, "/paper/companion.pdf", "/paper/other.pdf", "is not member.json's"),
            (stored.copy_ids, '"zip_md5": "', '"zip_md5": "0', "is not the record's")):
        with planted(path, old, new):
            assert has(check(), phrase), check()
    assert check() == []


@pytest.mark.parametrize("entry", ZIPPED, ids=[p["name"] for p in ZIPPED])
def test_plant_copy_from_repository_zip(records_copy, entry):
    """A copy built from the repository record's zip: copy.json naming another zip, another md5 or another record
    fails, and so does a release flag file that is not the committed one, a zip_flag beside another folder, or no
    word on the release's flag file; each passes restored."""
    stored = common.Stored.of(entry, records_copy)
    check = lambda: sitecheck.copy_problems(entry, stored)  # noqa: E731
    assert check() == []
    found = json.loads(stored.copy_ids.read_text(encoding="utf-8"))["zip_flag"]
    assert found, "the release carries its own flag file, so the check holds the two equal"
    for old, new, phrase in (
            (f'"zip": "{entry["copy_zip"]}"', '"zip": "other.zip"', "is not the record's"),
            ('"zip_md5": "', '"zip_md5": "0', "is not the record's"),
            (f'"record": "{entry["repository_record"]}"', f'"record": "{entry["record"]}"', "the record that holds"),
            (f'"sha256": "{found["sha256"]}"', f'"sha256": "0{found["sha256"][1:]}"', "is not the flag file"),
            ("/paper/scholar.tex", "/other/scholar.tex", "the flag file's name beside the member"),
            ('"zip_flag": {', '"zip_flagged": {', "does not say whether the zip carries a flag file")):
        with planted(stored.copy_ids, old, new):
            assert has(check(), phrase), check()
    assert check() == []


@pytest.mark.parametrize("entry", COPIES, ids=[p["name"] for p in COPIES])
def test_plant_copy_note(site_copy, entry):
    """A copy's page whose note names the References heading where the copy adds none, or leaves it out where the
    copy adds one, fails; a deposited PDF's page with a note fails; each passes restored."""
    stored = common.Stored.of(entry)
    page = site_copy / "papers" / entry["name"] / "index.html"

    def check(e: dict = entry) -> list[str]:
        return sitecheck.note_problems(sitecheck.Page(page.read_text(encoding="utf-8")), e, stored)

    assert check() == []
    heading = " and a References heading added over its bibliography"
    if sitecheck.heading_added(stored.pdf, stored.copy):
        old, new = heading + ";", ";"
    else:
        old, new = "larger;", "larger" + heading + ";"
    with planted(page, old, new):
        assert has(check(), "does not say what the copy changes"), check()
    assert has(check(dict(entry, route="deposited")), "but its PDF is the deposited one")
    assert check() == []


def test_plant_deposited_pdf_on_the_copy_route(site_copy):
    """The deposited PDF served on the copy route fails: it is not the stored copy, and its title ratio is not the
    one papers.yaml records."""
    entry = COPIES[0]
    stored = common.Stored.of(entry)
    pdf = site_copy / "papers" / entry["name"] / f"{entry['name']}.pdf"
    assert sitecheck.pdf_problems(site_copy, entry, stored)[0] == []
    pdf.write_bytes(stored.pdf.read_bytes())
    problems = sitecheck.pdf_problems(site_copy, entry, stored)[0]
    assert has(problems, "is not the Scholar copy") and has(problems, f"papers.yaml records {entry['title_ratio']}")
