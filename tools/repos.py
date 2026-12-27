"""A public repository as the build reads it from its stored GitHub records (records/code/<repo>/), and its archive.

- The ref: the tag of the repository's latest GitHub release (not a draft or a prerelease; the latest by created_at,
  as GitHub's own "latest release" is); failing that, its highest version tag (v1.2.3 or 1.2.3, compared as numbers).
  A repository with neither is not paged, for the reason "no release tag": a page shows a release, not a moving
  branch. The site's own repository is never paged.
- The repository's JSON: its name, GitHub address, description (the About text), topics and licence (SPDX id and
  name); the account's list must agree with it on each.
- The ref's commit (the tag's, in tags.json): its committer date, in UTC, is the ref's date; its tree is tree.json.
- The README as GitHub renders it at the ref, reduced to the elements a page carries (`reduce_readme`).
- The tree: every file (blob) at the ref, each linked at its GitHub address there.
- The archive: the Zenodo record that papers.yaml ties to the repository, which must be published and hold the
  repository's zip at the ref (`archive_problems`): a paper's repository record, a paper record that is itself the
  repository's deposit, or the record papers.yaml's code section names.
- The papers: each paper of the site whose public repository it is, with that paper's related works; then the paper
  whose page lives on the repository's own site (papers.yaml's own_sites entry of the repository's name), linking
  that page.

Where two records carry the same field, they must agree, or the build stops.
"""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import common
import sources

VERSION_TAG = re.compile(r"^v?(\d+(?:\.\d+)*)$")
NO_RELEASE_TAG = "no release tag"
SITE_ITSELF = "the site's own repository"
GITHUB = "https://github.com/"
# A licence's page, by its SPDX id; GitHub gives NOASSERTION for a licence file it does not recognise.
SPDX_PAGE = "https://spdx.org/licenses/{}.html"
NO_SPDX = "NOASSERTION"

# The README's elements a page carries as they are (headings one level down, below the page's own h1), with no
# attribute but an a's href.
KEEP = {"a", "p", "h1", "h2", "h3", "h4", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "code",
        "pre", "em", "strong", "blockquote", "br", "hr"}
HEADINGS = {"h1": "h2", "h2": "h3", "h3": "h4", "h4": "h5"}
# GitHub's wrappers, which carry no text of their own: the page keeps what they hold and drops the element. div: the
# README's container, a heading's wrapper and a code block's wrapper (which repeats the block's text in an
# attribute); article: the rendered body's container; markdown-accessiblity-table (GitHub's spelling): a table's
# wrapper for screen readers.
UNWRAP = {"div", "article", "markdown-accessiblity-table"}
# GitHub's elements the page carries as another whitelisted element, holding what they hold. math-renderer: a
# formula, which GitHub's page typesets by script from the TeX source it holds as text ($...$, with its delimiters);
# the page carries that text as it is stored, in code, and runs no script and shows no image.
RENAME = {"math-renderer": "code"}
# A heading's anchor: a link to the heading itself whose only content is an svg icon (and its paths); dropped whole.
ANCHOR_CONTENT = {"svg", "path"}
VOID = {"br", "hr", "img"}
LINK_SCHEMES = re.compile(r"^(?:https?|mailto):", re.I)


@dataclass(frozen=True)
class Licence:
    spdx: str
    name: str
    url: str | None  # SPDX's page for the licence; none for NOASSERTION


@dataclass(frozen=True)
class File:
    path: str
    url: str


@dataclass(frozen=True)
class Archive:
    doi: str
    doi_url: str


@dataclass(frozen=True)
class PaperLink:
    name: str
    title: str
    related: tuple[sources.Related, ...]  # the paper's related works, as its own page shows them
    href: str  # its page: /papers/<name>/ here, or its address on a site of its own


@dataclass(frozen=True)
class Code:
    name: str
    github: str  # the repository's GitHub address
    description: str | None
    topics: tuple[str, ...]
    licence: Licence | None
    ref: str
    kind: str  # "release" or "tag"
    commit: str
    date: str  # YYYY-MM-DD, the ref's commit's committer date in UTC
    readme_path: str
    readme_html: str
    files: tuple[File, ...]
    archive: Archive | None
    papers: tuple[PaperLink, ...]

    @property
    def tree_url(self) -> str:
        return f"{self.github}/tree/{quote(self.ref, safe='')}"

    @property
    def readme_url(self) -> str:
        return blob_url(self.github, self.ref, self.readme_path)

    @property
    def meta_description(self) -> str | None:
        return sources.description(self.description) if self.description else None


def ref(releases: list[dict], tags: list[dict]) -> tuple[str, str] | None:
    """The ref a repository's page shows, as (tag, "release" or "tag"), or None where it has no release tag."""
    published = [r for r in releases if not r["draft"] and not r["prerelease"]]
    if published:
        return max(published, key=lambda r: r["created_at"])["tag_name"], "release"
    versions = []
    for t in tags:
        m = VERSION_TAG.match(t["name"])
        if m:
            versions.append((tuple(int(n) for n in m.group(1).split(".")), t["name"]))
    if versions:
        return max(versions)[1], "tag"
    return None


def stored_ref(stored: common.StoredCode) -> tuple[str, str] | None:
    return ref(common.load_json(stored.releases), common.load_json(stored.tags))


def blob_url(github: str, tag: str, path: str) -> str:
    return f"{github}/blob/{quote(tag, safe='')}/{quote(path)}"


def zip_names(name: str, account: str, tag: str) -> set[str]:
    """The names the archive's zip of a repository at a tag may have: <repo>-<tag>.zip, or with the account's
    prefix as GitHub's Zenodo integration names it, <account>/<repo>-<tag>.zip."""
    return {f"{name}-{tag}.zip", f"{account}/{name}-{tag}.zip"}


def archive_problems(record: dict, name: str, account: str, tag: str) -> list[str]:
    """The archive check: the Zenodo record (default JSON) is published, and one of its files is the zip of the
    repository at the tag."""
    out = []
    if record.get("status") != "published" or not record.get("submitted"):
        out.append(f"{record.get('doi')} is not published")
    keys = {f["key"] for f in record.get("files", [])}
    names = zip_names(name, account, tag)
    if not keys & names:
        out.append(f"{record.get('doi')} holds no zip of {name} at {tag} ({' or '.join(sorted(names))}); its files "
                   f"are {sorted(keys)}")
    return out


def archive_record(name: str, settings: dict, records: Path = common.RECORDS) -> tuple[str, Path] | None:
    """The DOI papers.yaml ties to a repository as its archive, with the stored record (default JSON) that carries
    it: a paper's repository record, a paper record that is itself the repository's deposit, or the record the code
    section names. One source only."""
    account = common.github_account(settings["site"]["base"])
    github = f"{GITHUB}{account}/{name}"
    found = []
    for entry in settings["papers"]:
        if entry.get("github") != github:
            continue
        stored = common.Stored.of(entry, records)
        if entry.get("repository_record"):
            found.append((entry["repository_record"], stored.repository))
        elif common.load_json(stored.paper_rdm)["metadata"]["resource_type"]["id"] in sources.DEPOSIT_KINDS:
            found.append((entry["record"], stored.paper))
    for entry in settings.get("code") or []:
        if entry["name"] == name:
            found.append((entry["archive"], common.StoredCode.of(name, records).archive))
    if len(found) > 1:
        raise ValueError(f"{name}: papers.yaml ties {len(found)} records to it as its archive, not one")
    return found[0] if found else None


# ---------------------------------------------------------------------------------------------------- the README
class _Readme(HTMLParser):
    """GitHub's rendered README reduced to KEEP: wrappers unwrapped, heading anchors dropped, headings one level
    down, a formula carried as code (RENAME), every attribute dropped but an a's href, which `link` makes absolute;
    an image becomes its alt text, in the link it sits in or in a link of its own to the file. Any other element, an
    event handler, or a link the page cannot carry stops the build."""

    def __init__(self, link) -> None:  # noqa: ANN001
        super().__init__(convert_charrefs=True)
        self.link = link
        self.out: list[str] = []
        self.stack: list[tuple[str, str]] = []  # (tag, the end tag to write, or "")
        self.dropped = 0  # depth inside a heading anchor

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = {k: (v or "") for k, v in attrs}
        handlers = [k for k in a if k.startswith("on")]
        if handlers:
            raise ValueError(f"the README's <{tag}> has an event handler {handlers[0]}")
        if self.dropped:
            if tag not in ANCHOR_CONTENT:
                raise ValueError(f"a heading anchor holds <{tag}>")
            if tag not in VOID:
                self.dropped += 1
            return
        if tag == "a" and "anchor" in a.get("class", "").split() and a.get("href", "").startswith("#"):
            self.dropped = 1
            return
        if tag == "img":
            self._image(a)
            return
        if tag in UNWRAP or (tag == "a" and "href" not in a):
            self.stack.append((tag, ""))
            return
        if tag not in KEEP and tag not in RENAME:
            raise ValueError(f"the README's markup <{tag}> is not carried")
        if tag in VOID:
            self.out.append(f"<{tag}>")
            return
        name = RENAME.get(tag) or HEADINGS.get(tag, tag)
        if tag == "a":
            self.out.append(f'<a href="{escape(self.link(a["href"]))}">')
        else:
            self.out.append(f"<{name}>")
        self.stack.append((tag, f"</{name}>"))

    def _image(self, a: dict) -> None:
        alt = a.get("alt", "").strip()
        if not alt:
            raise ValueError(f"an image of the README has no alt text: {a.get('src')}")
        if any(t == "a" and end for t, end in self.stack):
            self.out.append(escape(alt, quote=False))  # the link it sits in carries it
        else:
            target = self.link(a.get("data-canonical-src") or a.get("src", ""))
            self.out.append(f'<a href="{escape(target)}">{escape(alt, quote=False)}</a>')

    def handle_endtag(self, tag: str) -> None:
        if self.dropped:
            self.dropped -= 1
            return
        if tag in VOID:
            return
        if not self.stack or self.stack[-1][0] != tag:
            raise ValueError(f"the README's </{tag}> closes no open <{tag}>")
        self.out.append(self.stack.pop()[1])

    def handle_data(self, data: str) -> None:
        if self.dropped:
            if data.strip():
                raise ValueError(f"a heading anchor holds text: {data.strip()!r}")
            return
        self.out.append(escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        pass  # a comment carries no text

    def unknown_decl(self, data: str) -> None:
        raise ValueError(f"the README holds a declaration {data[:40]!r}")

    def handle_pi(self, data: str) -> None:
        raise ValueError(f"the README holds a processing instruction {data[:40]!r}")


def resolver(github: str, tag: str, readme_path: str, paths: dict[str, str]):  # noqa: ANN201
    """How the README's links become the page's: an absolute http, https or mailto link as it is; a relative one,
    against the README's folder, the GitHub address at the tag of the file (blob) or folder (tree) it names; a link
    to a place in the README, the README's own address with the place. A relative link naming nothing at the tag,
    or leaving the repository, stops the build, and so does any other kind of link."""
    folder = posixpath.dirname(readme_path)

    def link(href: str) -> str:
        if LINK_SCHEMES.match(href):
            return href
        if href.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
            raise ValueError(f"the README links {href}, which the page does not carry")
        parts = urlsplit(href)
        if not parts.path:
            target, kind = readme_path, "blob"
        else:
            raw = unquote(parts.path)
            joined = raw.lstrip("/") if raw.startswith("/") else posixpath.join(folder, raw)
            target = posixpath.normpath(joined) if joined else "."
            if target == ".":
                target = ""
            if target == ".." or target.startswith("../"):
                raise ValueError(f"the README links {href}, outside the repository")
            kind = "tree" if target == "" else paths.get(target)
            if kind is None:
                raise ValueError(f"the README links {href}, which names nothing at {tag}")
        url = f"{github}/{kind}/{quote(tag, safe='')}" + (f"/{quote(target)}" if target else "")
        return url + (f"?{parts.query}" if parts.query else "") + (f"#{parts.fragment}" if parts.fragment else "")

    return link


def readme_path(readme: str) -> str:
    """The README's path in the repository, from the data-path of GitHub's container."""
    m = re.match(r'^<div id="readme" class="md" data-path="([^"]+)">', readme)
    if not m:
        raise ValueError("the README is not in GitHub's container, which names its path")
    return unquote(m.group(1))


def reduce_readme(readme: str, link) -> str:  # noqa: ANN001
    parser = _Readme(link)
    parser.feed(readme)
    parser.close()
    if parser.stack or parser.dropped:
        raise ValueError(f"the README leaves <{parser.stack[-1][0] if parser.stack else 'a'}> open")
    return "".join(parser.out).strip()


# ------------------------------------------------------------------------------------------------- a repository
def _agree(field: str, *values: object) -> None:
    if len({repr(v) for v in values}) != 1:
        raise ValueError(f"the records disagree on the {field}: {values}")


def _licence(repository: dict) -> Licence | None:
    lic = repository.get("license")
    if not lic:
        return None
    spdx = lic["spdx_id"]
    return Licence(spdx, lic["name"], None if spdx == NO_SPDX else SPDX_PAGE.format(spdx))


def listing(records: Path = common.RECORDS) -> list[dict]:
    return common.load_json(common.StoredCode.listing(records))


def unpaged(settings: dict, records: Path = common.RECORDS) -> dict[str, str]:
    """Each public repository of the stored list that has no page, with the reason the rule gives."""
    itself = common.site_repository(settings["site"]["base"])
    out = {}
    for r in listing(records):
        if r["name"] == itself:
            out[r["name"]] = SITE_ITSELF
        elif stored_ref(common.StoredCode.of(r["name"], records)) is None:
            out[r["name"]] = NO_RELEASE_TAG
    return out


def load(name: str, settings: dict, papers: list[sources.Paper], records: Path = common.RECORDS,
         own: list[sources.OwnSitePaper] | None = None) -> Code:
    """A paged repository as its page shows it; `papers` are the site's papers as the build read them, and `own`
    the papers on sites of their own."""
    account = common.github_account(settings["site"]["base"])
    stored = common.StoredCode.of(name, records)
    repository = common.load_json(stored.repository)
    listed = [r for r in listing(records) if r["name"] == name]
    if len(listed) != 1:
        raise ValueError(f"{name} is not once in the stored list of repositories")
    for key in ("name", "html_url", "description", "topics", "license", "private"):
        _agree(f"{name}'s {key}", repository.get(key), listed[0].get(key))
    github = f"{GITHUB}{account}/{name}"
    _agree(f"{name}'s GitHub address", repository["html_url"], github)
    if repository["private"]:
        raise ValueError(f"{name} is not public")
    chosen = stored_ref(stored)
    if chosen is None:
        raise ValueError(f"{name}: {NO_RELEASE_TAG}")
    tag, kind = chosen
    shas = [t["commit"]["sha"] for t in common.load_json(stored.tags) if t["name"] == tag]
    commit = common.load_json(stored.commit)
    tree = common.load_json(stored.tree)
    _agree(f"{name}'s commit at {tag}", shas, [commit["sha"]])
    _agree(f"{name}'s tree at {tag}", commit["tree"]["sha"], tree["sha"])
    if tree["truncated"]:
        raise ValueError(f"{name}: the stored tree is truncated")
    when = commit["committer"]["date"]
    if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", when):
        raise ValueError(f"{name}: the commit's date {when} is not in UTC")
    paths = {e["path"]: ("blob" if e["type"] == "blob" else "tree") for e in tree["tree"]}
    readme = stored.readme.read_bytes().decode("utf-8")
    path = readme_path(readme)
    if paths.get(path) != "blob":
        raise ValueError(f"{name}: the README's path {path} is not a file at {tag}")
    html = reduce_readme(readme, resolver(github, tag, path, paths))
    files = tuple(File(e["path"], blob_url(github, tag, e["path"]))
                  for e in sorted(tree["tree"], key=lambda e: e["path"]) if e["type"] == "blob")
    archive = None
    tied = archive_record(name, settings, records)
    if tied:
        doi, record_path = tied
        record = common.load_json(record_path)
        _agree(f"{name}'s archive DOI", doi, record["doi"])
        problems = archive_problems(record, name, account, tag)
        if problems:
            raise ValueError(f"{name}: {'; '.join(problems)}")
        archive = Archive(record["doi"], record["doi_url"])
    by_name = {p.name: p for p in papers}
    links = tuple(PaperLink(e["name"], by_name[e["name"]].title, by_name[e["name"]].related, f"/papers/{e['name']}/")
                  for e in settings["papers"] if e.get("github") == github)
    links += tuple(PaperLink(o.name, o.title, (), o.url) for o in own or [] if o.name == name)
    return Code(
        name=name,
        github=github,
        description=repository["description"] or None,
        topics=tuple(repository["topics"]),
        licence=_licence(repository),
        ref=tag,
        kind=kind,
        commit=commit["sha"],
        date=when[:10],
        readme_path=path,
        readme_html=html,
        files=files,
        archive=archive,
        papers=links,
    )


def load_all(settings: dict, papers: list[sources.Paper], records: Path = common.RECORDS,
             own: list[sources.OwnSitePaper] | None = None) -> list[Code]:
    """Every paged repository of the stored list, in name order; a code section entry for a repository not in the
    list stops the build."""
    names = {r["name"] for r in listing(records)}
    strays = {e["name"] for e in settings.get("code") or []} - names
    if strays:
        raise ValueError(f"papers.yaml's code section names {', '.join(sorted(strays))}, not in the stored list")
    skip = unpaged(settings, records)
    return [load(n, settings, papers, records, own) for n in sorted(names) if n not in skip]
