"""What the fetch, the build and the checks share: the configuration, where each paper's stored files lie, and the
hashes that tie them to their sources."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "papers.yaml"
LOCAL = ROOT / "local.yaml"
RECORDS = ROOT / "records"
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


@dataclass(frozen=True)
class Stored:
    """Where make fetch keeps a paper's files: records/<name>/."""

    folder: Path
    file: str
    source_file: str

    @classmethod
    def of(cls, paper: dict, records: Path = RECORDS) -> "Stored":
        return cls(records / paper["name"], paper["file"], paper["source"]["file"])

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
        return self.folder / self.file

    @property
    def source(self) -> Path:
        """The abstract's source file, at its path in the paper's repository."""
        return self.folder / "source" / self.source_file

    @property
    def source_ids(self) -> Path:
        return self.folder / "source.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_bytes().decode("utf-8"))


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def git_blob_id(data: bytes) -> str:
    """The id git gives a file's bytes: the SHA-1 of "blob <size>\\0" and the bytes."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def record_md5(record: dict, key: str) -> str:
    """The md5 the record states for its file `key`."""
    for entry in record["files"]:
        if entry["key"] == key:
            algorithm, _, value = entry["checksum"].partition(":")
            if algorithm != "md5":
                raise ValueError(f"{key}: checksum is {algorithm}, not md5")
            return value
    raise KeyError(f"the record has no file {key}")
