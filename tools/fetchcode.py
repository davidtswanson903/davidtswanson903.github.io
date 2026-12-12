"""make fetch-code: the account's public repositories, from GitHub's public REST API, into records/code/.

It reads https://api.github.com/ only, with no token and the site's generic user agent, and sends nothing else; any
other address, and any redirect, is refused. The account is the one whose user site papers.yaml's base is. Each
response is stored byte for byte as served, but for the ref's commit, whose author's and committer's emails are stored
as null (redact; the site reads the commit's sha, date and tree only):

- records/code/repos.json: GET /users/<account>/repos?type=owner&per_page=100, the account's public repositories;
- for each but the site's own, records/code/<repo>/: the repository (GET /repos/<account>/<repo>), its releases and
  its tags (per_page=100); and where it has a release tag (tools/repos.py's ref rule), the ref's commit
  (git/commits/<sha>, the tag's commit), the commit's tree (git/trees/<sha>?recursive=1) and the README as GitHub
  renders it at the ref (readme?ref=<ref>, application/vnd.github.html+json).

A repository's files are written together once all of its requests have succeeded; a repository with no release tag
keeps only the first three. The unauthenticated API allows 60 requests an hour: the fetch reads what remains first
(GET /rate_limit, which does not count), stops before starting what it could not finish, and stops if a response
says the limit is reached. Every response is data; nothing fetched is run.

    python -I tools/fetchcode.py [REPO ...]     (every public repository when no name is given; with names, the
                                                 stored list is kept and only those repositories are fetched)
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import repos  # noqa: E402

USER_AGENT = "scholar-site-fetch/0.1"
HOST = "api.github.com"
API = f"https://{HOST}/"
JSON = "application/vnd.github+json"
HTML = "application/vnd.github.html+json"
PER_PAGE = 100
PER_REPOSITORY = 6  # repository, releases, tags, commit, tree, README


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise SystemExit(f"refused: {req.full_url} redirects ({code}) to {newurl}")


_OPENER = urllib.request.build_opener(_NoRedirect)


class Client:
    """GET under https://api.github.com/ only, counting the requests and reading the rate limit's headers."""

    def __init__(self) -> None:
        self.spent = 0
        self.remaining: int | None = None
        self.reset: str | None = None

    def get(self, path: str, accept: str = JSON, counts: bool = True) -> bytes:
        url = API + path
        parts = urlsplit(url)
        if (parts.scheme, parts.netloc) != ("https", HOST) or "//" in parts.path or ".." in parts.path.split("/"):
            raise SystemExit(f"refused: {url} is not under {API}")
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept,
                                                       "X-GitHub-Api-Version": "2022-11-28"})
        if counts and self.remaining is not None and self.remaining < 1:
            raise SystemExit(f"stopped: the rate limit is reached; it resets at {self.reset}")
        try:
            with _OPENER.open(request, timeout=120) as response:
                body = response.read()
                status, headers = response.status, response.headers
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
                raise SystemExit(f"stopped by the rate limit at {url} after {self.spent} requests; it resets at "
                                 f"{e.headers.get('X-RateLimit-Reset')} (Unix time). Nothing more written.")
            raise SystemExit(f"{url}: HTTP {e.code}. Nothing more written.")
        if counts:
            self.spent += 1
        if headers.get("X-RateLimit-Remaining") is not None and counts:
            self.remaining = int(headers["X-RateLimit-Remaining"])
            self.reset = headers.get("X-RateLimit-Reset")
        if status != 200:
            raise SystemExit(f"{url}: HTTP {status}. Nothing more written.")
        return body

    def core_remaining(self) -> int:
        """What the core limit leaves, from GET /rate_limit, which does not count against it."""
        limits = json.loads(self.get("rate_limit", counts=False))
        core = limits["resources"]["core"]
        self.remaining, self.reset = core["remaining"], str(core["reset"])
        return core["remaining"]


def _list(body: bytes, what: str) -> list:
    items = json.loads(body.decode("utf-8"))
    if not isinstance(items, list):
        raise SystemExit(f"{what}: not a list")
    if len(items) >= PER_PAGE:
        raise SystemExit(f"{what}: {len(items)} entries fill a page; the fetch reads one page only")
    return items


def redact(body: bytes) -> bytes:
    """A commit as GitHub's API served it, with its author's and committer's emails set to null, so that no stored
    record holds anyone's address; written compact, in UTF-8 and in the served key order, as GitHub serves it."""
    commit = json.loads(body.decode("utf-8"))
    for who in ("author", "committer"):
        commit[who]["email"] = None
    return json.dumps(commit, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def fetch_repository(client: Client, account: str, name: str) -> dict[Path, bytes]:
    """Every stored file of one repository, by path, read but not yet written."""
    stored = common.StoredCode.of(name)
    base = f"repos/{quote(account)}/{quote(name)}"
    out = {stored.repository: client.get(base)}
    repository = json.loads(out[stored.repository].decode("utf-8"))
    if repository["name"] != name or repository["owner"]["login"] != account or repository["private"]:
        raise SystemExit(f"{base}: the repository served is not {account}/{name}, public")
    out[stored.releases] = client.get(f"{base}/releases?per_page={PER_PAGE}")
    out[stored.tags] = client.get(f"{base}/tags?per_page={PER_PAGE}")
    releases = _list(out[stored.releases], f"{name}'s releases")
    tags = _list(out[stored.tags], f"{name}'s tags")
    chosen = repos.ref(releases, tags)
    if chosen is None:
        print(f"{name}: {repos.NO_RELEASE_TAG}; not paged")
        return out
    tag, kind = chosen
    found = [t for t in tags if t["name"] == tag]
    if len(found) != 1:
        raise SystemExit(f"{name}: the {kind} {tag} is not one of its tags")
    sha = found[0]["commit"]["sha"]
    out[stored.commit] = redact(client.get(f"{base}/git/commits/{sha}"))
    commit = json.loads(out[stored.commit].decode("utf-8"))
    if commit["sha"] != sha:
        raise SystemExit(f"{name}: the commit served is not {sha}")
    out[stored.tree] = client.get(f"{base}/git/trees/{commit['tree']['sha']}?recursive=1")
    tree = json.loads(out[stored.tree].decode("utf-8"))
    if tree["sha"] != commit["tree"]["sha"] or tree["truncated"]:
        raise SystemExit(f"{name}: the tree served is not {commit['tree']['sha']} whole")
    out[stored.readme] = client.get(f"{base}/readme?ref={quote(tag, safe='')}", accept=HTML)
    blobs = sum(1 for e in tree["tree"] if e["type"] == "blob")
    print(f"{name}: {kind} {tag}, commit {sha[:7]} of {commit['committer']['date']}, {blobs} files, README "
          f"{len(out[stored.readme])} bytes")
    return out


def write(files: dict[Path, bytes], stored: common.StoredCode) -> None:
    stored.folder.mkdir(parents=True, exist_ok=True)
    for path in stored.github_files:
        if path in files:
            path.write_bytes(files[path])
        elif path.exists():
            path.unlink()  # a repository that lost its release tag keeps no stale ref


def main() -> None:
    settings = common.config()
    account = common.github_account(settings["site"]["base"])
    itself = common.site_repository(settings["site"]["base"])
    names = sys.argv[1:]
    client = Client()
    remaining = client.core_remaining()
    print(f"GitHub's API: {remaining} requests remain this hour (resets at {client.reset}, Unix time)")
    listing = common.StoredCode.listing()
    if names:
        if not listing.is_file():
            raise SystemExit("no stored list of repositories; run make fetch-code without names first")
        listed = json.loads(listing.read_bytes().decode("utf-8"))
    else:
        if remaining < 1:
            raise SystemExit("stopped: no request remains this hour")
        body = client.get(f"users/{quote(account)}/repos?type=owner&per_page={PER_PAGE}")
        listed = _list(body, f"{account}'s repositories")
        if any(r["owner"]["login"] != account or r["private"] for r in listed):
            raise SystemExit(f"{account}'s list holds a repository not the account's own and public")
        listing.parent.mkdir(parents=True, exist_ok=True)
        listing.write_bytes(body)
    available = {r["name"] for r in listed}
    unknown = set(names) - available
    if unknown:
        raise SystemExit(f"not in the stored list: {', '.join(sorted(unknown))}")
    chosen = sorted(n for n in (names or available) if n != itself)
    if listing.name in chosen:
        raise SystemExit(f"a repository named {listing.name} would clash with the stored list")
    need = PER_REPOSITORY * len(chosen)
    if client.remaining is not None and client.remaining < need:
        raise SystemExit(f"stopped: {len(chosen)} repositories may need {need} requests, and {client.remaining} "
                         f"remain until {client.reset} (Unix time); fetch fewer by name, or wait")
    for name in chosen:
        files = fetch_repository(client, account, name)
        write(files, common.StoredCode.of(name))
    print(f"{client.spent} requests spent; {client.remaining} remain this hour")


if __name__ == "__main__":
    main()
