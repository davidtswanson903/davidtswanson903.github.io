"""Each paper's page against its sources, then each page check's planted fault in a copy of the site."""
from __future__ import annotations

from html import escape

import pytest

import common
import sitecheck
from plant import IDS, PAPERS, has, planted


@pytest.mark.parametrize("entry", PAPERS, ids=IDS)
def test_page(entry, base, owner):
    assert sitecheck.page_problems(common.SITE, entry, common.Stored.of(entry), base, owner) == []


def _plants(entry, base):
    record = common.load_json(common.Stored.of(entry).paper)
    md = record["metadata"]
    name = entry["name"]
    pdf_url = f"{base}papers/{name}/{name}.pdf"
    author = f'<meta name="citation_author" content="{escape(md["creators"][0]["name"])}">\n'
    title = f'<meta name="citation_title" content="{escape(md["title"])}">\n'
    date = md["publication_date"]
    first = sitecheck.record_abstract_text(common.Stored.of(entry)).split(" ")[:4]
    return {
        "a missing citation_author": (author, "", "missing citation_author"),
        "citation_title twice": (title, title + title, "citation_title appears 2 times"),
        "a date in the wrong form": (f'content="{date.replace("-", "/")}"', f'content="{date}"',
                                     "is not in Scholar's form"),
        "the PDF in another directory": (f'content="{pdf_url}"', f'content="{base}pdfs/{name}.pdf"',
                                         "is not in the page's own directory"),
        "the PDF's address relative": (f'content="{pdf_url}"', f'content="{name}.pdf"', "is not absolute"),
        "an altered abstract": ("<p>" + " ".join(first), "<p>" + " ".join(first[:3] + ["altered"]),
                                "the page's abstract is not the record's"),
        "a tag not equal to its source": (f'content="{record["doi"]}"', f'content="{record["doi"]}0"',
                                          "citation_doi is"),
        "the JSON-LD not parsing": ('"@type": "ScholarlyArticle",', '"@type": "ScholarlyArticle"',
                                    "does not parse"),
        "the JSON-LD's author not a Person": ('"@type": "Person"', '"@type": "Organization"', "is not the Person"),
        "a noindex": ('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta name="robots" content="noindex">',
                      "noindex"),
        "a canonical link elsewhere": (f'<link rel="canonical" href="{base}papers/{name}/">',
                                       f'<link rel="canonical" href="{base}">', "canonical"),
    }


PLANT_NAMES = list(_plants(PAPERS[0], common.config()["site"]["base"]))


@pytest.mark.parametrize("plant", PLANT_NAMES, ids=PLANT_NAMES)
def test_plant_page(site_copy, base, owner, plant):
    entry = PAPERS[0]
    stored = common.Stored.of(entry)
    old, new, phrase = _plants(entry, base)[plant]
    page = site_copy / "papers" / entry["name"] / "index.html"
    check = lambda: sitecheck.page_problems(site_copy, entry, stored, base, owner)  # noqa: E731
    assert check() == []
    with planted(page, old, new):
        assert has(check(), phrase), check()
    assert check() == []


def test_plant_page_printed_abstract(site_copy, base, owner):
    """A page whose abstract is read from the PDF: a word of it altered fails, and so does an isBasedOn where the
    paper has no repository record; both pass restored."""
    entry = next(e for e in PAPERS if e["abstract"]["from"] == "pdf" and not e.get("repository_record"))
    stored = common.Stored.of(entry)
    page = site_copy / "papers" / entry["name"] / "index.html"
    check = lambda: sitecheck.page_problems(site_copy, entry, stored, base, owner)  # noqa: E731
    first = entry["abstract"]["paragraphs"][0]
    assert check() == []
    with planted(page, "<p>" + first, "<p>" + first.replace(" ", " altered ", 1)):
        assert has(check(), "the page's abstract is not the PDF's abstract"), check()
    with planted(page, '"@type": "ScholarlyArticle",', '"@type": "ScholarlyArticle",\n  "isBasedOn": {},'):
        assert has(check(), "JSON-LD has isBasedOn"), check()
    assert check() == []


def test_plant_page_deposit(site_copy, base, owner):
    """A paper published inside a software deposit: a type line not the deposit's, a licence tag that is the
    deposit's rather than the paper's, and an isBasedOn not the deposit's version each fail, and pass restored."""
    entry = next(e for e in PAPERS if e.get("paper_licence"))
    stored = common.Stored.of(entry)
    page = site_copy / "papers" / entry["name"] / "index.html"
    check = lambda: sitecheck.page_problems(site_copy, entry, stored, base, owner)  # noqa: E731
    assert check() == []
    for old, new, phrase in (
            ('<p class="meta">Paper in a software deposit,', '<p class="meta">Software,', "the page's type line"),
            ('<meta name="DC.rights" content="https://creativecommons.org/licenses/by/4.0/legalcode">',
             '<meta name="DC.rights" content="http://www.apache.org/licenses/LICENSE-2.0">', "DC.rights is"),
            ('"version": "1.1.0"', '"version": "1.0.0"', "JSON-LD isBasedOn version")):
        with planted(page, old, new):
            assert has(check(), phrase), check()
    assert check() == []
