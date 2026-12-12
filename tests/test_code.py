"""The public repositories' stored GitHub records: the ref rule, make fetch-code reading GitHub's API only, and the
archive check on the records papers.yaml ties to a repository."""
from __future__ import annotations

import pytest

import common
import fetch
import fetchcode
import repos
from plant import has, planted

SETTINGS = common.config()
ACCOUNT = common.github_account(SETTINGS["site"]["base"])


def test_ref_rule():
    """The latest release's tag, by created_at, drafts and prereleases aside; else the highest version tag, compared
    as numbers; else none."""
    def release(tag, when, draft=False, pre=False):
        return {"tag_name": tag, "created_at": when, "draft": draft, "prerelease": pre}

    tags = [{"name": n} for n in ("v1.9.0", "v1.10.0", "latest", "v2.0.0-rc1")]
    assert repos.ref([release("v1.0.0", "2026-01-01T00:00:00Z"), release("v0.9.0", "2026-02-01T00:00:00Z"),
                      release("v3.0.0", "2026-03-01T00:00:00Z", pre=True)], tags) == ("v0.9.0", "release")
    assert repos.ref([release("v3.0.0", "2026-03-01T00:00:00Z", draft=True)], tags) == ("v1.10.0", "tag")
    assert repos.ref([], [{"name": "latest"}, {"name": "v2.0.0-rc1"}]) is None


def test_stored_records_tie():
    """Each listed repository with a release tag has its commit at the tag, the commit's tree, whole, and a README."""
    for entry in common.load_json(common.StoredCode.listing()):
        stored = common.StoredCode.of(entry["name"])
        if not stored.tags.is_file() or repos.stored_ref(stored) is None:
            continue
        tag = repos.stored_ref(stored)[0]
        commit, tree = common.load_json(stored.commit), common.load_json(stored.tree)
        assert [t["commit"]["sha"] for t in common.load_json(stored.tags) if t["name"] == tag] == [commit["sha"]]
        assert tree["sha"] == commit["tree"]["sha"] and not tree["truncated"]
        assert stored.readme.is_file()


def test_fetch_refuses_other_addresses():
    """make fetch-code reads https://api.github.com/ only: a path that would leave it is refused before any
    request."""
    for path in ("/evil.example/x", "repos/../../x", "//evil.example/"):
        with pytest.raises(SystemExit, match="refused"):
            fetchcode.Client().get(path)


@pytest.mark.parametrize("entry", SETTINGS.get("code") or [], ids=lambda e: e["name"])
def test_code_section_archive(entry):
    """A record the code section names is stored, and holds the repository's zip at its ref, published."""
    stored = common.StoredCode.of(entry["name"])
    record = common.load_json(stored.archive)
    assert record["doi"] == entry["archive"] == common.load_json(stored.archive_rdm)["pids"]["doi"]["identifier"]
    assert repos.archive_problems(record, entry["name"], ACCOUNT, repos.stored_ref(stored)[0]) == []


def test_plant_archive_at_fetch(records_copy):
    """make fetch's archive check on a paper's repository record, as served: the stored record passes, and one
    holding another zip, or not published, stops the fetch."""
    entry = next(e for e in SETTINGS["papers"] if e.get("repository_record"))
    stored = common.Stored.of(entry, records_copy)
    served = {path: path.read_bytes() for path in (stored.paper, stored.paper_rdm, stored.repository)}
    fetch.check_paper_archive(entry, served, stored)
    key = next(f["key"] for f in common.load_json(stored.repository)["files"])
    for old, new, phrase in ((f'"key": "{key}"', '"key": "other.zip"', "holds no zip"),
                             ('"status": "published"', '"status": "draft"', "is not published")):
        with planted(stored.repository, old, new):
            served[stored.repository] = stored.repository.read_bytes()
            with pytest.raises(SystemExit) as stop:
                fetch.check_paper_archive(entry, served, stored)
            assert has([str(stop.value)], phrase)
    served[stored.repository] = stored.repository.read_bytes()
    fetch.check_paper_archive(entry, served, stored)
