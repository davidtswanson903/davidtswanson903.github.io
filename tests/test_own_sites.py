"""A paper whose page lives on a site of its own (papers.yaml's own_sites): its stored record, page and sitemap tied;
nothing of it made here; make fetch reading this site's own host only; then each check's planted fault, in a copy of
the site or of the records. The publications page, robots.txt and the repository's page are held by test_site.py and
test_code.py, whose checks read the own_sites section too; their faults for such a paper are planted here."""
from __future__ import annotations

import pytest

import build
import common
import fetch
import repocheck
import sitecheck
import sources
from plant import has, planted

SETTINGS = common.config()
BASE = SETTINGS["site"]["base"]
OWN = sitecheck.own_sites(SETTINGS)
IDS = [e["name"] for e in OWN]
FIRST = OWN[0] if OWN else None
PAGED, _ = repocheck.expected_paging(SETTINGS, common.RECORDS)
needs_one = pytest.mark.skipif(FIRST is None, reason="papers.yaml lists no paper on its own site")


def _url(entry: dict) -> str:
    return entry["site"] + entry["page"]


def _record(entry: dict, records=common.RECORDS) -> dict:
    return common.load_json(common.StoredOwnSite.of(entry["name"], records).paper)


@pytest.mark.parametrize("entry", OWN, ids=IDS)
def test_own_site_records(entry):
    """The stored record is the one papers.yaml names, and the stored page and sitemap tie to it."""
    assert sitecheck.own_site_record_problems(entry, SETTINGS) == []


@pytest.mark.parametrize("entry", OWN, ids=IDS)
def test_own_site_tie_at_fetch(entry):
    """make fetch's tie, which make build reads again, passes on the stored bytes, and the entry names its
    repository's site under the base by plain paths."""
    stored = common.StoredOwnSite.of(entry["name"])
    assert sources.own_site_entry_problems(entry, BASE) == []
    assert sources.own_site_problems(entry, _record(entry), stored.page.read_bytes().decode("utf-8"),
                                     stored.sitemap.read_bytes()) == []


def test_nothing_made_here():
    """No page, PDF or citation tag of a paper on its own site, and nothing where its site is served."""
    assert sitecheck.own_site_page_problems(common.SITE, SETTINGS) == []


def test_fetch_reads_this_host_only():
    """make fetch reads a paper's own site on this site's host only, under the paper's site, refusing anything else
    before any request; a redirect is refused, not followed."""
    entry = FIRST or {"name": "x", "site": f"{BASE}x/", "page": "paper/", "sitemap": "sitemap.xml"}
    for url in ("https://example.org/x", "http" + entry["site"][len("https"):], f"{BASE}other/",
                entry["site"] + "../x", entry["site"] + "paper/?q=1", entry["site"] + "a//b",
                "https://evil.example/" + entry["site"]):
        with pytest.raises(SystemExit, match="refused"):
            fetch.get_own(url, entry, BASE)
    with pytest.raises(SystemExit, match="refused"):
        fetch._NoRedirect().redirect_request(type("R", (), {"full_url": entry["site"]})(), None, 301, "", {},
                                             "https://example.org/")


def test_own_site_entry_rule():
    """An own_sites entry whose site is not its repository's under the base, or whose paths are not plain, is
    refused."""
    entry = FIRST or {"name": "x", "site": f"{BASE}x/", "page": "paper/", "sitemap": "sitemap.xml"}
    for key, value, phrase in (("site", f"{BASE}other/", "its repository's site"),
                               ("page", "../paper/", "its page"), ("page", "paper", "its page"),
                               ("sitemap", "maps/", "its sitemap"), ("sitemap", "..", "its sitemap")):
        assert has(sources.own_site_entry_problems(entry | {key: value}, BASE), phrase)


# --------------------------------------------------------------------------------------------- planted faults
@needs_one
def test_plant_stored_page(records_copy):
    """The stored page's canonical link, citation_doi and citation_title, and the stored sitemap's listing of it:
    each changed fails the check and stops the build and the fetch's tie, and passes restored."""
    entry = FIRST
    stored = common.StoredOwnSite.of(entry["name"], records_copy)
    url, record = _url(entry), _record(entry)
    check = lambda: sitecheck.own_site_record_problems(entry, SETTINGS, records_copy)  # noqa: E731
    tie = lambda: sources.own_site_problems(entry, record, stored.page.read_bytes().decode("utf-8"),  # noqa: E731
                                            stored.sitemap.read_bytes())
    assert check() == [] and tie() == []
    for path, old, new, phrase in (
            (stored.page, f'name="citation_doi" content="{record["doi"]}"',
             f'name="citation_doi" content="{record["doi"]}0"', "citation_doi"),
            (stored.page, f'rel="canonical" href="{url}"', f'rel="canonical" href="{entry["site"]}"', "canonical"),
            (stored.page, 'name="citation_title" content="', 'name="citation_title" content="Not ', "citation_title"),
            (stored.sitemap, f"<loc>{url}</loc>", f"<loc>{url}x/</loc>", "sitemap does not list")):
        with planted(path, old, new):
            assert has(check(), phrase), check()
            assert has(tie(), phrase), tie()
            with pytest.raises(ValueError, match=phrase):
                build.files(SETTINGS, records_copy)
    assert check() == [] and tie() == []


@needs_one
def test_plant_robots_own(site_copy, own_sitemaps):
    """robots.txt without the own site's sitemap, naming another, or naming it before this site's fails, and passes
    restored."""
    robots = site_copy / "robots.txt"
    line = f"Sitemap: {FIRST['site']}{FIRST['sitemap']}\n"
    check = lambda: sitecheck.robots_problems(site_copy, BASE, own_sitemaps)  # noqa: E731
    assert check() == []
    with planted(robots, line, ""):
        assert has(check(), f"does not name {FIRST['site']}{FIRST['sitemap']}"), check()
    with planted(robots, line, line + f"Sitemap: {BASE}elsewhere/sitemap.xml\n"):
        assert has(check(), "the sitemap of neither"), check()
    with planted(robots, f"Sitemap: {BASE}sitemap.xml\n" + line, line + f"Sitemap: {BASE}sitemap.xml\n"):
        assert has(check(), "in that order"), check()
    assert check() == []


@needs_one
def test_plant_home_entry(site_copy, settings):
    """The publications page's entry for a paper on its own site linking elsewhere, with another title or another
    date, or missing, fails, and passes restored."""
    home = site_copy / "index.html"
    date = _record(FIRST)["metadata"]["publication_date"]
    check = lambda: sitecheck.home_problems(site_copy, settings)  # noqa: E731
    assert check() == []
    with planted(home, f'<a href="{_url(FIRST)}">', f'<a href="{FIRST["site"]}">'):
        assert has(check(), "the publications page lists"), check()
    with planted(home, f'<a href="{_url(FIRST)}">', f'<a href="{_url(FIRST)}">Not '):
        assert has(check(), "the publications page lists"), check()
    item = next(t for t in home.read_text(encoding="utf-8").splitlines() if _url(FIRST) in t)
    with planted(home, item, item.replace(f", {date}</span>", ", 1999-01-01</span>")):
        assert has(check(), "the publications page lists"), check()
    with planted(home, item + "\n", ""):
        assert has(check(), "the publications page lists"), check()
    assert check() == []


@needs_one
def test_plant_page_made_here(site_copy, settings):
    """A page made under papers/<name>/, a PDF of it, a folder where its own site is served, and a citation tag naming
    its DOI each fail, and pass removed."""
    name, record = FIRST["name"], _record(FIRST)
    check = lambda: sitecheck.own_site_page_problems(site_copy, settings)  # noqa: E731
    assert check() == []
    for made, phrase in ((site_copy / "papers" / name / "index.html", f"papers/{name}/ exists"),
                         (site_copy / "papers" / "x" / f"{name}.pdf", f"is a PDF of {name}"),
                         (site_copy / name / "index.html", f"where {name}'s own site is served")):
        made.parent.mkdir(parents=True)
        made.write_text("<!DOCTYPE html>\n", encoding="utf-8")
        assert has(check(), phrase), check()
        made.unlink()
        made.parent.rmdir()
        assert check() == []
    with planted(site_copy / "index.html", '<meta charset="utf-8">',
                 f'<meta charset="utf-8">\n<meta name="citation_doi" content="{record["doi"]}">'):
        assert has(check(), "a citation_doi tag names"), check()
    assert check() == []


@needs_one
def test_plant_repository_page(site_copy):
    """The repository's page listing its paper on its own site: the Papers entry linking elsewhere, and the JSON-LD's
    subjectOf naming another address, each fail, and pass restored."""
    name = FIRST["name"]
    if name not in PAGED:
        pytest.skip(f"{name} has no page")
    page = site_copy / "code" / name / "index.html"
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS)  # noqa: E731
    assert check() == []
    with planted(page, f'<p class="paper"><a href="{_url(FIRST)}">', f'<p class="paper"><a href="{FIRST["site"]}">'):
        assert has(check(), f"{name}: the papers"), check()
    with planted(page, f'"@id": "{_url(FIRST)}"', f'"@id": "{FIRST["site"]}"'):
        assert has(check(), "JSON-LD subjectOf"), check()
    assert check() == []
