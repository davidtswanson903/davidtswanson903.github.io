"""The checks make check runs. Each function returns the problems it finds; an empty list passes.

The expected values are read from the stored records here, directly, not through the build's own reading
(tools/sources.py), so a page is held to its sources and not to the code that wrote it. The description's rule
(the abstract's first sentence, cut past 160 characters) is the one shared function.
"""
from __future__ import annotations

import json
import posixpath
import re
import xml.etree.ElementTree as ET
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import common
import pdfcheck
import sources

SCHOLAR_ONCE = ("citation_title", "citation_publication_date", "citation_pdf_url")
SCHOLAR_DATE = re.compile(r"^\d{4}/\d{2}/\d{2}$")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


# ---------------------------------------------------------------------------------------------------------- pages
class Page(HTMLParser):
    """What the checks read from a page: its meta tags, links, scripts, title, h1 and abstract."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.metas: list[tuple[str, str]] = []
        self.links: list[tuple[str, str]] = []  # (rel, href)
        self.refs: list[tuple[str, str]] = []  # (tag, url) from href and src
        self.scripts: list[tuple[str | None, str | None, str]] = []  # (type, src, text)
        self.handlers: list[str] = []
        self.title = ""
        self.h1 = ""
        self.abstract = ""
        self.paragraphs: list[str] = []  # the abstract's paragraphs
        self.type_line = ""  # the article's <p class="meta">
        self.note = ""  # the <p class="note"> a Scholar copy's page adds
        self.related: list[tuple[str, list[str]]] = []  # each <p class="related">: its text and its links
        self._in: str | None = None
        self._script: tuple[str | None, str | None] | None = None
        self._script_text: list[str] = []
        self._abstract_depth = 0
        self.feed(text)
        self.close()
        self.abstract = re.sub(r"\s+", " ", self.abstract).strip()
        self.paragraphs = [re.sub(r"\s+", " ", t).strip() for t in self.paragraphs]
        self.related = [(re.sub(r"\s+", " ", t).strip(), links) for t, links in self.related]
        self.note = re.sub(r"\s+", " ", self.note).strip()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        self.handlers += [k for k in a if k.startswith("on")]
        if tag == "meta" and ("name" in a or "property" in a):
            self.metas.append((a.get("name") or a.get("property"), a.get("content", "")))
        if tag == "link":
            self.links.append((a.get("rel", ""), a.get("href", "")))
        for attr in ("href", "src"):
            if attr in a:
                self.refs.append((tag, a[attr]))
        if tag == "script":
            self._script, self._script_text = (a.get("type"), a.get("src")), []
        if tag in ("title", "h1"):
            self._in = tag
        if tag == "p" and a.get("class") == "meta" and not self.type_line:
            self._in = "type_line"
        if tag == "p" and a.get("class") == "related":
            self._in = "related"
            self.related.append(("", []))
        if tag == "p" and a.get("class") == "note":
            self._in = "note"
        if tag == "a" and self._in == "related":
            self.related[-1][1].append(a.get("href", ""))
        if self._abstract_depth:
            if tag not in VOID:
                self._abstract_depth += 1
            if tag == "p":
                self.paragraphs.append("")
        elif a.get("id") == "abstract" and tag not in VOID:
            self._abstract_depth = 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script is not None:
            self.scripts.append((*self._script, "".join(self._script_text)))
            self._script = None
        if tag == self._in or (tag == "p" and self._in in ("type_line", "related", "note")):
            self._in = None
        if self._abstract_depth and tag not in VOID:
            self._abstract_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._script is not None:
            self._script_text.append(data)
        if self._in == "title":
            self.title += data
        elif self._in == "h1":
            self.h1 += data
        elif self._in == "type_line":
            self.type_line += data
        elif self._in == "related":
            self.related[-1] = (self.related[-1][0] + data, self.related[-1][1])
        elif self._in == "note":
            self.note += data
        if self._abstract_depth:
            self.abstract += data
            if self.paragraphs:
                self.paragraphs[-1] += data

    def values(self, key: str) -> list[str]:
        return [v for k, v in self.metas if k == key]


def plain(html_text: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html_text))).strip()


def record_abstract_text(stored: common.Stored) -> str:
    return plain(sources.record_abstract(common.load_json(stored.paper_rdm)))


def printed_abstract(entry: dict, stored: common.Stored) -> list[str]:
    """The abstract's paragraphs as page 1 of the deposited PDF prints them, read here apart from the build: page 1's
    lines joined with a space, from the first paragraph's first words to the last words papers.yaml names, cut where
    each later paragraph's first words begin, ligatures unfolded."""
    spec = entry["abstract"]
    firsts, last = spec["paragraphs"], spec["last"]
    flat = " ".join(pdfcheck.text(stored.pdf, 1, 1).splitlines())
    flat = re.sub(r"\s+", " ", flat).strip().translate(pdfcheck.LIGATURES)
    if flat.count(firsts[0]) != 1:
        raise ValueError(f"the abstract's first words {firsts[0]!r} are on page 1 {flat.count(firsts[0])} times")
    start = flat.index(firsts[0])
    end = flat.find(last, start)
    if end < 0:
        raise ValueError(f"the abstract's last words {last!r} are not on page 1 after its first")
    span = flat[start:end + len(last)]
    cuts = [0]
    for first in firsts[1:]:
        if span.count(first) != 1 or span.index(first) <= cuts[-1]:
            raise ValueError(f"the abstract's paragraph {first!r} is not in it once, in order")
        cuts.append(span.index(first))
    return [span[a:b].strip() for a, b in zip(cuts, cuts[1:] + [len(span)])]


def paper_licence(entry: dict, stored: common.Stored) -> dict:
    """The paper's licence as a record states it (InvenioRDM rights): its record's, or, where papers.yaml gives a
    paper_licence, that of the stored records carrying that id, which must agree."""
    if not entry.get("paper_licence"):
        return common.load_json(stored.paper_rdm)["metadata"]["rights"][0]
    carriers = [r for path in sorted(stored.folder.parent.glob("*/*.rdm.json"))
                for r in common.load_json(path)["metadata"]["rights"] if r["id"] == entry["paper_licence"]]
    if not carriers:
        raise ValueError(f"no stored record carries the licence {entry['paper_licence']}")
    if any((r["title"], r["props"]["url"]) != (carriers[0]["title"], carriers[0]["props"]["url"]) for r in carriers):
        raise ValueError(f"the stored records disagree on the licence {entry['paper_licence']}")
    return carriers[0]


def is_deposit(stored: common.Stored) -> bool:
    """The paper record is a deposit the paper is published inside, not a publication."""
    return common.load_json(stored.paper_rdm)["metadata"]["resource_type"]["id"] in sources.DEPOSIT_KINDS


def abstract_text(entry: dict, stored: common.Stored) -> str:
    """The abstract a page must carry, as one text: the record's, or page 1's of the deposited PDF."""
    if entry["abstract"]["from"] == "pdf":
        return " ".join(printed_abstract(entry, stored))
    return record_abstract_text(stored)


def owner_display(settings: dict, records: Path) -> str:
    """The display name of the one creator every paper's record shares, by ORCID iD."""
    shared: dict[str, str] | None = None
    for entry in settings["papers"]:
        rdm = common.load_json(common.Stored.of(entry, records).paper_rdm)
        people = {}
        for c in rdm["metadata"]["creators"]:
            p = c["person_or_org"]
            for i in p.get("identifiers", []):
                if i["scheme"] == "orcid":
                    people[i["identifier"]] = f"{p['given_name']} {p['family_name']}"
        shared = people if shared is None else {k: v for k, v in people.items() if k in shared}
    if not shared or len(shared) != 1:
        raise ValueError("the papers do not share exactly one creator with an ORCID iD")
    return next(iter(shared.values()))


def expected_tags(entry: dict, stored: common.Stored, base: str, owner: str) -> dict[str, list[str]]:
    """Every meta tag a paper's page carries, with the value its source gives, in order."""
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    md = record["metadata"]
    url = f"{base}papers/{entry['name']}/"
    title, date = md["title"], md["publication_date"]
    names = [c["name"] for c in md["creators"]]
    orcids = [f"https://orcid.org/{c['orcid']}" for c in md["creators"] if c.get("orcid")]
    description = sources.description(abstract_text(entry, stored))
    return {
        "description": [description],
        "citation_title": [title],
        "citation_author": names,
        "citation_publication_date": [date.replace("-", "/")],
        "citation_pdf_url": [f"{url}{entry['name']}.pdf"],
        "citation_doi": [record["doi"]],
        "citation_abstract_html_url": [url],
        "citation_language": [sources.LANGUAGES[md["language"]]],
        "citation_keywords": ["; ".join(md["keywords"])],
        "DC.title": [title],
        "DC.creator": names,
        "DC.date": [date],
        "DC.identifier": [record["doi_url"]],
        "DC.rights": [paper_licence(entry, stored)["props"]["url"]],
        "og:type": ["article"],
        "og:title": [title],
        "og:description": [description],
        "og:url": [url],
        "og:site_name": [owner],
        "article:published_time": [date],
        "article:author": orcids,
    }


def jsonld_problems(page: Page, entry: dict, stored: common.Stored, base: str) -> list[str]:
    """The JSON-LD parses, is a schema.org ScholarlyArticle with the properties named in the plan, and each
    equals its source."""
    blocks = [t for kind, src, t in page.scripts if kind == "application/ld+json"]
    if len(blocks) != 1:
        return [f"{len(blocks)} JSON-LD blocks, not one"]
    try:
        ld = json.loads(blocks[0])
    except json.JSONDecodeError as e:
        return [f"the JSON-LD does not parse: {e}"]
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    md = record["metadata"]
    url = f"{base}papers/{entry['name']}/"
    people = [c["person_or_org"] for c in rdm["metadata"]["creators"]]
    want = {
        "@context": "https://schema.org",
        "@type": "ScholarlyArticle",
        "url": url,
        "name": md["title"],
        "headline": md["title"],
        "datePublished": md["publication_date"],
        "sameAs": record["links"]["self_html"],
        "license": paper_licence(entry, stored)["props"]["url"],
        "keywords": md["keywords"],
        "inLanguage": sources.LANGUAGES[md["language"]],
    }
    out = [f"JSON-LD {k} is {ld.get(k)!r}, not {v!r}" for k, v in want.items() if ld.get(k) != v]
    if re.sub(r"\s+", " ", str(ld.get("abstract"))) != abstract_text(entry, stored):
        out.append("JSON-LD abstract is not the abstract")
    identifier = ld.get("identifier") or {}
    if identifier.get("value") != record["doi"] or identifier.get("propertyID") != "DOI":
        out.append(f"JSON-LD identifier {identifier!r} is not the DOI {record['doi']}")
    authors = ld.get("author") or []
    if len(authors) != len(people):
        out.append(f"JSON-LD has {len(authors)} authors, not {len(people)}")
    for got, p in zip(authors, people):
        orcid = next((f"https://orcid.org/{i['identifier']}" for i in p.get("identifiers", [])
                      if i["scheme"] == "orcid"), None)
        if got.get("@type") != "Person" or got.get("name") != f"{p['given_name']} {p['family_name']}":
            out.append(f"JSON-LD author {got!r} is not the Person {p['name']}")
        if got.get("identifier") != orcid:
            out.append(f"JSON-LD author's identifier {got.get('identifier')!r} is not the ORCID iD {orcid}")
    encoding = ld.get("encoding") or {}
    if encoding.get("contentUrl") != f"{url}{entry['name']}.pdf":
        out.append(f"JSON-LD encoding {encoding!r} is not the PDF")
    if is_deposit(stored):
        repo, repo_rdm = record, rdm
    elif entry.get("repository_record"):
        repo, repo_rdm = common.load_json(stored.repository), common.load_json(stored.repository_rdm)
    else:
        if "isBasedOn" in ld:
            out.append("JSON-LD has isBasedOn, but the paper has no repository record")
        return out
    based = ld.get("isBasedOn") or {}
    want_repo = {"@type": "SoftwareSourceCode", "name": repo["metadata"]["title"], "identifier": repo["doi_url"],
                 "license": repo_rdm["metadata"]["rights"][0]["props"]["url"],
                 "version": repo["metadata"].get("version")}
    if entry.get("github"):
        want_repo["codeRepository"] = common.load_json(stored.release)["repository"]
    out += [f"JSON-LD isBasedOn {k} is {based.get(k)!r}, not {v!r}" for k, v in want_repo.items()
            if based.get(k) != v]
    return out


def noindex(page: Page) -> list[str]:
    return [f"meta {k} says {v}" for k, v in page.metas
            if k.lower() in ("robots", "googlebot") and re.search(r"\b(noindex|none)\b", v.lower())]


def page_problems(site: Path, entry: dict, stored: common.Stored, base: str, owner: str) -> list[str]:
    """A paper's page: every tag present, once where Scholar wants once, and equal to its source; the date in
    Scholar's form; the PDF's address absolute and beside the page; the abstract equal to the record's; the JSON-LD;
    no noindex."""
    path = site / "papers" / entry["name"] / "index.html"
    if not path.is_file():
        return [f"no page {path.relative_to(site)}"]
    page = Page(path.read_text(encoding="utf-8"))
    out = []
    for key, want in expected_tags(entry, stored, base, owner).items():
        got = page.values(key)
        if not got:
            out.append(f"missing {key}")
        elif got != want:
            out.append(f"{key} is {got!r}, not {want!r}")
    for key in SCHOLAR_ONCE:
        if len(page.values(key)) > 1:
            out.append(f"{key} appears {len(page.values(key))} times, not once")
    for date in page.values("citation_publication_date"):
        if not SCHOLAR_DATE.match(date):
            out.append(f"citation_publication_date {date!r} is not in Scholar's form YYYY/MM/DD")
    url = f"{base}papers/{entry['name']}/"
    for pdf_url in page.values("citation_pdf_url"):
        parts, home = urlsplit(pdf_url), urlsplit(url)
        if parts.scheme != "https" or parts.netloc != home.netloc:
            out.append(f"citation_pdf_url {pdf_url} is not absolute on the site")
        elif posixpath.dirname(parts.path) + "/" != home.path:
            out.append(f"citation_pdf_url {pdf_url} is not in the page's own directory {home.path}")
        elif not (site / parts.path.lstrip("/")).is_file():
            out.append(f"citation_pdf_url {pdf_url} names no file")
    canonical = [href for rel, href in page.links if rel == "canonical"]
    if canonical != [url]:
        out.append(f"canonical {canonical!r}, not [{url!r}]")
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    if page.title.strip() != record["metadata"]["title"] or page.h1.strip() != record["metadata"]["title"]:
        out.append("the page's title or heading is not the record's title")
    kind = rdm["metadata"]["resource_type"]
    kind = sources.DEPOSIT_KINDS.get(kind["id"], kind["title"]["en"])
    if page.type_line.strip() != f"{kind}, published {record['metadata']['publication_date']}":
        out.append(f"the page's type line {page.type_line.strip()!r} is not '{kind}, published ...'")
    if entry["abstract"]["from"] == "pdf":
        if page.paragraphs != printed_abstract(entry, stored):
            out.append("the page's abstract is not the PDF's abstract, paragraph for paragraph")
    elif page.abstract != record_abstract_text(stored):
        out.append("the page's abstract is not the record's abstract")
    out += jsonld_problems(page, entry, stored, base)
    out += related_problems(page, entry, stored)
    out += note_problems(page, entry, stored)
    out += noindex(page)
    return out


def note_problems(page: Page, entry: dict, stored: common.Stored) -> list[str]:
    """On the scholar-copy route, the page's note says what the copy changes, as the two PDFs measure it: only its
    title's size, and the References heading where the copy adds one (heading_added); off it, there is no note."""
    if entry["route"] != "scholar-copy":
        return [f"the page has a note {page.note!r}, but its PDF is the deposited one"] if page.note else []
    heading = heading_added(stored.pdf, stored.copy)
    said = "as deposited, with only its title set larger" in page.note
    if not said or ("References heading" in page.note) != heading:
        return [f"the page's note {page.note!r} does not say what the copy changes: only its title's size"
                + (" and the References heading it adds" if heading else "")]
    return []


def related_problems(page: Page, entry: dict, stored: common.Stored) -> list[str]:
    """The page shows each relation of its record (Zenodo's default JSON) to another paper of the site, by that
    paper's DOI or concept DOI, in the record's order: the relation's words, the paper's title linking its page, and
    the DOI as the record names it. A relation to a paper of the site that no page shows is a problem."""
    papers = {}
    for path in sorted(stored.folder.parent.glob("*/paper.json")):
        other = common.load_json(path)
        for doi in (other["doi"], other["conceptdoi"]):
            papers[doi.lower()] = (path.parent.name, other["metadata"]["title"])
    want, out = [], []
    for r in common.load_json(stored.paper)["metadata"].get("related_identifiers", []):
        other = papers.get(r["identifier"].lower()) if r["scheme"] == "doi" else None
        if other is None or other[0] == entry["name"]:
            continue
        label = sources.RELATIONS.get(r["relation"].lower())
        if label is None:
            out.append(f"the record relates {other[0]} as {r['relation']}, which no page shows")
            continue
        want.append((f"{label} {other[1]} · DOI {r['identifier']}",
                     [f"/papers/{other[0]}/", f"https://doi.org/{r['identifier']}"]))
    if page.related != want:
        out.append(f"the page's related works {page.related!r} are not the record's {want!r}")
    return out


# -------------------------------------------------------------------------------------------- sources and PDF
def tex_abstract(tex: str) -> str:
    """The abstract environment's text, its TeX markup turned into the characters it sets; markup not understood
    stops the check rather than pass unread."""
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S)
    if not m:
        raise ValueError("no abstract environment")
    s = m.group(1)
    s = re.sub(r"\\(?:emph|textit|textbf)\{([^{}]*)\}", r"\1", s)
    for old, new in (("---", "\u2014"), ("--", "\u2013"), ("``", "\u201c"), ("''", "\u201d"), ("~", " "),
                     ("\\&", "&"), ("\\%", "%"), ("\\$", "$"), ("\\#", "#"), ("\\_", "_")):
        s = s.replace(old, new)
    if re.search(r"\\[A-Za-z@]|[{}]", s):
        raise ValueError(f"TeX markup not understood in the abstract: {re.findall(r'.{0,20}[{}].{0,20}', s)[:3]}")
    return re.sub(r"\s+", " ", s).strip()


def source_problems(entry: dict, stored: common.Stored) -> list[str]:
    """The stored records and source are the ones papers.yaml names, tied to each other and to their sources."""
    out = []
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    if record["doi"] != entry["record"] or rdm["pids"]["doi"]["identifier"] != entry["record"]:
        out.append(f"the stored paper record is not {entry['record']}")
    if entry.get("repository_record"):
        out += _repository_problems(entry, stored, rdm)
    pdf = stored.pdf.read_bytes()
    if entry.get("member"):
        out += _member_problems(entry, stored, record)
    elif common.md5(pdf) != common.record_md5(record, entry["file"]):
        out.append(f"the stored PDF's md5 {common.md5(pdf)} is not the record's")
    if entry.get("copy_zip"):
        out += _copy_zip_problems(entry, stored, record)
    if entry.get("github"):
        out += _release_problems(entry, stored)
    elif stored.release.exists():
        out.append("release.json is stored, but papers.yaml gives no public repository")
    if entry.get("paper_licence"):
        out += _paper_licence_problems(entry, stored, rdm)
    return out


def _member_problems(entry: dict, stored: common.Stored, record: dict) -> list[str]:
    """The stored PDF is the zip member member.json describes, and member.json names the record's zip, its md5 and
    a member whose path ends as papers.yaml says."""
    out = []
    ids, pdf = common.load_json(stored.member_ids), stored.pdf.read_bytes()
    if ids["zip"] != entry["file"] or ids["zip_md5"] != common.record_md5(record, entry["file"]):
        out.append(f"member.json's zip {ids['zip']} ({ids['zip_md5']}) is not the record's {entry['file']}")
    if not common.member_matches(ids["member"], entry["member"]):
        out.append(f"member.json's member {ids['member']} does not end with {entry['member']}")
    got = {"size": len(pdf), "crc32": common.crc32(pdf), "md5": common.md5(pdf)}
    out += [f"the stored PDF's {k} {v} is not member.json's {ids[k]}" for k, v in got.items() if ids[k] != v]
    return out


def _copy_zip_problems(entry: dict, stored: common.Stored, record: dict) -> list[str]:
    """A Scholar copy built from the repository record's zip (copy_zip): the paper is on the scholar-copy route, has
    no member of its own and has a repository record; member.json names that record's zip and its md5, and the one
    member whose bytes are the deposited PDF's: its md5 is the paper record's file's, and its size, CRC-32 and md5
    the stored PDF's."""
    out = []
    if entry["route"] != "scholar-copy" or entry.get("member") or not entry.get("repository_record"):
        return [f"{entry['name']}: copy_zip names a Scholar copy's source, for a paper on the scholar-copy route whose "
                "record deposits the PDF alone and which has a repository record"]
    repo = common.load_json(stored.repository)
    ids, pdf = common.load_json(stored.member_ids), stored.pdf.read_bytes()
    if ids["zip"] != entry["copy_zip"] or ids["zip_md5"] != common.record_md5(repo, entry["copy_zip"]):
        out.append(f"member.json's zip {ids['zip']} ({ids['zip_md5']}) is not the repository record's "
                   f"{entry['copy_zip']}")
    if ids["md5"] != common.record_md5(record, entry["file"]):
        out.append(f"member.json's member {ids['member']} (md5 {ids['md5']}) is not the paper record's "
                   f"{entry['file']}")
    got = {"size": len(pdf), "crc32": common.crc32(pdf), "md5": common.md5(pdf)}
    out += [f"the stored PDF's {k} {v} is not member.json's {ids[k]}" for k, v in got.items() if ids[k] != v]
    return out


def _paper_licence_problems(entry: dict, stored: common.Stored, rdm: dict) -> list[str]:
    """A paper whose licence is not its deposit's: a sentence of the record's notes names the paper and the licence,
    the licence written as its id in capitals with spaces for hyphens (cc-by-4.0, CC BY 4.0)."""
    notes = " ".join(plain(d["description"]) for d in rdm["metadata"].get("additional_descriptions", [])
                     if d["type"]["id"] == "notes")
    named = entry["paper_licence"].upper().replace("-", " ")
    sentences = re.split(r"(?<=\.)\s+", notes)
    if not any(re.search(r"\bpaper\b", t, re.I) and re.search(rf"\b{re.escape(named)}\b", t) for t in sentences):
        return [f"no sentence of the record's notes names the paper and {named}"]
    return []


def _repository_problems(entry: dict, stored: common.Stored, rdm: dict) -> list[str]:
    """The stored repository record is the one papers.yaml names, and it and the paper record name each other."""
    out = []
    repo, repo_rdm = common.load_json(stored.repository), common.load_json(stored.repository_rdm)
    if repo["doi"] != entry["repository_record"] or repo_rdm["pids"]["doi"]["identifier"] != entry["repository_record"]:
        out.append(f"the stored repository record is not {entry['repository_record']}")
    pairs = {(r["identifier"], r["relation_type"]["id"]) for r in rdm["metadata"]["related_identifiers"]}
    if (entry["repository_record"], "issupplementedby") not in pairs:
        out.append("the paper record does not name the repository record as its supplement")
    pairs = {(r["identifier"], r["relation_type"]["id"]) for r in repo_rdm["metadata"]["related_identifiers"]}
    if (entry["record"], "issupplementto") not in pairs:
        out.append("the repository record does not name the paper record as what it supplements")
    return out


def _release_problems(entry: dict, stored: common.Stored) -> list[str]:
    """release.json names the public repository and tag papers.yaml gives, and ties the stored source to the tag."""
    out = []
    ids = common.load_json(stored.release)
    for key, want in (("repository", entry["github"]), ("tag", entry["tag"]),
                      ("file", entry["source"]["file"] if entry.get("source") else None)):
        if ids.get(key) != want:
            out.append(f"release.json's {key} {ids.get(key)} is not papers.yaml's {want}")
    if entry.get("source") and common.git_blob_id(stored.source.read_bytes()) != ids["blob"]:
        out.append(f"the stored {entry['source']['file']} is not blob {ids['blob']} of {ids['tag']}")
    return out


def abstract_problems(entry: dict, stored: common.Stored, pdf: Path) -> list[str]:
    """The abstract is in the PDF's text word for word, allowing hyphenation and spacing. From the record, it equals
    the abstract the paper was built from, where its source is stored; from the PDF, its first and last words are on
    page 1 of the deposited PDF, its paragraphs in order."""
    out = []
    if entry["abstract"]["from"] == "pdf":
        try:
            printed = " ".join(printed_abstract(entry, stored))
        except ValueError as e:
            return [str(e)]
        if pdfcheck.squeeze(printed) not in pdfcheck.squeeze(pdfcheck.text(pdf, 1, 2)):
            out.append("the abstract is not in the PDF's first pages, word for word")
        return out
    if entry["abstract"]["from"] != "record":
        return [f"the abstract from {entry['abstract']['from']} is not one the check reads"]
    record = record_abstract_text(stored)
    source = entry.get("source")
    if source:
        if source["abstract"] != "latex-abstract":
            return [f"the abstract's marking {source['abstract']} is not one the check reads"]
        tex = tex_abstract(stored.source.read_text(encoding="utf-8"))
        if pdfcheck.normalize(record) != pdfcheck.normalize(tex):
            out.append(f"the record's abstract is not {source['file']}'s at {entry['tag']}")
    if pdfcheck.squeeze(record) not in pdfcheck.squeeze(pdfcheck.text(pdf, 1, 2)):
        out.append("the abstract is not in the PDF's first pages, word for word")
    return out


def pdf_problems(site: Path, entry: dict, stored: common.Stored) -> tuple[list[str], pdfcheck.Profile]:
    """The site's PDF: the deposited bytes (md5 equal to the record's), or on the copy route the stored copy (held
    to the deposited PDF by copy_problems); and Scholar's rules for the file."""
    pdf = site / "papers" / entry["name"] / f"{entry['name']}.pdf"
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    out = []
    if entry["route"] == "deposited" and common.md5(pdf.read_bytes()) != common.record_md5(record, entry["file"]):
        out.append(f"the PDF's md5 {common.md5(pdf.read_bytes())} is not the record's")
    if entry["route"] == "scholar-copy" and pdf.read_bytes() != stored.copy.read_bytes():
        out.append("the PDF is not the Scholar copy stored in records/")
    authors = [f"{c['person_or_org']['given_name']} {c['person_or_org']['family_name']}"
               for c in rdm["metadata"]["creators"]]
    profile = pdfcheck.profile(pdf, record["metadata"]["title"])
    out += pdfcheck.problems(profile, title=record["metadata"]["title"], authors=authors, route=entry["route"],
                             recorded_ratio=entry.get("title_ratio"))
    return out, profile


# ----------------------------------------------------------------------------------------------------- the site
def pages(site: Path) -> list[Path]:
    """The site's HTML pages, the 404 page and a verification file excepted."""
    return sorted(p for p in site.rglob("*.html")
                  if p.name != "404.html" and not (p.parent == site and p.name.startswith("google")))


def page_url(site: Path, path: Path, base: str) -> str:
    rel = path.relative_to(site).as_posix()
    return base + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)


def own_sites(settings: dict) -> list[dict]:
    """papers.yaml's papers whose page lives on a site of their own, in name order."""
    return sorted(settings.get("own_sites") or [], key=lambda e: e["name"])


def elsewhere(settings: dict) -> tuple[str, ...]:
    """The addresses under this site's base that are not this site's: each paper's own site."""
    return tuple(e["site"] for e in own_sites(settings))


def _target(site: Path, page: Path, url: str, base: str, others: tuple[str, ...] = ()) -> Path | None:
    """The file a link names, or None for a link off the site, a paper's own site (`others`) included."""
    url = url.split("#")[0].split("?")[0]
    if others and url.startswith(others):
        return None
    if url.startswith(base):
        path = "/" + url[len(base):]
    elif url.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
        return None
    elif url.startswith("/"):
        path = url
    else:
        path = posixpath.join("/" + page.parent.relative_to(site).as_posix(), url)
    path = posixpath.normpath(path) + ("/" if path.endswith("/") else "")
    target = site / path.lstrip("/")
    if path.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target


def link_problems(site: Path, base: str, others: tuple[str, ...] = ()) -> list[str]:
    """Every link within the site names a file that exists: href and src, and the meta tags' addresses on it. A
    link to a paper's own site (`others`, the sites under the base that are not this one) leaves the site."""
    out = []
    for path in sorted(site.rglob("*.html")):
        page = Page(path.read_text(encoding="utf-8"))
        urls = [u for _, u in page.refs] + [v for _, v in page.metas if v.startswith(base)]
        for url in urls:
            target = _target(site, path, url, base, others)
            if target is not None and not target.is_file():
                out.append(f"{path.relative_to(site).as_posix()}: {url} names no file")
    return out


def sitemap_problems(site: Path, base: str, dates: dict[str, str]) -> list[str]:
    """The sitemap lists every page and nothing else; a lastmod is only ever a paper's publication date or a
    repository's ref date (`dates`, by page address)."""
    path = site / "sitemap.xml"
    if not path.is_file():
        return ["no sitemap.xml"]
    root = ET.fromstring(path.read_bytes())
    listed = {}
    for url in root.findall(f"{SITEMAP_NS}url"):
        loc = url.findtext(f"{SITEMAP_NS}loc")
        listed[loc] = url.findtext(f"{SITEMAP_NS}lastmod")
    want = {page_url(site, p, base) for p in pages(site)}
    out = [f"{u} is not in the sitemap" for u in sorted(want - listed.keys())]
    out += [f"the sitemap lists {u}, which is not a page" for u in sorted(listed.keys() - want)]
    for loc, lastmod in sorted(listed.items()):
        if lastmod is not None and dates.get(loc) != lastmod:
            out.append(f"the sitemap's lastmod {lastmod} for {loc} is not its record's date")
    return out


def robots_problems(site: Path, base: str, own: tuple[str, ...] | list[str] = ()) -> list[str]:
    """robots.txt lets Googlebot reach every page and names the sitemap: this site's, then each paper's own site's
    (`own`, in name order), and no other."""
    path = site / "robots.txt"
    if not path.is_file():
        return ["no robots.txt"]
    out, agents, in_rules, applies = [], [], False, False
    sitemaps = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#")[0].strip()
        if ":" not in line:
            continue
        key, value = (s.strip() for s in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
            applies = any(a in ("*", "googlebot") for a in agents)
        elif key in ("allow", "disallow"):
            in_rules = True
            if key == "disallow" and value and applies:
                for url in [base] + [page_url(site, p, base) for p in pages(site)]:
                    if ("/" + url[len(base):]).startswith(value):
                        out.append(f"robots.txt disallows {value} for {', '.join(agents)}, which blocks {url}")
                        break
        elif key == "sitemap":
            sitemaps.append(value)
    want = [f"{base}sitemap.xml", *own]
    named = [f"robots.txt does not name {url}" for url in want if url not in sitemaps]
    named += [f"robots.txt names {url}, the sitemap of neither this site nor a paper's own site" for url in sitemaps
              if url not in want]
    if not named and sitemaps != want:
        named.append(f"robots.txt names the sitemaps {sitemaps}, not {want} in that order")
    return out + named


def own_sitemaps(settings: dict) -> list[str]:
    """Each paper's own site's sitemap, by address, in name order."""
    return [e["site"] + e["sitemap"] for e in own_sites(settings)]


def script_problems(site: Path) -> list[str]:
    """No script runs: the one script element a page may hold is its JSON-LD, with no src; no event handler; the
    stylesheet and every image or frame from the site itself; the stylesheet loads nothing."""
    out = []
    for path in sorted(site.rglob("*.html")):
        name = path.relative_to(site).as_posix()
        page = Page(path.read_text(encoding="utf-8"))
        for kind, src, _ in page.scripts:
            if kind != "application/ld+json" or src:
                out.append(f"{name}: a script element of type {kind!r}{' with src ' + src if src else ''}")
        out += [f"{name}: an event handler {h}" for h in page.handlers]
        for tag, url in page.refs:
            if tag in ("link", "img", "iframe", "source", "embed", "script") and \
                    re.match(r"^([a-z][a-z0-9+.-]*:|//)", url, re.I):
                rel = next((r for r, h in page.links if h == url), "")
                if tag != "link" or rel in ("stylesheet", "icon", "preload", "prefetch", "modulepreload"):
                    out.append(f"{name}: {tag} loads {url} from off the site")
    for css in sorted(site.rglob("*.css")):
        text = css.read_text(encoding="utf-8")
        if re.search(r"@import|url\(", text):
            out.append(f"{css.relative_to(site).as_posix()}: loads another file")
    return out


def _listed(default: Path, rdm: Path, href: str) -> tuple[str, str, str, str]:
    """A publications entry as its stored record gives it: (date, title, the page's link, the type)."""
    md, kind = common.load_json(default)["metadata"], common.load_json(rdm)["metadata"]["resource_type"]
    return md["publication_date"], md["title"], href, sources.DEPOSIT_KINDS.get(kind["id"], kind["title"]["en"])


def home_problems(site: Path, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """The publications page lists every paper, newest first by the record's publication date, then by the
    record's title: a paper of the site linking its page here, a paper on its own site linking its page there by
    its address; each entry the record's title, then its type and its date. No other link of the page leads to a
    paper's page."""
    text = (site / "index.html").read_text(encoding="utf-8")
    entries = [_listed(common.Stored.of(e, records).paper, common.Stored.of(e, records).paper_rdm,
                       f"/papers/{e['name']}/") for e in settings["papers"]]
    for e in own_sites(settings):
        stored = common.StoredOwnSite.of(e["name"], records)
        entries.append(_listed(stored.paper, stored.paper_rdm, e["site"] + e["page"]))
    want = [(href, title, f"{kind}, {date}") for date, title, href, kind in
            sorted(sorted(entries, key=lambda p: p[1]), key=lambda p: p[0], reverse=True)]
    section = text.split("<h2>Publications</h2>", 1)[1].split("</ul>", 1)[0] if "<h2>Publications</h2>" in text else ""
    got = [(unescape(h), unescape(t), unescape(m)) for h, t, m in
           re.findall(r'<li><a href="([^"]*)">([^<]*)</a><br><span class="meta">([^<]*)</span></li>', section)]
    pages = tuple(e["site"] + e["page"] for e in own_sites(settings))
    linked = [u for tag, u in Page(text).refs if tag == "a" and (u.startswith("/papers/") or u in pages)]
    out = []
    if got != want:
        out.append(f"the publications page lists {got}, not {want}")
    if linked != [h for h, _, _ in want]:
        out.append(f"the publications page links {linked}, not {[h for h, _, _ in want]}")
    return out


# ----------------------------------------------------------------------------------- a paper on its own site
def own_site_record_problems(entry: dict, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """A paper on its own site: its site is its repository's under this site's base, <base><name>/; its stored
    record is the DOI papers.yaml names, in both JSONs; the stored page's one canonical link is the page's address,
    its one citation_doi the record's DOI and its one citation_title the record's title, case-folded; the stored
    sitemap lists the page."""
    stored = common.StoredOwnSite.of(entry["name"], records)
    base, name = settings["site"]["base"], entry["name"]
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    url = entry["site"] + entry["page"]
    out = []
    if entry["site"] != f"{base}{name}/":
        out.append(f"{name}: its site {entry['site']} is not {base}{name}/")
    if record["doi"] != entry["record"] or rdm["pids"]["doi"]["identifier"] != entry["record"]:
        out.append(f"{name}: the stored record is not {entry['record']}")
    page = Page(stored.page.read_bytes().decode("utf-8"))
    canonical = [href for rel, href in page.links if rel == "canonical"]
    if canonical != [url]:
        out.append(f"{name}: the stored page's canonical link is {canonical}, not [{url}]")
    if page.values("citation_doi") != [record["doi"]]:
        out.append(f"{name}: the stored page's citation_doi is {page.values('citation_doi')}, not [{record['doi']}]")
    if [t.casefold() for t in page.values("citation_title")] != [record["metadata"]["title"].casefold()]:
        out.append(f"{name}: the stored page's citation_title {page.values('citation_title')} is not the record's "
                   "title")
    try:
        root = ET.fromstring(stored.sitemap.read_bytes())
    except ET.ParseError as e:
        return out + [f"{name}: the stored sitemap does not parse: {e}"]
    if url not in [(u.findtext(f"{SITEMAP_NS}loc") or "").strip() for u in root.findall(f"{SITEMAP_NS}url")]:
        out.append(f"{name}: the stored sitemap does not list {url}")
    return out


def own_site_page_problems(site: Path, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """This site makes nothing of a paper on its own site: no papers/<name>/ (no page, no PDF), no PDF of its name
    anywhere, nothing at the path its own site is served from, and no citation or Dublin Core tag of any page naming
    its DOI or its title."""
    out = []
    for entry in own_sites(settings):
        name = entry["name"]
        record = common.load_json(common.StoredOwnSite.of(name, records).paper)
        if (site / "papers" / name).exists():
            out.append(f"papers/{name}/ exists, but {name} is a paper on its own site")
        out += [f"{p.relative_to(site).as_posix()} is a PDF of {name}, a paper on its own site"
                for p in sorted(site.rglob(f"{name}.pdf"))]
        served = urlsplit(entry["site"]).path.strip("/")
        if served and (site / served).exists():
            out.append(f"{served}/ exists in this site, where {name}'s own site is served")
        named = {record["doi"].casefold(), record["doi_url"].casefold(), record["metadata"]["title"].casefold()}
        for path in sorted(site.rglob("*.html")):
            for key, value in Page(path.read_text(encoding="utf-8")).metas:
                if key.startswith(("citation_", "DC.")) and value.casefold() in named:
                    out.append(f"{path.relative_to(site).as_posix()}: a {key} tag names {name}, a paper on its "
                               "own site")
    return out


def noindex_problems(site: Path) -> list[str]:
    return [f"{p.relative_to(site).as_posix()}: {m}" for p in sorted(site.rglob("*.html"))
            for m in noindex(Page(p.read_text(encoding="utf-8")))]


def tree_differences(a: Path, b: Path) -> list[str]:
    """Every file one tree has and the other lacks, and every file whose bytes differ."""
    files_a = {p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file()}
    files_b = {p.relative_to(b).as_posix() for p in b.rglob("*") if p.is_file()}
    out = [f"only in {a.name}: {f}" for f in sorted(files_a - files_b)]
    out += [f"only in {b.name}: {f}" for f in sorted(files_b - files_a)]
    out += [f"differs: {f}" for f in sorted(files_a & files_b) if (a / f).read_bytes() != (b / f).read_bytes()]
    return out


# ------------------------------------------------------------------------------------------------ Scholar copies
def heading_added(deposited: Path, copy: Path) -> bool:
    """The copy adds the References heading Scholar asks for: the deposited PDF has none, and the copy one line that
    reads so."""
    return not pdfcheck.headings(deposited) and len(pdfcheck.headings(copy)) == 1


def copy_words_problems(deposited: Path, copy: Path) -> list[str]:
    """The copy's words are the deposited PDF's, in order, the title's included, furniture set aside; where the copy
    adds a References heading (`heading_added`), its heading line is set aside too, and nothing else."""
    out = []
    a, b = pdfcheck.words(deposited), pdfcheck.words(copy, without_headings=heading_added(deposited, copy))
    if a != b:
        at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        out.append(f"the copy's words are not the deposited PDF's: at word {at}, {a[at:at + 6]} against "
                   f"{b[at:at + 6]} ({len(a)} and {len(b)} words)")
    return out


def copy_source(entry: dict, stored: common.Stored) -> tuple[str, Path, str]:
    """The record a Scholar copy is built from, its stored default JSON and the key of its zip: the paper record's
    zip that holds the paper (member), or the repository record's zip (copy_zip) for a paper record that deposits
    the PDF alone."""
    if entry.get("copy_zip"):
        return entry["repository_record"], stored.repository, entry["copy_zip"]
    return entry["record"], stored.paper, entry["file"]


def copy_problems(entry: dict, stored: common.Stored, scholar: Path = common.SCHOLAR) -> list[str]:
    """A Scholar copy, offline: copy.json names the zip it was built from, with its md5, as the stored record that
    holds it gives them, and the stored member; the flag file and its sha256 are the committed flag file's, and
    where the zip carries a file of the flag file's name beside the member, that file is the flag file, by the
    sha256 copy.json records; the stored copy is the one it describes; the copy's words, and its page-1 title's,
    are the deposited PDF's. The site's PDF is held to the stored copy by pdf_problems."""
    out = []
    record = common.load_json(stored.paper)
    ids = common.load_json(stored.copy_ids)
    flag = common.flag_file(entry, scholar)
    doi, holder, key = copy_source(entry, stored)
    source = common.load_json(holder)
    if ids["zip"] != key or ids["zip_md5"] != common.record_md5(source, key):
        out.append(f"copy.json's zip {ids['zip']} ({ids['zip_md5']}) is not the record's {key}")
    if (entry.get("copy_zip") or "record" in ids) and (ids.get("record") != doi or source["doi"] != doi):
        out.append(f"copy.json's record {ids.get('record')} is not {doi}, the record that holds {key}")
    member = common.load_json(stored.member_ids)["member"]
    if ids["member"] != member:
        out.append(f"copy.json's member {ids['member']} is not member.json's")
    if ids["flag"] != common.flag_file(entry).relative_to(common.ROOT).as_posix():
        out.append(f"copy.json's flag file {ids['flag']} is not the paper's")
    flag_sha256 = common.sha256(flag.read_bytes()) if flag.is_file() else None
    if flag_sha256 != ids["flag_sha256"]:
        out.append(f"the flag file {flag.name} is not the one copy.json records (sha256 {ids['flag_sha256']})")
    if entry.get("copy_zip") or "zip_flag" in ids:
        out += _zip_flag_problems(ids, member, flag, flag_sha256)
    if common.md5(stored.copy.read_bytes()) != ids["copy_md5"]:
        out.append(f"the stored copy is not the one copy.json records (md5 {ids['copy_md5']})")
    out += copy_words_problems(stored.pdf, stored.copy)
    return out + copy_title_problems(stored.pdf, stored.copy, record["metadata"]["title"])


def _zip_flag_problems(ids: dict, member: str, flag: Path, flag_sha256: str | None) -> list[str]:
    """copy.json's zip_flag: the zip's file of the flag file's name in the member's folder, or null where the zip has
    none; where there is one, its sha256 is the committed flag file's."""
    if "zip_flag" not in ids:
        return ["copy.json does not say whether the zip carries a flag file beside the member (zip_flag)"]
    found = ids["zip_flag"]
    if found is None:
        return []
    want = f"{member.rsplit('/', 1)[0]}/{flag.name}" if "/" in member else flag.name
    if found.get("path") != want:
        return [f"copy.json's zip_flag {found.get('path')} is not {want}, the flag file's name beside the member"]
    if found.get("sha256") != flag_sha256:
        return [f"the zip's {want} is not the flag file {flag.name} (sha256 {found.get('sha256')})"]
    return []


def copy_title_problems(deposited: Path, copy: Path, title: str) -> list[str]:
    """The lines read as the title at the top of page 1 carry the same words in the copy as in the deposited PDF,
    however the larger size breaks them."""
    got = [[w for line in pdfcheck.profile(pdf, title).title_lines for w in pdfcheck.normalize(line.text).split()]
           for pdf in (deposited, copy)]
    if not got[0] or got[0] != got[1]:
        return [f"the copy's page-1 title words {got[1]} are not the deposited PDF's {got[0]}"]
    return []
