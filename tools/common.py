"""What the fetch, the build and the checks share: the configuration, where each paper's stored files lie, and the
hashes that tie them to their sources."""
from __future__ import annotations

import hashlib
import json
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "papers.yaml"
LOCAL = ROOT / "local.yaml"
RECORDS = ROOT / "records"
CACHE = ROOT / "cache"
SCHOLAR = ROOT / "scholar"
SITE = ROOT / "site"

ZENODO_DOI_PREFIX = "10.5281/zenodo."
USER_SITE_SUFFIX = ".github.io"


def config(path: Path = PAPERS) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def local_settings(path: Path = LOCAL) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def record_id(doi: str) -> str:
    """Zenodo's record id from its DOI, 10.5281/zenodo.<id>."""
    if not doi.startswith(ZENODO_DOI_PREFIX) or not doi[len(ZENODO_DOI_PREFIX):].isdigit():
        raise ValueError(f"not a Zenodo record DOI: {doi}")
    return doi[len(ZENODO_DOI_PREFIX):]


def member_matches(path: str, ending: str) -> bool:
    """A zip member's path ends with `ending`, whole path components only."""
    return path == ending or path.endswith("/" + ending)


def cached_file(paper: dict, cache: Path = CACHE) -> Path:
    """Where make fetch keeps a record's zip file, which is not committed: cache/<name>/<the key's last part>."""
    return cache / paper["name"] / PurePosixPath(paper["file"]).name


def flag_file(paper: dict, scholar: Path = SCHOLAR) -> Path:
    """A Scholar copy's flag file: scholar/<name>/scholar.tex."""
    return scholar / paper["name"] / "scholar.tex"


@dataclass(frozen=True)
class Stored:
    """Where make fetch keeps a paper's files: records/<name>/."""

    folder: Path
    name: str
    file: str
    member: str | None
    source_file: str | None

    @classmethod
    def of(cls, paper: dict, records: Path = RECORDS) -> "Stored":
        source = paper.get("source")
        return cls(records / paper["name"], paper["name"], paper["file"], paper.get("member"),
                   source["file"] if source else None)

    # Each record twice, as Zenodo serves it: its default JSON, and the InvenioRDM JSON, which alone carries the
    # licence's title and address and the creators' given and family names.
    @property
    def paper(self) -> Path:
        return self.folder / "paper.json"

    @property
    def paper_rdm(self) -> Path:
        return self.folder / "paper.rdm.json"

    @property
    def repository(self) -> Path:
        return self.folder / "repository.json"

    @property
    def repository_rdm(self) -> Path:
        return self.folder / "repository.rdm.json"

    @property
    def pdf(self) -> Path:
        """The deposited PDF: the record's file, or the zip member, by its own name."""
        return self.folder / PurePosixPath(self.member or self.file).name

    @property
    def member_ids(self) -> Path:
        """For a zip member: the zip's key and md5, and the member's path, size, CRC-32 and md5."""
        return self.folder / "member.json"

    @property
    def release(self) -> Path:
        """The public repository's address, the release tag and its commit, and the source file's blob if any."""
        return self.folder / "release.json"

    @property
    def source(self) -> Path:
        """The abstract's source file, at its path in the paper's repository."""
        if not self.source_file:
            raise ValueError(f"{self.name}: papers.yaml names no source file")
        return self.folder / "source" / self.source_file

    @property
    def copy(self) -> Path:
        """A Scholar copy, as make scholar-copy wrote it: scholar/<name>.pdf."""
        return self.folder / "scholar" / f"{self.name}.pdf"

    @property
    def copy_ids(self) -> Path:
        """How the copy was built: scholar/copy.json."""
        return self.folder / "scholar" / "copy.json"


def github_account(base: str) -> str:
    """The GitHub account whose user site the base is: Pages serves <account>.github.io from that account's
    repository of the same name."""
    host = urlsplit(base).hostname or ""
    if not host.endswith(USER_SITE_SUFFIX) or host == USER_SITE_SUFFIX[1:]:
        raise ValueError(f"the site's base {base} is not a GitHub Pages user site, <account>{USER_SITE_SUFFIX}")
    return host[:-len(USER_SITE_SUFFIX)]


def site_repository(base: str) -> str:
    """The name of the site's own repository, <account>.github.io, which has no page of its own."""
    return github_account(base) + USER_SITE_SUFFIX


@dataclass(frozen=True)
class StoredCode:
    """Where make fetch-code keeps a public repository's GitHub records, records/code/<repo>/, each byte for byte
    as GitHub's API served it but the commit, whose two emails are null; and where make fetch keeps the Zenodo record
    that papers.yaml's code section names as its archive."""

    folder: Path
    name: str

    @classmethod
    def of(cls, name: str, records: Path = RECORDS) -> "StoredCode":
        return cls(records / "code" / name, name)

    @staticmethod
    def listing(records: Path = RECORDS) -> Path:
        """The account's public repositories, as GET /users/<account>/repos served them."""
        return records / "code" / "repos.json"

    @property
    def repository(self) -> Path:
        return self.folder / "repository.json"

    @property
    def releases(self) -> Path:
        return self.folder / "releases.json"

    @property
    def tags(self) -> Path:
        return self.folder / "tags.json"

    @property
    def commit(self) -> Path:
        """The ref's commit (git/commits), for its date and its tree; its author's and committer's emails null."""
        return self.folder / "commit.json"

    @property
    def tree(self) -> Path:
        """Every path at the ref (git/trees, recursive)."""
        return self.folder / "tree.json"

    @property
    def readme(self) -> Path:
        """The README at the ref, as GitHub renders it (application/vnd.github.html+json)."""
        return self.folder / "readme.html"

    @property
    def archive(self) -> Path:
        """The archive's Zenodo record, where papers.yaml's code section names one (make fetch)."""
        return self.folder / "archive.json"

    @property
    def archive_rdm(self) -> Path:
        return self.folder / "archive.rdm.json"

    @property
    def github_files(self) -> tuple[Path, ...]:
        """The files make fetch-code writes, in the order it writes them."""
        return (self.repository, self.releases, self.tags, self.commit, self.tree, self.readme)


@dataclass(frozen=True)
class StoredOwnSite:
    """Where make fetch keeps a paper whose page lives on a site of its own (papers.yaml's own_sites section),
    records/own_sites/<name>/: its Zenodo record, in both JSONs, and the paper page and the sitemap as that site
    serves them, each byte for byte."""

    folder: Path
    name: str

    @classmethod
    def of(cls, name: str, records: Path = RECORDS) -> "StoredOwnSite":
        return cls(records / "own_sites" / name, name)

    @property
    def paper(self) -> Path:
        return self.folder / "paper.json"

    @property
    def paper_rdm(self) -> Path:
        return self.folder / "paper.rdm.json"

    @property
    def page(self) -> Path:
        """The paper page, as its site serves it."""
        return self.folder / "page.html"

    @property
    def sitemap(self) -> Path:
        """Its site's sitemap, as served."""
        return self.folder / "sitemap.xml"


def load_json(path: Path) -> dict:
    return json.loads(path.read_bytes().decode("utf-8"))


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def crc32(data: bytes) -> str:
    return f"{zlib.crc32(data):08x}"


def git_blob_id(data: bytes) -> str:
    """The id git gives a file's bytes: the SHA-1 of "blob <size>\\0" and the bytes."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def record_file(record: dict, key: str) -> dict:
    """The record's entry for its file `key`."""
    for entry in record["files"]:
        if entry["key"] == key:
            return entry
    raise KeyError(f"the record has no file {key}")


def record_md5(record: dict, key: str) -> str:
    """The md5 the record states for its file `key`."""
    entry = record_file(record, key)
    algorithm, _, value = entry["checksum"].partition(":")
    if algorithm != "md5":
        raise ValueError(f"{key}: checksum is {algorithm}, not md5")
    return value
