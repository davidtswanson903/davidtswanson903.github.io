"""Each Scholar copy against the deposited PDF it copies: copy.json tied to the record's zip, the stored member and
the committed flag file, and the copy's words the deposited PDF's; the cached zip, where make fetch kept it; then each
check's planted fault."""
from __future__ import annotations

import copy
import io
import shutil
import zipfile

import pytest

import common
import pdfmake
import sitecheck
from plant import PAPERS, has, planted

COPIES = [p for p in PAPERS if p["route"] == "scholar-copy"]
MEMBERS = [p for p in PAPERS if p.get("member")]


@pytest.mark.parametrize("entry", COPIES, ids=[p["name"] for p in COPIES])
def test_copy(entry):
    assert sitecheck.copy_problems(entry, common.Stored.of(entry)) == []


@pytest.mark.parametrize("entry", MEMBERS, ids=[p["name"] for p in MEMBERS])
def test_cached_zip(entry):
    """Where make fetch kept the record's zip in the ignored cache/: its md5 is the record's, and its member the
    stored PDF."""
    path = common.cached_file(entry)
    if not path.is_file():
        pytest.skip("no cached zip; make fetch keeps one")
    stored = common.Stored.of(entry)
    data = path.read_bytes()
    assert common.md5(data) == common.record_md5(common.load_json(stored.paper), entry["file"])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.read(common.load_json(stored.member_ids)["member"]) == stored.pdf.read_bytes()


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
