"""make fetch: each paper's Zenodo records and deposited PDF, then its public repository's release tag.

The only step with network. It reads Zenodo's public API (https://zenodo.org/api/records/<id>) with no token and a
generic user agent, and sends nothing else. Each record is stored as served, in Zenodo's default JSON and in its
InvenioRDM JSON: the paper record, and the repository record where papers.yaml names one. The deposited file is
stored only after its md5 and size equal the record's. Where the paper is a member of a zip file of the record, the
zip is kept in the ignored cache/<name>/ and the one member whose path ends as papers.yaml says is stored as the
paper's PDF, with member.json: the zip's key and md5, and the member's full path, size, CRC-32 and md5.

Then, where papers.yaml gives the paper's public repository and local.yaml names a local clone of it, the clone's
origin must equal the GitHub address, and release.json stores the tag's commit, with the abstract's source file and
its blob id where papers.yaml names one (git show; nothing is written, checked out or fetched there). A zip member
must be the tag's blob at the same path in the tree. No date of its own is written anywhere.

The archive check: a record papers.yaml ties to a public repository as its archive (a paper's repository record, a
paper record that is itself the repository's deposit, or a record its code section names) must be published and
hold the repository's zip at the ref the repository's page shows, as make fetch-code stored it (tools/repos.py);
otherwise nothing is written. A code section's record is stored in records/code/<repo>/, in both JSONs.

A paper whose page lives on a site of its own (papers.yaml's own_sites section): its record, in both JSONs, and its
page and its site's sitemap, each as served, into records/own_sites/<name>/. The page and the sitemap are read from
this site's own host only (the base's), under the paper's site, with a GET, the generic user agent and no redirect
followed; any other address is refused. Nothing is written unless the page's canonical link is its address, its
citation_doi the record's DOI and its citation_title the record's title, and the sitemap lists the page
(sources.own_site_problems).

    python -I tools/fetch.py [NAME ...]     (every paper, then every code section entry, then every paper on its own
                                             site, when no name is given; a name is any of theirs)
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import repos  # noqa: E402
import sources  # noqa: E402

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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise SystemExit(f"refused: {req.full_url} redirects ({code}) to {newurl}")


_OPENER = urllib.request.build_opener(_NoRedirect)


def get_own(url: str, entry: dict, base: str) -> bytes:
    """A GET of a paper's own site's page or sitemap: on this site's own host, under the paper's site, which is
    under the base; no query, no . or .. and no empty segment; no redirect followed."""
    host = urlsplit(base).netloc
    parts = urlsplit(url)
    segments = parts.path.split("/")[1:]
    if (parts.scheme, parts.netloc) != ("https", host) or not entry["site"].startswith(base) \
            or not url.startswith(entry["site"]) or parts.query or parts.fragment or "#" in url or "?" in url \
            or any(s in (".", "..") for s in segments) or "" in segments[:-1]:
        raise SystemExit(f"refused: {url} is not under {entry['site']} on this site's host {host}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    try:
        with _OPENER.open(request, timeout=120) as response:
            if response.status != 200:
                raise SystemExit(f"{url}: HTTP {response.status}. Nothing written.")
            return response.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{url}: HTTP {e.code}. Nothing written.") from None


def fetch_records(paper: dict, stored: common.Stored) -> None:
    stored.folder.mkdir(parents=True, exist_ok=True)
    served = {}
    records = [(paper["record"], stored.paper, stored.paper_rdm)]
    if paper.get("repository_record"):
        records.append((paper["repository_record"], stored.repository, stored.repository_rdm))
    for doi, default_path, rdm_path in records:
        url = API + common.record_id(doi)
        for accept, path in ((DEFAULT_JSON, default_path), (RDM_JSON, rdm_path)):
            body = get(url, accept)
            record = json.loads(body.decode("utf-8"))
            if record.get("doi", record.get("pids", {}).get("doi", {}).get("identifier")) != doi:
                raise SystemExit(f"{url}: the record served is not {doi}")
            served[path] = body
    record = json.loads(served[stored.paper].decode("utf-8"))
    check_paper_archive(paper, served, stored)
    entry = next((f for f in record["files"] if f["key"] == paper["file"]), None)
    if entry is None:
        raise SystemExit(f"{paper['record']}: no file {paper['file']}")
    url = entry["links"]["self"]
    data = get(url, "*/*")  # the file's content link answers 406 to an Accept of application/pdf
    expected = common.record_md5(record, paper["file"])
    if common.md5(data) != expected or len(data) != entry["size"]:
        raise SystemExit(f"{url}: md5 {common.md5(data)}, {len(data)} bytes; the record has {expected}, "
                         f"{entry['size']} bytes. Nothing written.")
    member = None
    if stored.member:
        pdf, member = read_member(data, paper["file"], stored.member)
    else:
        pdf = data
    for path, body in served.items():
        path.write_bytes(body)
    if member:
        cached = common.cached_file(paper)
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
        stored.member_ids.write_text(json.dumps(member, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"{paper['name']}: {paper['file']} ({len(data)} bytes, md5 {expected}) kept in "
              f"{cached.relative_to(common.ROOT).as_posix()}; its member {member['member']} "
              f"({member['size']} bytes, md5 {member['md5']})")
    stored.pdf.write_bytes(pdf)
    print(f"{paper['name']}: {len(served)} records and {stored.pdf.name} ({len(pdf)} bytes, md5 {common.md5(pdf)})")


def code_ref(name: str) -> str | None:
    """The ref a repository's page shows, from what make fetch-code stored; None where it stored nothing or the
    repository has no release tag."""
    stored = common.StoredCode.of(name)
    if not stored.tags.is_file():
        return None
    chosen = repos.stored_ref(stored)
    return chosen[0] if chosen else None


def check_paper_archive(paper: dict, served: dict[Path, bytes], stored: common.Stored) -> None:
    """Where the paper's public repository has a page, the record the paper ties to it as its archive (its
    repository record, or the paper record where that is the repository's deposit) passes the archive check."""
    account = common.github_account(common.config()["site"]["base"])
    prefix = f"{repos.GITHUB}{account}/"
    if not paper.get("github", "").startswith(prefix):
        return
    name = paper["github"][len(prefix):]
    tag = code_ref(name)
    if tag is None:
        print(f"{paper['name']}: no stored ref of {name} (make fetch-code); its archive is checked when there is")
        return
    if paper.get("repository_record"):
        body = served[stored.repository]
    elif json.loads(served[stored.paper_rdm])["metadata"]["resource_type"]["id"] in sources.DEPOSIT_KINDS:
        body = served[stored.paper]
    else:
        return
    problems = repos.archive_problems(json.loads(body.decode("utf-8")), name, account, tag)
    if problems:
        raise SystemExit(f"{paper['name']}: {'; '.join(problems)}. Nothing written.")
    print(f"{paper['name']}: its record of {name} holds the zip at {tag}")


def fetch_archive(entry: dict, account: str) -> None:
    """A code section entry's archive record, in both JSONs, into records/code/<repo>/, once it passes the archive
    check at the ref make fetch-code stored."""
    stored = common.StoredCode.of(entry["name"])
    tag = code_ref(entry["name"])
    if tag is None:
        raise SystemExit(f"{entry['name']}: no stored ref (make fetch-code first, and a release tag)")
    url = API + common.record_id(entry["archive"])
    served = {}
    for accept, path in ((DEFAULT_JSON, stored.archive), (RDM_JSON, stored.archive_rdm)):
        body = get(url, accept)
        record = json.loads(body.decode("utf-8"))
        if record.get("doi", record.get("pids", {}).get("doi", {}).get("identifier")) != entry["archive"]:
            raise SystemExit(f"{url}: the record served is not {entry['archive']}")
        served[path] = body
    problems = repos.archive_problems(json.loads(served[stored.archive].decode("utf-8")), entry["name"], account, tag)
    rdm = json.loads(served[stored.archive_rdm].decode("utf-8"))
    if rdm.get("status") != "published" or not rdm.get("is_published"):
        problems.append(f"{entry['archive']} is not published (InvenioRDM JSON)")
    if problems:
        raise SystemExit(f"{entry['name']}: {'; '.join(problems)}. Nothing written.")
    for path, body in served.items():
        path.write_bytes(body)
    print(f"{entry['name']}: {entry['archive']} holds the zip at {tag}; both JSONs stored")


def fetch_own_site(entry: dict, base: str) -> None:
    """A paper on its own site: its record in both JSONs from Zenodo, and its page and its site's sitemap from this
    site's own host, into records/own_sites/<name>/, once they tie (sources.own_site_problems)."""
    problems = sources.own_site_entry_problems(entry, base)
    if problems:
        raise SystemExit(f"{'; '.join(problems)}. Nothing written.")
    stored = common.StoredOwnSite.of(entry["name"])
    url = API + common.record_id(entry["record"])
    served = {}
    for accept, path in ((DEFAULT_JSON, stored.paper), (RDM_JSON, stored.paper_rdm)):
        body = get(url, accept)
        record = json.loads(body.decode("utf-8"))
        if record.get("doi", record.get("pids", {}).get("doi", {}).get("identifier")) != entry["record"]:
            raise SystemExit(f"{url}: the record served is not {entry['record']}")
        served[path] = body
    page, sitemap = sources.own_site_urls(entry)
    served[stored.page] = get_own(page, entry, base)
    served[stored.sitemap] = get_own(sitemap, entry, base)
    problems = sources.own_site_problems(entry, json.loads(served[stored.paper].decode("utf-8")),
                                         served[stored.page].decode("utf-8"), served[stored.sitemap])
    if problems:
        raise SystemExit(f"{'; '.join(problems)}. Nothing written.")
    stored.folder.mkdir(parents=True, exist_ok=True)
    for path, body in served.items():
        path.write_bytes(body)
    print(f"{entry['name']}: {entry['record']} in both JSONs; {page} ({len(served[stored.page])} bytes) and "
          f"{sitemap} ({len(served[stored.sitemap])} bytes), tied")


def read_member(data: bytes, key: str, ending: str) -> tuple[bytes, dict]:
    """The one member of the zip whose path ends with `ending`, read as data (zipfile checks its CRC-32)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        found = [i for i in z.infolist() if common.member_matches(i.filename, ending)]
        if len(found) != 1:
            raise SystemExit(f"{key}: {len(found)} members end with {ending}, not one. Nothing written.")
        info = found[0]
        body = z.read(info)
    if common.crc32(body) != f"{info.CRC:08x}":
        raise SystemExit(f"{key}: {info.filename} does not match its CRC-32. Nothing written.")
    return body, {"zip": key, "zip_md5": common.md5(data), "member": info.filename, "size": len(body),
                  "crc32": common.crc32(body), "md5": common.md5(body)}


def git(clone: str, *args: str) -> bytes:
    return subprocess.run(["git", "--no-optional-locks", "-C", clone, *args], capture_output=True,
                          check=True).stdout


def fetch_release(paper: dict, stored: common.Stored, clone: str | None) -> None:
    if not paper.get("github"):
        return
    if not clone:
        print(f"{paper['name']}: no local clone in local.yaml; the stored release is kept")
        return
    origin = git(clone, "config", "--get", "remote.origin.url").decode().strip()
    if origin.removesuffix(".git") != paper["github"]:
        raise SystemExit(f"{paper['name']}: the clone's origin is {origin}, not {paper['github']}")
    tag = paper["tag"]
    commit = git(clone, "rev-parse", "--verify", f"{tag}^{{commit}}").decode().strip()
    ids = {"repository": paper["github"], "tag": tag, "commit": commit}
    if stored.member:
        member = common.load_json(stored.member_ids)["member"]
        path = member.split("/", 1)[1]  # the zip's one top folder is GitHub's name for the tree
        blob = git(clone, "rev-parse", "--verify", f"{tag}:{path}").decode().strip()
        if common.git_blob_id(stored.pdf.read_bytes()) != blob:
            raise SystemExit(f"{paper['name']}: {member} is not {path} at {tag} (blob {blob})")
    source = paper.get("source")
    if source:
        blob = git(clone, "rev-parse", "--verify", f"{tag}:{source['file']}").decode().strip()
        data = git(clone, "cat-file", "blob", blob)
        if common.git_blob_id(data) != blob:
            raise SystemExit(f"{source['file']}: the bytes read are not blob {blob}")
        stored.source.parent.mkdir(parents=True, exist_ok=True)
        stored.source.write_bytes(data)
        ids |= {"file": source["file"], "blob": blob}
    stored.release.write_text(json.dumps(ids, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{paper['name']}: {paper['github']} at {tag} (commit {commit[:7]})"
          + (f", {source['file']} (blob {ids['blob'][:7]})" if source else ""))


def main() -> None:
    settings = common.config()
    clones = common.local_settings().get("clones", {})
    names = sys.argv[1:]
    code = settings.get("code") or []
    own = settings.get("own_sites") or []
    unknown = set(names) - {p["name"] for p in settings["papers"]} - {c["name"] for c in code} - \
        {o["name"] for o in own}
    if unknown:
        raise SystemExit(f"not in papers.yaml: {', '.join(sorted(unknown))}")
    for paper in settings["papers"]:
        if names and paper["name"] not in names:
            continue
        stored = common.Stored.of(paper)
        fetch_records(paper, stored)
        fetch_release(paper, stored, clones.get(paper["name"]))
    account = common.github_account(settings["site"]["base"])
    for entry in code:
        if not names or entry["name"] in names:
            fetch_archive(entry, account)
    for entry in own:
        if not names or entry["name"] in names:
            fetch_own_site(entry, settings["site"]["base"])


if __name__ == "__main__":
    main()
