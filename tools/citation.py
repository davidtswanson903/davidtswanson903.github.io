"""The site's citation file, `CITATION.cff`, in the Citation File Format 1.2.0 (its schema,
https://github.com/citation-file-format/citation-file-format/blob/1.2.0/schema-guide.md), written by make build and
held current by make check:

- the format's version, 1.2.0, and the message the format's own examples give;
- the type software, as the site's archive record on Zenodo is;
- the title and the author, those of the site's archive record (.zenodo.json, tools/zenodo.py), the author by family
  and given names, as the papers' records give them, and the ORCID iD;
- the DOI: the site's archive on Zenodo by its concept DOI, papers.yaml's site section's concept_doi, which resolves
  to the latest version;
- the licence MIT; the repository's GitHub address and the site's address, both from the site's base;
- the keywords papers.yaml's site section gives.

No version and no release date: a release's tag gives the version, as for .zenodo.json. Zenodo's archive takes its
metadata from .zenodo.json where both files are present.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

import common
import zenodo

VERSION = "1.2.0"
MESSAGE = "If you use this software, please cite it as below."
# The format's top-level keys (schema-guide.md of 1.2.0), and those it requires.
KEYS = ("abstract", "authors", "cff-version", "commit", "contact", "date-released", "doi", "identifiers", "keywords",
        "license", "license-url", "message", "preferred-citation", "references", "repository",
        "repository-artifact", "repository-code", "title", "type", "url", "version")
REQUIRED = ("cff-version", "message", "title", "authors")
LEFT_TO_THE_TAG = ("version", "date-released", "commit")
DOI = re.compile(r"^10\.5281/zenodo\.\d+$")


def author(settings: dict, records: Path = common.RECORDS) -> dict:
    """The archive record's one creator, by family and given names as the papers' records (InvenioRDM JSON) give
    them, with the ORCID iD as an address."""
    owner = zenodo.owner(zenodo.carried(settings, records))
    for entry in settings["papers"]:
        for c in common.load_json(common.Stored.of(entry, records).paper_rdm)["metadata"]["creators"]:
            p = c["person_or_org"]
            if any(i["scheme"] == "orcid" and i["identifier"] == owner["orcid"] for i in p.get("identifiers", [])):
                return {"family-names": p["family_name"], "given-names": p["given_name"],
                        "orcid": f"https://orcid.org/{owner['orcid']}"}
    raise ValueError(f"no paper record names {owner['name']} with the ORCID iD {owner['orcid']}")


def record(settings: dict, records: Path = common.RECORDS, readme: Path = common.README) -> dict:
    site = settings["site"]
    account = common.github_account(site["base"])
    return {
        "cff-version": VERSION,
        "message": MESSAGE,
        "type": "software",
        "title": zenodo.record(settings, records, readme)["title"],
        "authors": [author(settings, records)],
        "doi": site["concept_doi"],
        "license": "MIT",
        "repository-code": f"https://github.com/{account}/{common.site_repository(site['base'])}",
        "url": site["base"],
        "keywords": list(site["keywords"]),
    }


def text(fields: dict) -> str:
    return yaml.safe_dump(fields, sort_keys=False, allow_unicode=True, default_flow_style=False, width=120)


def problems(written: str, expected: str, settings: dict, zenodo_json: dict) -> list[str]:
    """The committed CITATION.cff: what the build writes now, in the format's keys only, with its required keys, no
    version or date and no email address; its DOI the site's concept DOI, its title and author those of
    .zenodo.json."""
    out = []
    if written != expected:
        out.append("CITATION.cff is not what the build writes now")
    try:
        fields = yaml.safe_load(written)
    except yaml.YAMLError as error:
        return out + [f"CITATION.cff does not parse: {error}"]
    if not isinstance(fields, dict):
        return out + ["CITATION.cff is not a mapping"]
    unknown = sorted(set(fields) - set(KEYS))
    if unknown:
        out.append(f"CITATION.cff carries {', '.join(unknown)}, not keys of the Citation File Format {VERSION}")
    missing = [k for k in REQUIRED if k not in fields]
    if missing:
        out.append(f"CITATION.cff lacks {', '.join(missing)}, which the format requires")
    if fields.get("cff-version") != VERSION:
        out.append(f"CITATION.cff's cff-version is {fields.get('cff-version')!r}, not {VERSION}")
    left = [k for k in LEFT_TO_THE_TAG if k in fields]
    if left:
        out.append(f"CITATION.cff carries {', '.join(left)}, which a release's tag gives")
    if zenodo.EMAIL.search(written):
        out.append("CITATION.cff holds an email address")
    doi = str(fields.get("doi"))
    if doi != settings["site"]["concept_doi"] or not DOI.match(doi):
        out.append(f"CITATION.cff's doi {doi} is not the site's concept DOI {settings['site']['concept_doi']}")
    if fields.get("title") != zenodo_json.get("title"):
        out.append("CITATION.cff's title is not .zenodo.json's")
    creators = zenodo_json.get("creators") or [{}]
    people = fields.get("authors") or [{}]
    names = [f"{p.get('family-names')}, {p.get('given-names')}" for p in people]
    orcids = [str(p.get("orcid", "")).removeprefix("https://orcid.org/") for p in people]
    if names != [c.get("name") for c in creators] or orcids != [c.get("orcid") for c in creators]:
        out.append("CITATION.cff's authors are not .zenodo.json's creators")
    return out
