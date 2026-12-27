"""CITATION.cff, the site's citation file: what the build writes now, in the Citation File Format 1.2.0, its DOI the
site's concept DOI and its title and author .zenodo.json's; then each check's planted fault."""
from __future__ import annotations

import json

import pytest
import yaml

import citation
import common
from plant import has

SETTINGS = common.config()
EXPECTED = citation.text(citation.record(SETTINGS))
WRITTEN = common.CITATION.read_bytes().decode("utf-8")
ZENODO = json.loads(common.ZENODO.read_bytes().decode("utf-8"))


def check(text: str = WRITTEN) -> list[str]:
    return citation.problems(text, EXPECTED, SETTINGS, ZENODO)


def test_citation_is_current():
    assert check() == []


def test_citation_fields():
    """Software, MIT, the site's concept DOI, its repository and address; one author with an ORCID iD."""
    fields = yaml.safe_load(WRITTEN)
    assert (fields["type"], fields["license"], fields["doi"]) == ("software", "MIT", SETTINGS["site"]["concept_doi"])
    assert fields["url"] == SETTINGS["site"]["base"]
    assert fields["repository-code"].endswith("/" + common.site_repository(SETTINGS["site"]["base"]))
    assert len(fields["authors"]) == 1 and fields["authors"][0]["orcid"].startswith("https://orcid.org/")


def _changed(change) -> str:
    return citation.text(change(yaml.safe_load(WRITTEN)))


PLANTS = {
    "not current": (lambda f: f | {"keywords": f["keywords"] + ["x"]}, "is not what the build writes now"),
    "a key the format does not take": (lambda f: f | {"homepage": "x"}, "not keys of the Citation File Format"),
    "a required key missing": (lambda f: {k: v for k, v in f.items() if k != "message"}, "which the format requires"),
    "another version of the format": (lambda f: f | {"cff-version": "1.1.0"}, "not 1.2.0"),
    "a version": (lambda f: f | {"version": "v1.1.0"}, "which a release's tag gives"),
    "a release date": (lambda f: f | {"date-released": "2026-12-17"}, "which a release's tag gives"),
    "an email address": (lambda f: f | {"contact": [{"email": "someone@example.org"}]}, "holds an email address"),
    "another DOI": (lambda f: f | {"doi": "10.5281/zenodo.25292705"}, "is not the site's concept DOI"),
    "another title": (lambda f: f | {"title": f["title"] + " x"}, "title is not .zenodo.json's"),
    "another author": (lambda f: f | {"authors": [{**f["authors"][0], "given-names": "D."}]},
                       "authors are not .zenodo.json's creators"),
}


@pytest.mark.parametrize("change, phrase", PLANTS.values(), ids=PLANTS.keys())
def test_plant_citation(change, phrase):
    assert has(check(_changed(change)), phrase)
    assert check() == []


def test_plant_citation_unparsed():
    """A file that does not parse as YAML fails."""
    assert has(check("cff-version: [1.2.0\n"), "does not parse")
