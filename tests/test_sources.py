"""The stored records and source: the ones papers.yaml names, tied to each other and to the release tag; the
record's abstract equal to the paper's source and found in its PDF."""
from __future__ import annotations

import copy
import subprocess

import pytest

import common
import pdfmake
import sitecheck
import sources
from plant import IDS, PAPERS, has, planted


@pytest.mark.parametrize("entry", PAPERS, ids=IDS)
def test_records_and_source(entry):
    assert sitecheck.source_problems(entry, common.Stored.of(entry)) == []


@pytest.mark.parametrize("entry", PAPERS, ids=IDS)
def test_release_is_the_tag(entry):
    """Where local.yaml names a clone, release.json's commit is the tag's, and the stored source file and the
    stored zip member are the tag's at their paths, read again now (git rev-parse and git show, read only)."""
    if not entry.get("github"):
        pytest.skip("no public repository")
    clone = common.local_settings().get("clones", {}).get(entry["name"])
    if not clone:
        pytest.skip("no local clone named in local.yaml")
    stored = common.Stored.of(entry)
    ids = common.load_json(stored.release)
    git = ["git", "--no-optional-locks", "-C", clone]
    tag = entry["tag"]
    origin = subprocess.run(git + ["config", "--get", "remote.origin.url"], capture_output=True, check=True)
    commit = subprocess.run(git + ["rev-parse", "--verify", f"{tag}^{{commit}}"], capture_output=True, check=True)
    assert origin.stdout.decode().strip().removesuffix(".git") == entry["github"]
    assert commit.stdout.decode().strip() == ids["commit"]
    if entry.get("source"):
        shown = subprocess.run(git + ["show", f"{tag}:{entry['source']['file']}"], capture_output=True, check=True)
        assert shown.stdout == stored.source.read_bytes()
    if entry.get("member"):
        path = common.load_json(stored.member_ids)["member"].split("/", 1)[1]  # past the zip's top folder
        shown = subprocess.run(git + ["show", f"{tag}:{path}"], capture_output=True, check=True)
        assert shown.stdout == stored.pdf.read_bytes()


@pytest.mark.parametrize("entry", PAPERS, ids=IDS)
def test_abstract(entry):
    stored = common.Stored.of(entry)
    assert sitecheck.abstract_problems(entry, stored, common.SITE / "papers" / entry["name"] /
                                       f"{entry['name']}.pdf") == []


def _stored(entry, records):
    return common.Stored.of(entry, records)


def test_plant_source_bytes(records_copy):
    """A stored source that is not the tag's blob fails, and passes restored."""
    entry = PAPERS[0]
    stored = _stored(entry, records_copy)
    assert sitecheck.source_problems(entry, stored) == []
    with planted(stored.source, "\\begin{abstract}", "\\begin{abstract} "):
        assert has(sitecheck.source_problems(entry, stored), "is not blob")
    assert sitecheck.source_problems(entry, stored) == []


def test_plant_tex_abstract_differs(records_copy):
    """An abstract in the source that differs from the record's fails, and passes restored."""
    entry = PAPERS[0]
    stored = _stored(entry, records_copy)
    pdf = stored.pdf
    assert sitecheck.abstract_problems(entry, stored, pdf) == []
    first = sitecheck.record_abstract_text(stored).split()[0]
    with planted(stored.source, "\\begin{abstract}\n" + first, "\\begin{abstract}\nNew " + first):
        assert has(sitecheck.abstract_problems(entry, stored, pdf), "is not")
    assert sitecheck.abstract_problems(entry, stored, pdf) == []


def test_plant_abstract_not_in_pdf(records_copy, tmp_path):
    """A PDF whose text lacks the abstract fails."""
    entry = PAPERS[0]
    stored = _stored(entry, records_copy)
    other = tmp_path / "other.pdf"
    other.write_bytes(pdfmake.paper())
    assert has(sitecheck.abstract_problems(entry, stored, other), "not in the PDF")
    assert sitecheck.abstract_problems(entry, stored, stored.pdf) == []


def test_plant_tex_markup_unread():
    """Markup the check does not understand stops it, rather than pass unread."""
    with pytest.raises(ValueError):
        sitecheck.tex_abstract("\\begin{abstract}A \\cite{x} claim.\\end{abstract}")
    assert sitecheck.tex_abstract("\\begin{abstract}A ``quoted'' claim -- \\emph{so}.\\end{abstract}") == \
        "A \u201cquoted\u201d claim \u2013 so."


def test_plant_printed_abstract_words(records_copy):
    """An abstract read from the PDF whose first or last words papers.yaml names wrongly fails, and passes
    restored."""
    entry = next(e for e in PAPERS if e["abstract"]["from"] == "pdf")
    stored = _stored(entry, records_copy)
    assert sitecheck.abstract_problems(entry, stored, stored.pdf) == []
    for key, value, phrase in (("paragraphs", ["Words not on page one"], "first words"),
                               ("last", "words not on page one.", "last words")):
        wrong = copy.deepcopy(entry)
        wrong["abstract"][key] = value
        assert has(sitecheck.abstract_problems(wrong, stored, stored.pdf), phrase)


def test_plant_member(records_copy):
    """A paper deposited in a zip: a changed byte of the stored PDF fails against member.json, and member.json
    naming another zip or another member fails against the record and papers.yaml; each passes restored."""
    entry = next(e for e in PAPERS if e.get("member"))
    stored = _stored(entry, records_copy)
    check = lambda: sitecheck.source_problems(entry, stored)  # noqa: E731
    assert check() == []
    for path, old, new, phrase in (
            (stored.pdf, b"%%EOF", b"%%EOG", "is not member.json's"),
            (stored.member_ids, '"zip_md5": "', '"zip_md5": "0', "is not the record's"),
            (stored.member_ids, "/paper/companion.pdf", "/paper/other.pdf", "does not end with")):
        with planted(path, old, new):
            assert has(check(), phrase), check()
    assert check() == []


def test_plant_paper_licence(records_copy):
    """A paper licence other than its deposit's: the record's notes not naming it fails, and a licence no stored
    record carries stops the page's check; both pass restored."""
    entry = next(e for e in PAPERS if e.get("paper_licence"))
    stored = _stored(entry, records_copy)
    assert sitecheck.source_problems(entry, stored) == []
    with planted(stored.paper_rdm, "The paper and the figures are under CC BY 4.0",
                 "The paper and the figures are under CC BY-SA 4.0"):
        assert has(sitecheck.source_problems(entry, stored), "no sentence of the record's notes names the paper")
    other = copy.deepcopy(entry)
    other["paper_licence"] = "cc-by-sa-4.0"
    with pytest.raises(ValueError, match="no stored record carries the licence"):
        sitecheck.paper_licence(other, stored)
    assert sitecheck.source_problems(entry, stored) == []


def test_plant_printed_abstract_hyphen():
    """A line of the printed abstract ending in a hyphen or a dash stops the build; lines are otherwise joined with
    a space, and paragraphs start at their first words."""
    text = "Title\r\nAbstract. One two three\r\nfour five six.\r\nSeven eight\r\nnine ten.\r\nKeywords: none\r\n"
    assert sources.pdf_abstract(text, ["One two", "Seven"], "nine ten.") == ["One two three four five six.",
                                                                           "Seven eight nine ten."]
    for broken in ("thr-\r\nee", "three—\r\nfour"):
        with pytest.raises(ValueError, match="ends in a hyphen or a dash"):
            sources.pdf_abstract(text.replace("three\r\nfour", broken), ["One two"], "nine ten.")
