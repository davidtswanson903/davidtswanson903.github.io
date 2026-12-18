"""A paper as the build reads it from its stored records: every field a page carries, each from one source.

- The paper record (Zenodo's default JSON): the title, the creators' names as "Family, Given", the publication
  date, the DOI and its address, the record's address, the keywords and the language.
- The paper record (InvenioRDM JSON): the creators' given and family names and ORCID iDs, the resource type, the
  licence's title and address, and the abstract (its description of type abstract), where papers.yaml takes it from
  the record.
- The deposited PDF's page 1 (pdftotext), where papers.yaml takes the abstract from the PDF: the text between the
  first and last words papers.yaml names; and, on the scholar-copy route, whether the deposited PDF has a References
  heading, which its copy adds where it has none.
- The repository record (both JSONs), where the paper has one: its title, DOI, version and licence. A paper
  published inside a software deposit has the deposit, its own record, for its repository.
- The paper's licence: its record's, the two JSONs agreeing on its id (the legacy JSON's read as the InvenioRDM id
  it stands for, LEGACY_LICENCE_IDS), or, where papers.yaml gives a paper_licence (a deposit whose licence is not
  the paper's), the title and address of a stored record carrying that licence id.
- release.json: the GitHub address, the release tag and its commit.
- The other papers' records: the relations of the paper record (InvenioRDM JSON) whose identifier is another paper
  of the site's DOI or concept DOI, with that paper's name and title.

A paper whose page lives on a site of its own (papers.yaml's own_sites section) is read from records/own_sites/<name>/:
its record (both JSONs) gives the title, the date, the DOI and the resource type the publications page lists, and the
stored page and sitemap must tie to it (`own_site_problems`), or the build stops.

Where two serializations carry the same field, they must agree, or the build stops.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from pathlib import Path

import common
import pdfcheck

# ISO 639-3, as the records give a language, to the ISO 639-1 code pages and Scholar's citation_language use.
LANGUAGES = {"eng": "en"}
# The type line of a paper whose record is not a publication but a deposit the paper is published inside, by the
# record's resource type; any other record gives its own resource type's title.
DEPOSIT_KINDS = {"software": "Paper in a software deposit"}
# The relations a page shows between its paper and another paper of the site, by the InvenioRDM relation id, with
# the words the page gives them. A record relating another paper of the site in any other way stops the build.
RELATIONS = {"issupplementedby": "Supplemented by", "issupplementto": "Supplement to"}
DESCRIPTION_MAX = 160
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
# A path on a paper's own site, as papers.yaml gives its page (a folder, ending in /, or empty for the site's root)
# and its sitemap (a file): plain segments, none starting with a dot, so none is . or ..
SITE_PATH = re.compile(r"(?:[A-Za-z0-9_-][A-Za-z0-9._-]*/)*(?:[A-Za-z0-9_-][A-Za-z0-9._-]*)?")


@dataclass(frozen=True)
class Person:
    name: str  # "Family, Given", as the record writes it and Scholar asks for it
    given: str
    family: str
    orcid: str | None

    @property
    def display(self) -> str:
        return f"{self.given} {self.family}"

    @property
    def orcid_url(self) -> str | None:
        return f"https://orcid.org/{self.orcid}" if self.orcid else None


@dataclass(frozen=True)
class Licence:
    id: str
    title: str
    url: str


@dataclass(frozen=True)
class Repository:
    title: str
    doi: str
    doi_url: str
    record_url: str
    version: str | None
    licence: Licence
    github: str | None


@dataclass(frozen=True)
class Related:
    label: str  # the relation, in the words RELATIONS gives it
    doi: str  # the other paper's DOI or concept DOI, as the record names it
    name: str  # the other paper's name on the site
    title: str


@dataclass(frozen=True)
class Paper:
    name: str
    route: str
    title: str
    creators: tuple[Person, ...]
    date: str  # YYYY-MM-DD
    doi: str
    doi_url: str
    record_url: str
    resource_type: str
    language: str  # ISO 639-1
    keywords: tuple[str, ...]
    licence: Licence
    abstract_html: tuple[str, ...]  # one string per paragraph, inline markup kept
    abstract_text: tuple[str, ...]  # the same paragraphs as plain text
    repository: Repository | None
    related: tuple[Related, ...]
    # On the scholar-copy route: the deposited PDF has no References heading, so its copy adds one, the only change
    # but the title's size that make check lets a copy make.
    copy_adds_heading: bool = False

    @property
    def scholar_date(self) -> str:
        return self.date.replace("-", "/")

    @property
    def description(self) -> str:
        return description(" ".join(self.abstract_text))


@dataclass(frozen=True)
class OwnSitePaper:
    """A paper whose page lives on a site of its own, as this site lists it: no page, PDF or tag of it here."""

    name: str  # its public repository's, whose site it is
    title: str
    date: str  # YYYY-MM-DD
    doi: str
    resource_type: str
    url: str  # its page's address on its own site
    sitemap: str  # that site's sitemap's address


class _Abstract(HTMLParser):
    """A record's HTML description reduced to paragraphs and inline emphasis; any other markup stops the build."""

    INLINE = {"em", "strong", "i", "b", "sub", "sup", "code"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paragraphs: list[tuple[str, str]] = []
        self._html: list[str] | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "p" and self._html is None:
            self._html, self._text = [], []
        elif tag in self.INLINE and self._html is not None:
            self._html.append(f"<{tag}>")
        else:
            raise ValueError(f"the abstract's markup <{tag}> is not carried")

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self._html is not None:
            html_text = re.sub(r"\s+", " ", "".join(self._html)).strip()
            plain = re.sub(r"\s+", " ", "".join(self._text)).strip()
            if plain:
                self.paragraphs.append((html_text, plain))
            self._html = None
        elif tag in self.INLINE and self._html is not None:
            self._html.append(f"</{tag}>")
        else:
            raise ValueError(f"the abstract's markup </{tag}> is not carried")

    def handle_data(self, data: str) -> None:
        if self._html is None:
            if data.strip():
                raise ValueError("the abstract has text outside a paragraph")
            return
        self._html.append(escape(data, quote=False))
        self._text.append(data)


def abstract_paragraphs(description_html: str) -> list[tuple[str, str]]:
    parser = _Abstract()
    parser.feed(description_html)
    parser.close()
    return parser.paragraphs


def record_abstract(rdm: dict) -> str:
    """The paper record's description of type abstract (InvenioRDM JSON)."""
    found = [d["description"] for d in rdm["metadata"].get("additional_descriptions", [])
             if d["type"]["id"] == "abstract"]
    if len(found) != 1:
        raise ValueError(f"the record has {len(found)} abstracts, not one")
    return found[0]


def first_sentence(text: str) -> str:
    """Up to the first full stop, question or exclamation mark followed by a capital or the end."""
    m = re.match(r"(.+?[.?!])(?=\s+[A-Z]|\s*$)", text, re.S)
    return m.group(1) if m else text


def description(text: str) -> str:
    """The meta description: the first sentence of a paper's abstract, or of a repository's GitHub description,
    verbatim, cut at a word boundary with an ellipsis past DESCRIPTION_MAX characters."""
    sentence = first_sentence(text)
    if len(sentence) <= DESCRIPTION_MAX:
        return sentence
    cut = sentence[:DESCRIPTION_MAX - 1]
    cut = cut[:cut.rfind(" ")] if " " in cut else cut
    return cut.rstrip(" ,;:") + "…"


def _licence(rdm: dict) -> Licence:
    rights = rdm["metadata"]["rights"]
    if len(rights) != 1:
        raise ValueError(f"the record has {len(rights)} licences, not one")
    r = rights[0]
    return Licence(r["id"], r["title"]["en"], r["props"]["url"])


def licences(settings: dict, records: Path = common.RECORDS) -> dict[str, Licence]:
    """Each licence id the stored records carry (paper and repository records, InvenioRDM JSON), with its title and
    address; records that carry the same id must agree on them."""
    out: dict[str, Licence] = {}
    for entry in settings["papers"]:
        stored = common.Stored.of(entry, records)
        for path in (stored.paper_rdm, stored.repository_rdm):
            if path.exists():
                licence = _licence(common.load_json(path))
                if out.setdefault(licence.id, licence) != licence:
                    raise ValueError(f"the stored records disagree on the licence {licence.id}")
    return out


def site_dois(settings: dict, records: Path = common.RECORDS) -> dict[str, tuple[str, str]]:
    """Every DOI that names a paper of the site, its own and its concept DOI (the record's parent), lower-cased, to
    the paper's name and title; the two serializations must agree on the concept DOI."""
    out: dict[str, tuple[str, str]] = {}
    for entry in settings["papers"]:
        stored = common.Stored.of(entry, records)
        record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
        _agree("concept DOI", record["conceptdoi"], rdm["parent"]["pids"]["doi"]["identifier"])
        for doi in (record["doi"], record["conceptdoi"]):
            out[doi.lower()] = (entry["name"], record["metadata"]["title"])
    return out


def related(paper: dict, rdm: dict, dois: dict[str, tuple[str, str]]) -> tuple[Related, ...]:
    """The record's relations to other papers of the site, by DOI or concept DOI, in the record's order; a relation
    RELATIONS does not name stops the build."""
    out = []
    for r in rdm["metadata"].get("related_identifiers", []):
        other = dois.get(r["identifier"].lower()) if r["scheme"] == "doi" else None
        if other is None or other[0] == paper["name"]:
            continue
        kind = r["relation_type"]["id"]
        if kind not in RELATIONS:
            raise ValueError(f"{paper['name']}: its record relates {other[0]} as {kind}, which no page shows")
        out.append(Related(RELATIONS[kind], r["identifier"], *other))
    return tuple(out)


def _creators(record: dict, rdm: dict) -> tuple[Person, ...]:
    people = []
    for plain, full in zip(record["metadata"]["creators"], rdm["metadata"]["creators"], strict=True):
        p = full["person_or_org"]
        orcids = [i["identifier"] for i in p.get("identifiers", []) if i["scheme"] == "orcid"]
        person = Person(p["name"], p["given_name"], p["family_name"], orcids[0] if orcids else None)
        if plain["name"] != person.name or plain.get("orcid") != person.orcid:
            raise ValueError(f"the two serializations disagree on a creator: {plain} and {p}")
        if person.name != f"{person.family}, {person.given}":
            raise ValueError(f"{person.name} is not '{person.family}, {person.given}'")
        people.append(person)
    return tuple(people)


# Zenodo's legacy JSON names some licences by its own ids, not InvenioRDM's: each such id, with the InvenioRDM id
# it stands for, as one record serves both (records/constraint-theory/paper.json and paper.rdm.json). Any other id
# is read as itself.
LEGACY_LICENCE_IDS = {"mit-license": "mit"}


def legacy_licence_id(record: dict) -> str:
    """The licence of a record's legacy JSON, by the InvenioRDM id it stands for."""
    legacy = record["metadata"]["license"]["id"]
    return LEGACY_LICENCE_IDS.get(legacy, legacy)


def _agree(field: str, *values: object) -> None:
    if len(set(map(str, values))) != 1:
        raise ValueError(f"the records disagree on the {field}: {values}")


def _words(words: str) -> re.Pattern:
    """The words, any white space between them."""
    return re.compile(r"\s+".join(map(re.escape, words.split())))


def pdf_abstract(page_text: str, firsts: list[str], last: str) -> list[str]:
    """The abstract as page 1 prints it: from the first paragraph's first words to the last words, its paragraphs
    starting at their first words, each found once. Lines are joined with a space, and a line ending in a hyphen or a
    dash stops the build, since the text cannot say whether the break took a space. Ligatures are unfolded."""
    text = "\n".join(line.strip() for line in page_text.splitlines())
    found = [m.start() for m in _words(firsts[0]).finditer(text)]
    if len(found) != 1:
        raise ValueError(f"the abstract's first words '{firsts[0]}' are on page 1 {len(found)} times, not once")
    starts = found
    end = _words(last).search(text, starts[0])
    if end is None:
        raise ValueError(f"the abstract's last words '{last}' are not on page 1 after its first")
    for first in firsts[1:]:
        found = [m.start() for m in _words(first).finditer(text, starts[-1] + 1, end.start())]
        if len(found) != 1:
            raise ValueError(f"the abstract's paragraph '{first}' is in it {len(found)} times, not once")
        starts.append(found[0])
    paragraphs = []
    for start, stop in zip(starts, starts[1:] + [end.end()]):
        lines = [line for line in text[start:stop].split("\n") if line.strip()]
        for line in lines[:-1]:
            if re.search(r"[-­‐‑‒–—]$", line.rstrip()):
                raise ValueError(f"an abstract line ends in a hyphen or a dash: {line!r}")
        paragraph = re.sub(r"\s+", " ", " ".join(lines)).strip()
        paragraphs.append(paragraph.translate(pdfcheck.LIGATURES))
    return paragraphs


def load(paper: dict, stored: common.Stored, known: dict[str, Licence], dois: dict[str, tuple[str, str]]) -> Paper:
    """The paper as its page shows it; `known` is every licence the stored records carry (`licences`), and `dois`
    every DOI that names a paper of the site (`site_dois`)."""
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    _agree("paper's DOI", paper["record"], record["doi"], rdm["pids"]["doi"]["identifier"])
    _agree("title", record["metadata"]["title"], rdm["metadata"]["title"])
    _agree("date", record["metadata"]["publication_date"], rdm["metadata"]["publication_date"])
    kind = rdm["metadata"]["resource_type"]
    deposit = kind["id"] in DEPOSIT_KINDS
    if paper.get("paper_licence"):
        if paper["paper_licence"] not in known:
            raise ValueError(f"{paper['name']}: no stored record carries the licence {paper['paper_licence']}")
        licence = known[paper["paper_licence"]]
    else:
        _agree("licence", legacy_licence_id(record), _licence(rdm).id)
        licence = _licence(rdm)
    github = None
    if paper.get("github"):
        ids = common.load_json(stored.release)
        _agree("GitHub address", paper["github"], ids["repository"])
        _agree("release tag", paper["tag"], ids["tag"])
        github = ids["repository"]
    source = paper["abstract"]
    if source["from"] == "record":
        paragraphs = abstract_paragraphs(record_abstract(rdm))
    elif source["from"] == "pdf":
        printed = pdf_abstract(pdfcheck.text(stored.pdf, 1, 1), source["paragraphs"], source["last"])
        paragraphs = [(escape(t, quote=False), t) for t in printed]
    else:
        raise ValueError(f"{paper['name']}: no abstract from {source['from']}")
    repository = None
    if deposit:
        if paper.get("repository_record"):
            raise ValueError(f"{paper['name']}: a paper inside a deposit has the deposit for its repository")
        repository = Repository(
            title=record["metadata"]["title"],
            doi=record["doi"],
            doi_url=record["doi_url"],
            record_url=record["links"]["self_html"],
            version=record["metadata"].get("version"),
            licence=_licence(rdm),
            github=github,
        )
    elif paper.get("repository_record"):
        repo, repo_rdm = common.load_json(stored.repository), common.load_json(stored.repository_rdm)
        _agree("repository's DOI", paper["repository_record"], repo["doi"], repo_rdm["pids"]["doi"]["identifier"])
        repository = Repository(
            title=repo["metadata"]["title"],
            doi=repo["doi"],
            doi_url=repo["doi_url"],
            record_url=repo["links"]["self_html"],
            version=repo["metadata"].get("version"),
            licence=_licence(repo_rdm),
            github=github,
        )
    return Paper(
        name=paper["name"],
        route=paper["route"],
        title=record["metadata"]["title"],
        creators=_creators(record, rdm),
        date=record["metadata"]["publication_date"],
        doi=record["doi"],
        doi_url=record["doi_url"],
        record_url=record["links"]["self_html"],
        resource_type=DEPOSIT_KINDS.get(kind["id"], kind["title"]["en"]),
        language=LANGUAGES[record["metadata"]["language"]],
        keywords=tuple(record["metadata"]["keywords"]),
        licence=licence,
        abstract_html=tuple(h for h, _ in paragraphs),
        abstract_text=tuple(t for _, t in paragraphs),
        repository=repository,
        related=related(paper, rdm, dois),
        copy_adds_heading=paper["route"] == "scholar-copy" and not pdfcheck.headings(stored.pdf),
    )


# ------------------------------------------------------------------------------------- a paper on its own site
def own_site_urls(entry: dict) -> tuple[str, str]:
    """A paper's page on its own site and that site's sitemap, by address: the site's and the paths papers.yaml
    gives."""
    return entry["site"] + entry["page"], entry["site"] + entry["sitemap"]


def own_site_entry_problems(entry: dict, base: str) -> list[str]:
    """An own_sites entry names its repository's site under this site's base, <base><name>/, where GitHub Pages
    serves a repository of the account, and its page (a folder) and its sitemap (a file) by plain paths there."""
    out = []
    if entry["site"] != f"{base}{entry['name']}/":
        out.append(f"{entry['name']}: its site {entry['site']} is not {base}{entry['name']}/, its repository's site "
                   "under this site's base")
    if not SITE_PATH.fullmatch(entry["page"]) or not (entry["page"] == "" or entry["page"].endswith("/")):
        out.append(f"{entry['name']}: its page {entry['page']!r} is not a folder's plain path on its site")
    if not SITE_PATH.fullmatch(entry["sitemap"]) or entry["sitemap"] == "" or entry["sitemap"].endswith("/"):
        out.append(f"{entry['name']}: its sitemap {entry['sitemap']!r} is not a file's plain path on its site")
    return out


class _Head(HTMLParser):
    """A page's canonical links and named meta tags, read as data."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.canonical: list[str] = []
        self.metas: list[tuple[str, str]] = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href", ""))
        if tag == "meta" and "name" in a:
            self.metas.append((a["name"], a.get("content", "")))

    def values(self, key: str) -> list[str]:
        return [v for k, v in self.metas if k == key]


def own_site_problems(entry: dict, record: dict, page: str, sitemap: bytes) -> list[str]:
    """The tie between a paper's record (Zenodo's default JSON) and its own site, which make build checks: the page's canonical link is its address, its one citation_doi is the record's
    DOI and its one citation_title the record's title, compared case-folded; its site's sitemap lists the
    page."""
    url, _ = own_site_urls(entry)
    head = _Head(page)
    name, title = entry["name"], record["metadata"]["title"]
    out = []
    if head.canonical != [url]:
        out.append(f"{name}: the page's canonical link is {head.canonical}, not [{url}]")
    if head.values("citation_doi") != [record["doi"]]:
        out.append(f"{name}: the page's citation_doi is {head.values('citation_doi')}, not [{record['doi']}]")
    if [t.casefold() for t in head.values("citation_title")] != [title.casefold()]:
        out.append(f"{name}: the page's citation_title is {head.values('citation_title')}, not the record's title")
    try:
        root = ET.fromstring(sitemap)
    except ET.ParseError as e:
        return out + [f"{name}: its site's sitemap does not parse: {e}"]
    if url not in [(u.findtext(f"{SITEMAP_NS}loc") or "").strip() for u in root.iter(f"{SITEMAP_NS}url")]:
        out.append(f"{name}: its site's sitemap does not list {url}")
    return out


def load_own_site(entry: dict, base: str, stored: common.StoredOwnSite) -> OwnSitePaper:
    """A paper on its own site as the publications page lists it, from its stored record; the record, the page and
    the sitemap must tie (`own_site_problems`), or the build stops."""
    record, rdm = common.load_json(stored.paper), common.load_json(stored.paper_rdm)
    _agree(f"{entry['name']}'s DOI", entry["record"], record["doi"], rdm["pids"]["doi"]["identifier"])
    _agree(f"{entry['name']}'s title", record["metadata"]["title"], rdm["metadata"]["title"])
    _agree(f"{entry['name']}'s date", record["metadata"]["publication_date"], rdm["metadata"]["publication_date"])
    problems = own_site_entry_problems(entry, base) + own_site_problems(
        entry, record, stored.page.read_bytes().decode("utf-8"), stored.sitemap.read_bytes())
    if problems:
        raise ValueError("; ".join(problems))
    kind = rdm["metadata"]["resource_type"]
    url, sitemap = own_site_urls(entry)
    return OwnSitePaper(
        name=entry["name"],
        title=record["metadata"]["title"],
        date=record["metadata"]["publication_date"],
        doi=record["doi"],
        resource_type=DEPOSIT_KINDS.get(kind["id"], kind["title"]["en"]),
        url=url,
        sitemap=sitemap,
    )
