"""A public repository as the build reads it from its stored GitHub records (records/code/<repo>/).

- The ref: the tag of the repository's latest GitHub release (not a draft or a prerelease; the latest by created_at,
  as GitHub's own "latest release" is); failing that, its highest version tag (v1.2.3 or 1.2.3, compared as numbers).
  A repository with neither is not paged, for the reason "no release tag": a page shows a release, not a moving
  branch. The site's own repository is never paged.
- The archive: the Zenodo record that papers.yaml ties to the repository, which must be published and hold the
  repository's zip at the ref (`archive_problems`): a paper's repository record, a paper record that is itself the
  repository's deposit, or the record papers.yaml's code section names.
"""
from __future__ import annotations

import re

import common

VERSION_TAG = re.compile(r"^v?(\d+(?:\.\d+)*)$")
NO_RELEASE_TAG = "no release tag"
SITE_ITSELF = "the site's own repository"
GITHUB = "https://github.com/"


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
