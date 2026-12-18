""".zenodo.json, the site's own archive record on Zenodo: what the build writes now, in the fields of Zenodo's deposit
metadata, with no version, date or email; then each check's planted fault."""
from __future__ import annotations

import json

import pytest

import common
import zenodo
from plant import has

SETTINGS = common.config()
EXPECTED = zenodo.text(zenodo.record(SETTINGS))
WRITTEN = common.ZENODO.read_bytes().decode("utf-8")


def test_zenodo_json_is_current():
    assert zenodo.problems(WRITTEN, EXPECTED) == []


def test_zenodo_json_fields():
    """Software, open, MIT; the creator with an ORCID iD; every paper the site carries, by DOI, as a work it
    documents; the description from README.md, naming each paper's PDF under its own licence."""
    fields = json.loads(WRITTEN)
    assert (fields["upload_type"], fields["access_right"], fields["license"]) == ("software", "open", "mit")
    assert all(c.get("orcid") for c in fields["creators"]) and len(fields["creators"]) == 1
    dois = {e["record"] for e in SETTINGS["papers"]} | {e["record"] for e in SETTINGS.get("own_sites") or []}
    assert {r["identifier"] for r in fields["related_identifiers"]} == dois
    assert "Each paper's text and PDF keep the licence their Zenodo record gives" in fields["description"]
    assert fields["keywords"]


def test_readme_parts():
    heading, opening, licences = zenodo.readme_parts("# t\n\nA, b.\n\nC.\n\n## X\n\nY.\n\n## Licences\n\nL.\n")
    assert (heading, opening, licences) == ("t", ["A, b.", "C."], ["L."])
    with pytest.raises(ValueError, match="no Licences section"):
        zenodo.readme_parts("# t\n\nA.\n")


PLANTS = {
    "not current": (lambda f: f | {"title": f["title"] + " x"}, "is not what the build writes now"),
    "a key Zenodo does not take": (lambda f: f | {"homepage": "x"}, "not keys of Zenodo's deposit metadata"),
    "a version": (lambda f: f | {"version": "v1.0.0"}, "which Zenodo gives"),
    "a date": (lambda f: f | {"publication_date": "2026-12-16"}, "which Zenodo gives"),
    "an email address": (lambda f: f | {"creators": [{"name": "x", "email": "someone@example.org"}]},
                         "holds an email address"),
    "a tag Zenodo does not take": (lambda f: f | {"description": f["description"] + "<h2>x</h2>"},
                                   "holds h2"),
    "another relation": (lambda f: f | {"related_identifiers": [{"identifier": "x", "relation": "cites",
                                                                 "scheme": "doi"}]}, "otherwise than as a DOI"),
}


@pytest.mark.parametrize("change, phrase", PLANTS.values(), ids=PLANTS.keys())
def test_plant_zenodo_json(change, phrase):
    planted = zenodo.text(change(json.loads(WRITTEN)))
    assert has(zenodo.problems(planted, EXPECTED), phrase)
    assert zenodo.problems(WRITTEN, EXPECTED) == []


def test_plant_readme_changed(tmp_path):
    """A README whose opening changes changes the description: the committed file is then not current."""
    readme = tmp_path / "README.md"
    readme.write_bytes(common.README.read_bytes().replace(b"The site of", b"The pages of", 1))
    changed = zenodo.text(zenodo.record(SETTINGS, readme=readme))
    assert has(zenodo.problems(WRITTEN, changed), "is not what the build writes now")
