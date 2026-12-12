"""The public repositories' stored GitHub records: the ref rule, and make fetch-code reading GitHub's API only."""
from __future__ import annotations

import pytest

import common
import fetchcode
import repos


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
