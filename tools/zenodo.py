"""The site's own archive record on Zenodo, `.zenodo.json`: the legacy deposit metadata Zenodo reads from a GitHub
release's tree (Zenodo's developer documentation, "Deposit metadata", and its GitHub integration's `.zenodo.json`),
written by make build from papers.yaml, the stored records and README.md, and held current by make check.

- upload type software, access open, licence MIT, in Zenodo's lower-case licence identifier;
- the title: README.md's heading and its first sentence's first clause;
- the creator: the one person every paper's record names, by ORCID iD, with that iD and no email;
- the description, in the HTML Zenodo's deposit metadata accepts: README.md's opening paragraphs and its Licences
  paragraph, which names each paper's PDF under its own licence, then the papers the site carries, newest first, then
  by title, each with its DOI;
- each of those papers' DOIs as a related identifier, the site documenting it;
- the keywords papers.yaml's site section gives.

No version and no date: Zenodo takes the version from the release's tag and dates the record itself.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import common

# Zenodo's developer documentation, "Deposit metadata": the keys a deposit's metadata takes.
DEPOSIT_KEYS = (
    "upload_type", "publication_type", "image_type", "publication_date", "title", "creators", "description",
    "access_right", "license", "embargo_date", "access_conditions", "doi", "prereserve_doi", "keywords", "notes",
    "related_identifiers", "contributors", "references", "communities", "grants", "journal_title", "journal_volume",
    "journal_issue", "journal_pages", "conference_title", "conference_acronym", "conference_dates",
    "conference_place", "conference_url", "conference_session", "conference_session_part", "imprint_publisher",
    "imprint_isbn", "imprint_place", "partof_title", "partof_pages", "thesis_supervisors", "thesis_university",
    "subjects", "version", "language", "locations", "dates", "method",
)
# The same documentation: the HTML tags a field that allows HTML (the description) accepts.
ALLOWED_TAGS = ("a", "abbr", "acronym", "b", "blockquote", "br", "code", "caption", "div", "em", "i", "li", "ol",
                "p", "pre", "span", "strike", "strong", "sub", "table", "tbody", "thead", "th", "td", "tr", "u", "ul")
# The keys this file leaves to Zenodo: the version is the release's tag, the dates Zenodo's own.
LEFT_TO_ZENODO = ("version", "publication_date", "doi", "prereserve_doi")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_INLINE = re.compile(r"`([^`]+)`|(https://[^\s)]+?)(?=[.,;:]?(?:\s|$))")


def _inline(text: str) -> str:
    """A README paragraph's inline forms as HTML: code spans as code, an address as a link to itself."""
    out, pos = [], 0
    for m in _INLINE.finditer(text):
        out.append(html.escape(text[pos:m.start()], quote=False))
        if m.group(1) is not None:
            out.append(f"<code>{html.escape(m.group(1), quote=False)}</code>")
        else:
            url = html.escape(m.group(2))
            out.append(f'<a href="{url}">{url}</a>')
        pos = m.end()
    out.append(html.escape(text[pos:], quote=False))
    return "".join(out)


def _paragraphs(block: str) -> list[str]:
    return [" ".join(p.split()) for p in block.strip().split("\n\n") if p.strip()]


def readme_parts(text: str) -> tuple[str, list[str], list[str]]:
    """README.md's heading, its opening paragraphs (before the first section) and its Licences paragraphs."""
    head, _, rest = text.partition("\n")
    if not head.startswith("# "):
        raise ValueError("README.md does not open with its heading")
    opening, _, _ = rest.partition("\n## ")
    licences = re.search(r"^## Licences\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not licences:
        raise ValueError("README.md has no Licences section")
    return head[2:].strip(), _paragraphs(opening), _paragraphs(licences.group(1))


def carried(settings: dict, records: Path = common.RECORDS) -> list[dict]:
    """The papers the site carries, its own pages' and those on a site of their own, from their stored records:
    newest first, then by title, as the publications page lists them."""
    stored = [common.Stored.of(e, records).paper for e in settings["papers"]]
    stored += [common.StoredOwnSite.of(e["name"], records).paper for e in settings.get("own_sites") or []]
    papers = [common.load_json(path) for path in stored]
    papers.sort(key=lambda r: r["metadata"]["title"])
    papers.sort(key=lambda r: r["metadata"]["publication_date"], reverse=True)
    return papers


def owner(papers: list[dict]) -> dict:
    """The one creator every paper's record names, by ORCID iD."""
    shared: dict[str, str] | None = None
    for record in papers:
        ids = {c["orcid"]: c["name"] for c in record["metadata"]["creators"] if c.get("orcid")}
        shared = ids if shared is None else {k: v for k, v in ids.items() if k in shared}
    if not shared or len(shared) != 1:
        raise ValueError(f"the papers share {len(shared or {})} creators with an ORCID iD, not one")
    (orcid, name), = shared.items()
    return {"name": name, "orcid": orcid}


def record(settings: dict, records: Path = common.RECORDS, readme: Path = common.README) -> dict:
    heading, opening, licences = readme_parts(readme.read_bytes().decode("utf-8"))
    first_clause = opening[0].split(",", 1)[0]
    papers = carried(settings, records)
    items = "".join(f"<li>{html.escape(p['metadata']['title'], quote=False)}, DOI {html.escape(p['doi'])}</li>"
                    for p in papers)
    description = "".join(f"<p>{_inline(p)}</p>" for p in opening + licences) + f"<p>Papers:</p><ul>{items}</ul>"
    return {
        "upload_type": "software",
        "title": f"{heading}: {first_clause[0].lower()}{first_clause[1:]}",
        "creators": [owner(papers)],
        "description": description,
        "access_right": "open",
        "license": "mit",
        "related_identifiers": [{"identifier": p["doi"], "relation": "documents", "scheme": "doi"} for p in papers],
        "keywords": list(settings["site"]["keywords"]),
    }


def text(fields: dict) -> str:
    return json.dumps(fields, indent=2, ensure_ascii=False) + "\n"


def problems(written: str, expected: str) -> list[str]:
    """The committed .zenodo.json: what the build writes now, in Zenodo's deposit metadata only, with no version, no
    date and no email address."""
    out = []
    if written != expected:
        out.append(".zenodo.json is not what the build writes now")
    try:
        fields = json.loads(written)
    except json.JSONDecodeError as error:
        return out + [f".zenodo.json does not parse: {error}"]
    unknown = sorted(set(fields) - set(DEPOSIT_KEYS))
    if unknown:
        out.append(f".zenodo.json carries {', '.join(unknown)}, not keys of Zenodo's deposit metadata")
    left = sorted(set(fields) & set(LEFT_TO_ZENODO))
    if left:
        out.append(f".zenodo.json carries {', '.join(left)}, which Zenodo gives")
    if EMAIL.search(written):
        out.append(".zenodo.json holds an email address")
    stray = {t.lower() for t in re.findall(r"</?([A-Za-z][A-Za-z0-9]*)", str(fields.get("description", "")))}
    stray -= set(ALLOWED_TAGS)
    if stray:
        out.append(f".zenodo.json's description holds {', '.join(sorted(stray))}, which Zenodo's does not take")
    for item in fields.get("related_identifiers") or []:
        if item.get("relation") != "documents" or item.get("scheme") != "doi":
            out.append(f".zenodo.json relates {item.get('identifier')} otherwise than as a DOI it documents")
    return out
