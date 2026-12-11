"""What the fetch, the build and the checks share: the configuration, where each paper's stored files lie, and the
hashes that tie them to their sources."""
from __future__ import annotations

import hashlib
import json
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "papers.yaml"
LOCAL = ROOT / "local.yaml"
RECORDS = ROOT / "records"
CACHE = ROOT / "cache"
SCHOLAR = ROOT / "scholar"
SITE = ROOT / "site"

ZENODO_DOI_PREFIX = "10.5281/zenodo."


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
