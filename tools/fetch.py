"""make fetch: each paper's Zenodo records and deposited PDF, then its abstract's source at the release tag.

The only step with network. It reads Zenodo's public API (https://zenodo.org/api/records/<id>) with no token and a
generic user agent, and sends nothing else. Each record is stored as served, in Zenodo's default JSON and in its
InvenioRDM JSON; the PDF is stored only after its md5 equals the record's. Then, where local.yaml names a local clone
of the paper's public repository, the abstract's source file is read at the release tag with git show (nothing is
written, checked out or fetched there) and stored with the tag's commit and the file's blob id. No date of its own
is written anywhere.

    python -I tools/fetch.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

USER_AGENT = "scholar-site-fetch/0.1"
API = "https://zenodo.org/api/records/"
DEFAULT_JSON = "application/json"
RDM_JSON = "application/vnd.inveniordm.v1+json"


def get(url: str, accept: str) -> bytes:
    if not url.startswith(API):
        raise SystemExit(f"refused: {url} is not under {API}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    with urllib.request.urlopen(request, timeout=120) as response:
        if response.status != 200:
            raise SystemExit(f"{url}: HTTP {response.status}")
        return response.read()


def fetch_records(paper: dict, stored: common.Stored) -> None:
    stored.folder.mkdir(parents=True, exist_ok=True)
    served = {}
    for doi, default_path, rdm_path in (
        (paper["record"], stored.paper, stored.paper_rdm),
        (paper["repository_record"], stored.repository, stored.repository_rdm),
    ):
        url = API + common.record_id(doi)
        for accept, path in ((DEFAULT_JSON, default_path), (RDM_JSON, rdm_path)):
            body = get(url, accept)
            record = json.loads(body.decode("utf-8"))
            if record.get("doi", record.get("pids", {}).get("doi", {}).get("identifier")) != doi:
                raise SystemExit(f"{url}: the record served is not {doi}")
            served[path] = body
    record = json.loads(served[stored.paper].decode("utf-8"))
    entry = next((f for f in record["files"] if f["key"] == paper["file"]), None)
    if entry is None:
        raise SystemExit(f"{paper['record']}: no file {paper['file']}")
    url = entry["links"]["self"]
    pdf = get(url, "*/*")  # the file's content link answers 406 to an Accept of application/pdf
    expected = common.record_md5(record, paper["file"])
    if common.md5(pdf) != expected or len(pdf) != entry["size"]:
        raise SystemExit(f"{url}: md5 {common.md5(pdf)}, {len(pdf)} bytes; the record has {expected}, "
                         f"{entry['size']} bytes. Nothing written.")
    for path, body in served.items():
        path.write_bytes(body)
    stored.pdf.write_bytes(pdf)
    print(f"{paper['name']}: {len(served)} records and {paper['file']} ({len(pdf)} bytes, md5 {expected})")


def git(clone: str, *args: str) -> bytes:
    return subprocess.run(["git", "--no-optional-locks", "-C", clone, *args], capture_output=True,
                          check=True).stdout


def fetch_source(paper: dict, stored: common.Stored, clone: str | None) -> None:
    source = paper["source"]
    if not clone:
        print(f"{paper['name']}: no local clone in local.yaml; the stored source is kept")
        return
    origin = git(clone, "config", "--get", "remote.origin.url").decode().strip()
    if origin.removesuffix(".git") != source["repository"]:
        raise SystemExit(f"{clone}: its origin is {origin}, not {source['repository']}")
    commit = git(clone, "rev-parse", "--verify", f"{source['tag']}^{{commit}}").decode().strip()
    blob = git(clone, "rev-parse", "--verify", f"{source['tag']}:{source['file']}").decode().strip()
    data = git(clone, "cat-file", "blob", blob)
    if common.git_blob_id(data) != blob:
        raise SystemExit(f"{source['file']}: the bytes read are not blob {blob}")
    stored.source.parent.mkdir(parents=True, exist_ok=True)
    stored.source.write_bytes(data)
    ids = {"repository": source["repository"], "tag": source["tag"], "commit": commit, "file": source["file"],
           "blob": blob}
    stored.source_ids.write_text(json.dumps(ids, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{paper['name']}: {source['file']} at {source['tag']} (commit {commit[:7]}, blob {blob[:7]})")


def main() -> None:
    settings = common.config()
    clones = common.local_settings().get("clones", {})
    for paper in settings["papers"]:
        stored = common.Stored.of(paper)
        fetch_records(paper, stored)
        fetch_source(paper, stored, clones.get(paper["name"]))


if __name__ == "__main__":
    main()
