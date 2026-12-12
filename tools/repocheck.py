"""The checks of the repositories' pages, which make check runs. Each function returns the problems it finds; an empty
list passes.

The expected values are read here from the stored records directly (records/code/, papers.yaml and the papers'
Zenodo records), not through the build's reading (tools/repos.py), as the paper pages' checks are (DECISIONS row
12): the ref rule, the archive check, the README's links and words, the file list. Shared with the build are the
description's rule (sources.description), the relations' words (sources.RELATIONS) and the table of deposit types
(sources.DEPOSIT_KINDS).
"""
from __future__ import annotations

import json
import posixpath
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import common
import sources

GITHUB = "https://github.com/"
VERSION = re.compile(r"^v?(\d+(?:\.\d+)*)$")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# What a page's README may hold: the plan's whitelist, its headings one level down below the page's h1.
README_ELEMENTS = {"a", "p", "h2", "h3", "h4", "h5", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td",
                   "code", "pre", "em", "strong", "blockquote", "br", "hr"}
NAMED = {"script": "a script element", "style": "a style element", "img": "an image", "picture": "an image",
         "iframe": "a frame", "frame": "a frame", "object": "an embedded object", "embed": "an embedded object",
         "svg": "an svg", "video": "a video", "audio": "an audio element", "source": "a media source",
         "link": "a linked resource", "meta": "a meta element", "base": "a base element", "form": "a form"}
REF_WORDS = {"release": "Release", "tag": "Tag"}
SPDX_PAGE = "https://spdx.org/licenses/{}.html"


# ------------------------------------------------------------------------------------------------ the records
def account(settings: dict) -> str:
    host = urlsplit(settings["site"]["base"]).hostname or ""
    return host.removesuffix(".github.io")


def listed(records: Path) -> list[dict]:
    return common.load_json(common.StoredCode.listing(records))


def page_ref(stored: common.StoredCode) -> tuple[str, str] | None:
    """The ref the repository's page must show: the latest release's tag, else the highest version tag; None for no
    release tag."""
    releases = sorted((r for r in common.load_json(stored.releases) if not (r["draft"] or r["prerelease"])),
                      key=lambda r: r["created_at"])
    if releases:
        return releases[-1]["tag_name"], "release"
    numbered = sorted((tuple(int(n) for n in m.group(1).split(".")), t["name"])
                      for t in common.load_json(stored.tags) if (m := VERSION.match(t["name"])))
    return (numbered[-1][1], "tag") if numbered else None


def expected_paging(settings: dict, records: Path) -> tuple[dict[str, tuple[str, str]], dict[str, str]]:
    """Every repository of the stored list: those with a page, with their ref, and those without, with the reason
    the rule gives. A repository whose records are missing is neither."""
    itself = account(settings) + ".github.io"
    paged, reasons = {}, {}
    for r in listed(records):
        stored = common.StoredCode.of(r["name"], records)
        if r["name"] == itself:
            reasons[r["name"]] = "the site's own repository"
        elif stored.releases.is_file() and stored.tags.is_file():
            chosen = page_ref(stored)
            if chosen:
                paged[r["name"]] = chosen
            else:
                reasons[r["name"]] = "no release tag"
    return paged, reasons


def ref_date(stored: common.StoredCode) -> str:
    """The ref's date: its commit's committer date, in UTC, as YYYY-MM-DD."""
    when = common.load_json(stored.commit)["committer"]["date"]
    if not when.endswith("Z"):
        raise ValueError(f"{stored.name}: the commit's date {when} is not in UTC")
    return when[:10]


def code_dates(settings: dict, base: str, records: Path = common.RECORDS) -> dict[str, str]:
    """Each repository page's address and its ref's date."""
    paged, _ = expected_paging(settings, records)
    return {f"{base}code/{name}/": ref_date(common.StoredCode.of(name, records)) for name in paged}


def source_problems(name: str, settings: dict, records: Path) -> list[str]:
    """A paged repository's stored records tie together: the repository JSON is the list's entry, the commit is the
    ref's, the tree is the commit's, whole, and the README is stored."""
    stored = common.StoredCode.of(name, records)
    out = []
    repository = common.load_json(stored.repository)
    entry = [r for r in listed(records) if r["name"] == name]
    if len(entry) != 1:
        return [f"{name} is not once in the stored list"]
    for key in ("name", "html_url", "description", "topics", "license", "private"):
        if repository.get(key) != entry[0].get(key):
            out.append(f"{name}: the repository's {key} is not the list's")
    if repository["html_url"] != f"{GITHUB}{account(settings)}/{name}" or repository["private"]:
        out.append(f"{name}: not the account's public repository")
    tag = page_ref(stored)[0]
    commit, tree = common.load_json(stored.commit), common.load_json(stored.tree)
    if [t["commit"]["sha"] for t in common.load_json(stored.tags) if t["name"] == tag] != [commit["sha"]]:
        out.append(f"{name}: the stored commit {commit['sha'][:7]} is not {tag}'s")
    if tree["sha"] != commit["tree"]["sha"] or tree["truncated"]:
        out.append(f"{name}: the stored tree is not the commit's, whole")
    if not stored.readme.is_file():
        out.append(f"{name}: no stored README")
    return out


def paging_problems(site: Path, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """Every public repository of the stored list but the site's own has a page, or the rule gives the reason it has
    none ("no release tag"); no page is for anything else, and no stored folder is for a repository not listed."""
    out = []
    if any(r["private"] or r["owner"]["login"] != account(settings) for r in listed(records)):
        out.append("the stored list holds a repository not the account's own and public")
    paged, reasons = expected_paging(settings, records)
    names = {r["name"] for r in listed(records)}
    for name in sorted(names - paged.keys() - reasons.keys()):
        out.append(f"{name} is neither paged nor reasoned: no stored records")
    for name in sorted(paged):
        if not (site / "code" / name / "index.html").is_file():
            out.append(f"{name} is neither paged nor reasoned: it has {paged[name][1]} {paged[name][0]} and no page")
    pages = {p.parent.name for p in (site / "code").glob("*/index.html")} if (site / "code").is_dir() else set()
    for name in sorted(pages - paged.keys()):
        out.append(f"code/{name}/ is a page, but {name} is " + (reasons.get(name) or "not in the stored list"))
    folders = {p.name for p in (records / "code").iterdir() if p.is_dir()}
    out += [f"records/code/{n}/ is for a repository not in the stored list" for n in sorted(folders - names)]
    return out


# ------------------------------------------------------------------------------------------------- the archive
def tied_archive(name: str, settings: dict, records: Path) -> tuple[str, Path, Path] | None:
    """The DOI papers.yaml ties to the repository as its archive, with the stored record's two JSONs."""
    github = f"{GITHUB}{account(settings)}/{name}"
    found = []
    for entry in settings["papers"]:
        if entry.get("github") != github:
            continue
        folder = records / entry["name"]
        if entry.get("repository_record"):
            found.append((entry["repository_record"], folder / "repository.json", folder / "repository.rdm.json"))
        elif common.load_json(folder / "paper.rdm.json")["metadata"]["resource_type"]["id"] in sources.DEPOSIT_KINDS:
            found.append((entry["record"], folder / "paper.json", folder / "paper.rdm.json"))
    stored = common.StoredCode.of(name, records)
    found += [(e["archive"], stored.archive, stored.archive_rdm) for e in settings.get("code") or []
              if e["name"] == name]
    if len(found) > 1:
        raise ValueError(f"{name}: papers.yaml ties {len(found)} records to it as its archive")
    return found[0] if found else None


def archive_problems(name: str, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """The archive check, on the stored record: it is the DOI papers.yaml names, published (in both JSONs), and one
    of its files is the zip of the repository at its page's ref, with or without the account's prefix."""
    tied = tied_archive(name, settings, records)
    if tied is None:
        return []
    doi, default, rdm = tied
    record, full = common.load_json(default), common.load_json(rdm)
    out = []
    if record["doi"] != doi or full["pids"]["doi"]["identifier"] != doi:
        out.append(f"{name}: the stored archive record is not {doi}")
    if record.get("status") != "published" or not record.get("submitted") or not full.get("is_published"):
        out.append(f"{name}: the archive {doi} is not published")
    tag = page_ref(common.StoredCode.of(name, records))[0]
    zips = {f"{name}-{tag}.zip", f"{account(settings)}/{name}-{tag}.zip"}
    if not {f["key"] for f in record["files"]} & zips:
        out.append(f"{name}: the archive {doi} holds no zip of {name} at {tag}")
    return out


def unknown_code_entries(settings: dict, records: Path = common.RECORDS) -> list[str]:
    names = {r["name"] for r in listed(records)}
    return [f"papers.yaml's code section names {e['name']}, not in the stored list"
            for e in settings.get("code") or [] if e["name"] not in names]


EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
GITHUB_ADDRESS = re.compile(r"git@github\.com|noreply@github\.com|[A-Za-z0-9._%+-]+@users\.noreply\.github\.com")


def email_problems(records: Path = common.RECORDS, site: Path = common.SITE) -> list[str]:
    """No stored record and no built file, PDFs aside, holds an email address but GitHub's own (the clone address
    git@github.com and its noreply addresses), and every stored commit's author's and committer's emails are null.
    A problem names the file and the count, never the address."""
    out = []
    for folder in (records, site):
        for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix != ".pdf"):
            text = path.read_bytes().decode("utf-8", errors="replace")
            found = [m for m in EMAIL.findall(text) if not GITHUB_ADDRESS.fullmatch(m)]
            if found:
                out.append(f"{folder.name}/{path.relative_to(folder).as_posix()} holds {len(found)} email "
                           f"address{'es' if len(found) > 1 else ''} not GitHub's")
    for path in sorted((records / "code").glob("*/commit.json")):
        commit = common.load_json(path)
        for who in ("author", "committer"):
            if commit[who].get("email", "") is not None:
                out.append(f"records/{path.relative_to(records).as_posix()}: the {who}'s email is not null")
    return out


# --------------------------------------------------------------------------------------------- reading a page
class CodePage(HTMLParser):
    """What the checks read from a repository's page: its head, its lines by class, its README's elements, words
    and links, and its file list."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.metas: list[tuple[str, str]] = []
        self.canonical: list[str] = []
        self.scripts: list[tuple[str | None, str]] = []
        self.title = ""
        self.h1: list[str] = []
        self.lines: dict[str, list[tuple[str, list[tuple[str, str]]]]] = {}  # class: [(text, [(href, text)])]
        self.readme_tags: list[tuple[str, list[tuple[str, str | None]]]] = []
        self.readme_text: list[str] = []
        self.readme_links: list[str] = []
        self.files: list[tuple[str, str]] = []  # (href, text)
        self.folders: list[str] = []  # the file list's h3s
        self._open: list[str] = []
        self._region: str | None = None  # readme or files
        self._depth = 0
        self._script: str | None = None
        self._text: list[str] = []
        self._line: str | None = None
        self._a: list[str] | None = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if self._region:
            if tag not in VOID:
                self._depth += 1
            if self._region == "readme":
                self.readme_tags.append((tag, attrs))
                self.readme_text.append(" ")
                if tag == "a" and "href" in a:
                    self.readme_links.append(a["href"])
            elif tag == "a":
                self._a = [a.get("href", ""), ""]
            elif tag == "h3":
                self._line = "h3"
                self._text = []
            return
        if tag == "div" and a.get("id") in ("readme", "files"):
            self._region, self._depth = a["id"], 1
            return
        if tag == "meta" and ("name" in a or "property" in a):
            self.metas.append((a.get("name") or a.get("property"), a.get("content", "")))
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href", ""))
        if tag == "script":
            self._script, self._text = a.get("type"), []
        if tag in ("title", "h1"):
            self._line, self._text = tag, []
        if tag == "p" and a.get("class"):
            self._line, self._text = a["class"], []
            self.lines.setdefault(a["class"], []).append(("", []))
        if tag == "a" and self._line not in (None, "title", "h1"):
            self._a = [a.get("href", ""), ""]

    def handle_endtag(self, tag: str) -> None:
        if self._region:
            if tag not in VOID:
                self._depth -= 1
            if self._region == "readme":
                self.readme_text.append(" ")
            elif tag == "a" and self._a is not None:
                self.files.append((self._a[0], self._a[1]))
                self._a = None
            elif tag == "h3" and self._line == "h3":
                self.folders.append("".join(self._text))
                self._line = None
            if self._depth == 0:
                self._region = None
            return
        if tag == "script" and self._script is not None:
            self.scripts.append((self._script, "".join(self._text)))
            self._script = None
        if tag == "a" and self._a is not None and self._line in self.lines:
            text, links = self.lines[self._line][-1]
            self.lines[self._line][-1] = (text, links + [(self._a[0], self._a[1])])
            self._a = None
        if tag == "title" and self._line == "title":
            self.title, self._line = "".join(self._text), None
        if tag == "h1" and self._line == "h1":
            self.h1.append("".join(self._text))
            self._line = None
        if tag == "p" and self._line in self.lines:
            text, links = self.lines[self._line][-1]
            self.lines[self._line][-1] = (re.sub(r"\s+", " ", "".join(self._text)).strip(), links)
            self._line = None

    def handle_data(self, data: str) -> None:
        if self._region == "readme":
            self.readme_text.append(data)
            return
        if self._a is not None:
            self._a[1] += data
        if self._script is not None or self._line is not None:
            self._text.append(data)

    def values(self, key: str) -> list[str]:
        return [v for k, v in self.metas if k == key]

    def line(self, cls: str) -> tuple[str, list[tuple[str, str]]] | None:
        found = self.lines.get(cls) or []
        return found[0] if len(found) == 1 else None


class StoredReadme(HTMLParser):
    """The stored README as GitHub rendered it: its words, an image's alt text counted as words, an svg's content
    set aside; and its links in order: each a's href but a heading's anchor (a link whose only content is an svg),
    and each image not inside a link, by its own address."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.links: list[str | None] = []
        self.path = ""
        self._anchors: list[tuple[int, bool, list[str]]] = []  # (slot, holds an svg, text)
        self._svg = 0
        self.feed(text)
        self.close()
        self.links_kept = [href for href in self.links if href is not None]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        self.text.append(" ")
        if tag == "div" and a.get("id") == "readme":
            self.path = unquote(a.get("data-path", ""))
        if self._svg or tag == "svg":
            if tag not in VOID:
                self._svg += 1
            if self._anchors:
                self._anchors[-1] = (self._anchors[-1][0], True, self._anchors[-1][2])
            return
        if tag == "a":
            self._anchors.append((len(self.links), False, []))
            self.links.append(a.get("href"))
        if tag == "img":
            self.text += [" ", a.get("alt", ""), " "]
            if not self._anchors:
                self.links.append(a.get("data-canonical-src") or a.get("src"))

    def handle_endtag(self, tag: str) -> None:
        self.text.append(" ")
        if self._svg:
            if tag not in VOID:
                self._svg -= 1
            return
        if tag == "a" and self._anchors:
            slot, svg, text = self._anchors.pop()
            if svg and not "".join(text).strip():
                self.links[slot] = None

    def handle_data(self, data: str) -> None:
        if self._svg:
            return
        self.text.append(data)
        if self._anchors:
            self._anchors[-1][2].append(data)


def expected_link(raw: str, readme_path: str, kinds: dict[str, str], github: str, tag: str) -> str | None:
    """Where a stored README's link must lead on the page: an absolute http, https or mailto link as it is; a
    relative one, the GitHub address at the tag of the path it names from the README's folder (blob for a file, tree
    for a folder); a place in the README, the README's address with it. None for what names nothing at the tag."""
    if re.match(r"^(?:https?|mailto):", raw, re.I):
        return raw
    if raw.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
        return None
    parts = urlsplit(raw)
    if parts.path:
        path = unquote(parts.path)
        target = posixpath.normpath(path.lstrip("/") if path.startswith("/")
                                    else posixpath.join(posixpath.dirname(readme_path), path))
    else:
        target = readme_path
    if target in (".", ""):
        kind, target = "tree", ""
    else:
        kind = kinds.get(target)
    if kind is None or target.startswith(".."):
        return None
    url = f"{github}/{kind}/{tag}" + (f"/{target}" if target else "")
    return url + (f"?{parts.query}" if parts.query else "") + (f"#{parts.fragment}" if parts.fragment else "")


def readme_problems(page: CodePage, name: str, settings: dict, records: Path) -> list[str]:
    """The page's README holds only the whitelist, with no attribute but an a's href; no script, style, image,
    frame, svg, event handler or off-site resource; every link absolute, each where the stored README's link leads
    (a relative one at its GitHub address at the ref); and the stored README's words, word for word."""
    stored = common.StoredCode.of(name, records)
    tag = page_ref(stored)[0]
    github = f"{GITHUB}{account(settings)}/{name}"
    out = []
    for element, attrs in page.readme_tags:
        if element not in README_ELEMENTS:
            out.append(f"{name}: the README holds {NAMED.get(element, 'an element')} <{element}>")
        for key, _ in attrs:
            if key.startswith("on"):
                out.append(f"{name}: the README holds an event handler {key}")
            elif not (element == "a" and key == "href"):
                out.append(f"{name}: the README's <{element}> carries {key}")
    for href in page.readme_links:
        if not re.match(r"^(?:https?|mailto):", href, re.I):
            out.append(f"{name}: the README holds a relative link {href}")
    source = StoredReadme(stored.readme.read_bytes().decode("utf-8"))
    tree = common.load_json(stored.tree)["tree"]
    kinds = {e["path"]: "blob" if e["type"] == "blob" else "tree" for e in tree}
    want = [expected_link(raw or "", source.path, kinds, github, tag) for raw in source.links_kept]
    out += [f"{name}: the README's link {raw} names nothing at {tag}" for raw, w in zip(source.links_kept, want)
            if w is None]
    if [unquote(h) for h in page.readme_links] != [unquote(w or "") for w in want]:
        got = [unquote(h) for h in page.readme_links]
        first = next((i for i, (g, w) in enumerate(zip(got, want)) if g != unquote(w or "")), min(len(got), len(want)))
        out.append(f"{name}: the README's links are not the stored README's at {tag}: at link {first}, "
                   f"{got[first:first + 1]} against {want[first:first + 1]} ({len(got)} and {len(want)} links)")
    words, stored_words = "".join(page.readme_text).split(), "".join(source.text).split()
    if words != stored_words:
        at = next((i for i, (x, y) in enumerate(zip(words, stored_words)) if x != y), min(len(words), len(stored_words)))
        out.append(f"{name}: the README's words are not the stored README's: at word {at}, {words[at:at + 5]} against "
                   f"{stored_words[at:at + 5]}")
    return out


def files_problems(page: CodePage, name: str, settings: dict, records: Path) -> list[str]:
    """The file list is the tree's blobs at the ref, one link each to its GitHub address there, its text the path:
    the top folder's files first, then each folder's under its name, each sorted."""
    stored = common.StoredCode.of(name, records)
    tag = page_ref(stored)[0]
    github = f"{GITHUB}{account(settings)}/{name}"
    blobs = sorted(e["path"] for e in common.load_json(stored.tree)["tree"] if e["type"] == "blob")
    order = sorted(blobs, key=lambda p: (p.split("/", 1)[0] + "/" if "/" in p else "", p))
    want = [(f"{github}/blob/{tag}/{p}", p) for p in order]
    got = [(unquote(h), t) for h, t in page.files]
    out = []
    if got != want:
        missing = sorted({p for _, p in want} - {t for _, t in got})
        out.append(f"{name}: the file list is not the {len(blobs)} files at {tag}, in order"
                   + (f"; missing {missing[:3]}" if missing else f" ({len(got)} links)"))
    folders = sorted({p.split("/", 1)[0] + "/" for p in blobs if "/" in p})
    if page.folders != folders:
        out.append(f"{name}: the file list's folders {page.folders} are not {folders}")
    count = page.line("count")
    if count is None or count[0] != f"{len(blobs)} files at {tag}":
        out.append(f"{name}: the count line is not '{len(blobs)} files at {tag}'")
    return out


# ----------------------------------------------------------------------------------------------- page fields
def owner_person(settings: dict, records: Path) -> dict:
    """The one creator every paper's record shares, by ORCID iD, as the paper pages' JSON-LD gives a Person."""
    shared: dict[str, dict] | None = None
    for entry in settings["papers"]:
        people = {}
        for c in common.load_json(records / entry["name"] / "paper.rdm.json")["metadata"]["creators"]:
            p = c["person_or_org"]
            for i in p.get("identifiers", []):
                if i["scheme"] == "orcid":
                    orcid = f"https://orcid.org/{i['identifier']}"
                    people[orcid] = {"@type": "Person", "name": f"{p['given_name']} {p['family_name']}",
                                     "givenName": p["given_name"], "familyName": p["family_name"],
                                     "identifier": orcid, "sameAs": orcid}
        shared = people if shared is None else {k: v for k, v in people.items() if k in shared}
    if not shared or len(shared) != 1:
        raise ValueError("the papers do not share exactly one creator with an ORCID iD")
    return next(iter(shared.values()))


def expected_papers(name: str, settings: dict, records: Path) -> list[tuple[str, list[tuple[str, str]]]]:
    """The page's paper lines: for each paper whose repository it is, the line's text and its links (the paper's
    page, then each related work's: the record's relations to the site's other papers, in its order); then for the
    paper on the repository's own site (papers.yaml's own_sites entry of its name), its record's title linking its
    page there by its address."""
    github = f"{GITHUB}{account(settings)}/{name}"
    titles = {}
    for entry in settings["papers"]:
        record = common.load_json(records / entry["name"] / "paper.json")
        for doi in (record["doi"], record["conceptdoi"]):
            titles[doi.lower()] = (entry["name"], record["metadata"]["title"])
    out = []
    for entry in settings["papers"]:
        if entry.get("github") != github:
            continue
        record = common.load_json(records / entry["name"] / "paper.json")
        text, links = record["metadata"]["title"], [(f"/papers/{entry['name']}/", record["metadata"]["title"])]
        for r in record["metadata"].get("related_identifiers", []):
            other = titles.get(r["identifier"].lower()) if r["scheme"] == "doi" else None
            if other and other[0] != entry["name"]:
                label = sources.RELATIONS[r["relation"].lower()]
                text += f" · {label} {other[1]}"
                links.append((f"/papers/{other[0]}/", other[1]))
        out.append((text, links))
    for entry in settings.get("own_sites") or []:
        if entry["name"] == name:
            title = common.load_json(common.StoredOwnSite.of(name, records).paper)["metadata"]["title"]
            out.append((title, [(entry["site"] + entry["page"], title)]))
    return out


def page_problems(site: Path, name: str, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """A repository's page: each field equal to the stored records; one h1; no citation or Dublin Core tag; the
    JSON-LD a SoftwareSourceCode equal to its sources; the README and the file list."""
    base = settings["site"]["base"]
    path = site / "code" / name / "index.html"
    if not path.is_file():
        return [f"no page code/{name}/"]
    page = CodePage(path.read_text(encoding="utf-8"))
    stored = common.StoredCode.of(name, records)
    repository = common.load_json(stored.repository)
    tag, kind = page_ref(stored)
    date = ref_date(stored)
    url = f"{base}code/{name}/"
    github = f"{GITHUB}{account(settings)}/{name}"
    about = repository["description"] or None
    summary = sources.description(about) if about else None
    owner = owner_person(settings, records)
    out = []
    if page.title.strip() != name or [h.strip() for h in page.h1] != [name]:
        out.append(f"{name}: the title or the one h1 is not the repository's name")
    if page.canonical != [url]:
        out.append(f"{name}: canonical {page.canonical}, not [{url}]")
    tags = {"description": [summary] if summary else [], "og:type": ["website"], "og:title": [name],
            "og:description": [summary] if summary else [], "og:url": [url], "og:site_name": [owner["name"]]}
    out += [f"{name}: {k} is {page.values(k)}, not {v}" for k, v in tags.items() if page.values(k) != v]
    out += [f"{name}: a {k} tag on a repository's page" for k, _ in page.metas
            if k.startswith(("citation_", "DC.")) or k.lower() in ("robots", "googlebot")]
    lead = page.line("lead")
    if (lead[0] if lead else None) != (re.sub(r"\s+", " ", about).strip() if about else None):
        out.append(f"{name}: the lead is not the repository's description")
    meta = page.line("meta")
    if meta is None or meta[0] != f"{REF_WORDS[kind]} {tag}, committed {date}":
        out.append(f"{name}: the ref line is not '{REF_WORDS[kind]} {tag}, committed {date}'")
    tied = tied_archive(name, settings, records)
    links = page.line("links")
    want = [(f"{github}/tree/{tag}", f"GitHub at {tag}")] + ([(f"https://doi.org/{tied[0]}", tied[0])] if tied else [])
    if links is None or [(unquote(h), t) for h, t in links[1]] != want:
        out.append(f"{name}: the links are {links[1] if links else None}, not {want}")
    topics = page.line("topics")
    if (topics[0] if topics else None) != ("Topics " + "; ".join(repository["topics"]) if repository["topics"] else None):
        out.append(f"{name}: the topics are not the repository's")
    licence, lic = page.line("licence"), repository.get("license")
    if lic:
        spdx_url = None if lic["spdx_id"] == "NOASSERTION" else SPDX_PAGE.format(lic["spdx_id"])
        if licence is None or licence[0] != f"Licence {lic['name']} ({lic['spdx_id']})" or \
                [h for h, _ in licence[1]] != ([spdx_url] if spdx_url else []):
            out.append(f"{name}: the licence line is not the repository's licence")
    elif licence is not None:
        out.append(f"{name}: a licence line, but the repository has no licence")
    papers = [(t, links) for t, links in page.lines.get("paper", [])]
    if papers != expected_papers(name, settings, records):
        out.append(f"{name}: the papers {papers} are not {expected_papers(name, settings, records)}")
    readme = StoredReadme(stored.readme.read_bytes().decode("utf-8"))
    source = page.line("source")
    if source is None or [(unquote(h), t) for h, t in source[1]] != [(f"{github}/blob/{tag}/{readme.path}",
                                                                      readme.path)]:
        out.append(f"{name}: the README's source line is not {readme.path} at {tag}")
    out += readme_problems(page, name, settings, records)
    out += files_problems(page, name, settings, records)
    out += jsonld_problems(page, name, settings, records, tied)
    return out


def jsonld_problems(page: CodePage, name: str, settings: dict, records: Path,
                    tied: tuple[str, Path, Path] | None) -> list[str]:
    """One JSON-LD block, a schema.org SoftwareSourceCode whose every property equals its source, and nothing
    else."""
    blocks = [t for kind, t in page.scripts if kind == "application/ld+json"]
    if len(blocks) != 1 or len(page.scripts) != 1:
        return [f"{name}: {len(blocks)} JSON-LD blocks among {len(page.scripts)} scripts, not one"]
    try:
        ld = json.loads(blocks[0])
    except json.JSONDecodeError as e:
        return [f"{name}: the JSON-LD does not parse: {e}"]
    base = settings["site"]["base"]
    stored = common.StoredCode.of(name, records)
    repository = common.load_json(stored.repository)
    url = f"{base}code/{name}/"
    want: dict = {"@context": "https://schema.org", "@type": "SoftwareSourceCode", "@id": url, "url": url,
                  "name": name, "codeRepository": f"{GITHUB}{account(settings)}/{name}",
                  "version": page_ref(stored)[0], "dateModified": ref_date(stored),
                  "author": [owner_person(settings, records)]}
    if repository["description"]:
        want["description"] = repository["description"]
    lic = repository.get("license")
    if lic and lic["spdx_id"] != "NOASSERTION":
        want["license"] = SPDX_PAGE.format(lic["spdx_id"])
    if repository["topics"]:
        want["keywords"] = repository["topics"]
    if tied:
        want["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": tied[0],
                              "url": f"https://doi.org/{tied[0]}"}
    linked = []
    for _, links in expected_papers(name, settings, records):
        linked += [(href, title) for href, title in links if (href, title) not in linked]
    if linked:
        # A paper of the site by its page here; a paper on its own site by its page's address there.
        address = {href: base + href[1:] if href.startswith("/") else href for href, _ in linked}
        want["subjectOf"] = [{"@type": "ScholarlyArticle", "@id": address[href], "url": address[href],
                              "name": title} for href, title in linked]
    out = [f"{name}: JSON-LD {k} is {ld.get(k)!r}, not {v!r}" for k, v in want.items() if ld.get(k) != v]
    out += [f"{name}: JSON-LD carries {k}, which no source gives" for k in ld if k not in want]
    return out


# -------------------------------------------------------------------------------------- the rest of the site
def home_problems(site: Path, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """The home page's Code section links every repository's page, in name order, each with its description."""
    text = (site / "index.html").read_text(encoding="utf-8")
    items = re.findall(r'<li><a href="(/code/[^"]*)">[^<]*</a>(?:<br><span class="meta">([^<]*)</span>)?</li>', text)
    paged, _ = expected_paging(settings, records)
    want = []
    for name in sorted(paged):
        about = common.load_json(common.StoredCode.of(name, records).repository)["description"]
        want.append((f"/code/{name}/", about or ""))
    got = [(href, unescape(about)) for href, about in items]
    linked = re.findall(r'href="(/code/[^"]*)"', text)
    if got != want or linked != [h for h, _ in want]:
        return [f"the home page's Code section is {got}, not {want}"]
    return []


def paper_link_problems(site: Path, settings: dict, records: Path = common.RECORDS) -> list[str]:
    """Each paper page whose repository has a page links it from its Repository section, and no other paper page
    links a repository's page."""
    paged, _ = expected_paging(settings, records)
    prefix = f"{GITHUB}{account(settings)}/"
    out = []
    for entry in settings["papers"]:
        text = (site / "papers" / entry["name"] / "index.html").read_text(encoding="utf-8")
        github = entry.get("github") or ""
        repo = github[len(prefix):] if github.startswith(prefix) else None
        want = [f"/code/{repo}/"] if repo in paged else []
        section = text.split("<h2>Repository</h2>", 1)[1].split("<h2>", 1)[0] if "<h2>Repository</h2>" in text else ""
        got_section = re.findall(r'href="(/code/[^"]*)"', section)
        got_all = re.findall(r'href="(/code/[^"]*)"', text)
        if got_section != want or got_all != want:
            out.append(f"{entry['name']}: its page links {got_all} ({got_section} under Repository), not {want}")
    return out
