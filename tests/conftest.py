from __future__ import annotations

import shutil
from pathlib import Path

import pytest

import common
import repocheck
import sitecheck


@pytest.fixture(scope="session")
def settings() -> dict:
    return common.config()


@pytest.fixture(scope="session")
def base(settings) -> str:
    return settings["site"]["base"]


@pytest.fixture(scope="session")
def others(settings) -> tuple[str, ...]:
    """The sites under the base that are not this one: each paper's own site."""
    return sitecheck.elsewhere(settings)


@pytest.fixture(scope="session")
def own_sitemaps(settings) -> list[str]:
    """The sitemaps robots.txt names after this site's: each paper's own site's, in name order."""
    return sitecheck.own_sitemaps(settings)


@pytest.fixture(scope="session")
def owner(settings) -> str:
    return sitecheck.owner_display(settings, common.RECORDS)


@pytest.fixture(scope="session")
def dates(settings, base) -> dict[str, str]:
    """Each paper page's address and its record's publication date; each repository page's and its ref's date."""
    papers = {f"{base}papers/{e['name']}/": common.load_json(common.Stored.of(e).paper)["metadata"]["publication_date"]
              for e in settings["papers"]}
    return papers | repocheck.code_dates(settings, base)


@pytest.fixture
def site_copy(tmp_path: Path) -> Path:
    """A copy of the committed site/, to plant faults in."""
    copy = tmp_path / "site"
    shutil.copytree(common.SITE, copy)
    return copy


@pytest.fixture
def records_copy(tmp_path: Path) -> Path:
    copy = tmp_path / "records"
    shutil.copytree(common.RECORDS, copy)
    return copy
