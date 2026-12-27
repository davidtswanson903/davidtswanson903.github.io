"""The site as a whole: links, sitemap, robots.txt, no script, no noindex, site/ current, two builds the same bytes;
then each check's planted fault in a copy of the site."""
from __future__ import annotations

import build
import common
import sitecheck
from plant import PAPERS, has, planted


def test_links(base, others):
    assert sitecheck.link_problems(common.SITE, base, others) == []


def test_sitemap(base, dates):
    assert sitecheck.sitemap_problems(common.SITE, base, dates) == []


def test_robots(base, own_sitemaps):
    assert sitecheck.robots_problems(common.SITE, base, own_sitemaps) == []


def test_no_script():
    assert sitecheck.script_problems(common.SITE) == []


def test_no_noindex():
    assert sitecheck.noindex_problems(common.SITE) == []


def test_reachable_from_home(settings):
    """Every page is one plain link from the publications page, newest first, then by title."""
    assert sitecheck.home_problems(common.SITE, settings) == []


def test_site_is_current(tmp_path):
    """The committed site/ is what make build writes now."""
    build.build(tmp_path / "fresh")
    assert sitecheck.tree_differences(common.SITE, tmp_path / "fresh") == []


def test_two_builds_identical(tmp_path):
    build.build(tmp_path / "one")
    build.build(tmp_path / "two")
    assert sitecheck.tree_differences(tmp_path / "one", tmp_path / "two") == []


def test_plant_dead_link(site_copy, base, others):
    name = PAPERS[0]["name"]
    with planted(site_copy / "index.html", f'href="/papers/{name}/"', 'href="/papers/missing/"'):
        assert has(sitecheck.link_problems(site_copy, base, others), "/papers/missing/ names no file")
    with planted(site_copy / "papers" / name / "index.html", f'href="{name}.pdf"', 'href="missing.pdf"'):
        assert has(sitecheck.link_problems(site_copy, base, others), "missing.pdf names no file")
    with planted(site_copy / "index.html", f'href="/papers/{name}/"', f'href="{base}missing/"'):
        assert has(sitecheck.link_problems(site_copy, base, others), f"{base}missing/ names no file")
    assert sitecheck.link_problems(site_copy, base, others) == []


def test_plant_home_order(site_copy, settings):
    """Two entries of the publications page swapped fail, and pass restored."""
    home = site_copy / "index.html"
    items = [line for line in home.read_text(encoding="utf-8").splitlines() if line.startswith("<li>")]
    assert len(items) > 1
    with planted(home, items[0] + "\n" + items[1], items[1] + "\n" + items[0]):
        assert has(sitecheck.home_problems(site_copy, settings), "the publications page links")
    assert sitecheck.home_problems(site_copy, settings) == []


def test_plant_page_not_in_sitemap(site_copy, base, dates):
    name = PAPERS[0]["name"]
    line = next(l for l in (site_copy / "sitemap.xml").read_text(encoding="utf-8").splitlines()
                if f"papers/{name}/" in l)
    with planted(site_copy / "sitemap.xml", line + "\n", ""):
        assert has(sitecheck.sitemap_problems(site_copy, base, dates), "is not in the sitemap")
    assert sitecheck.sitemap_problems(site_copy, base, dates) == []


def test_plant_lastmod_not_a_record_date(site_copy, base, dates):
    with planted(site_copy / "sitemap.xml", "<lastmod>", "<lastmod>1"):
        assert has(sitecheck.sitemap_problems(site_copy, base, dates), "is not its record's date")
    with planted(site_copy / "sitemap.xml", f"<loc>{base}</loc>", f"<loc>{base}</loc><lastmod>2026-12-11</lastmod>"):
        assert has(sitecheck.sitemap_problems(site_copy, base, dates), "is not its record's date")
    assert sitecheck.sitemap_problems(site_copy, base, dates) == []


def test_plant_robots(site_copy, base, own_sitemaps):
    robots = site_copy / "robots.txt"
    check = lambda: sitecheck.robots_problems(site_copy, base, own_sitemaps)  # noqa: E731
    with planted(robots, "Allow: /", "Disallow: /"):
        assert has(check(), "disallows /")
    with planted(robots, "User-agent: *\nAllow: /", "User-agent: Googlebot\nDisallow: /papers/"):
        assert has(check(), "disallows /papers/")
    with planted(robots, f"Sitemap: {base}sitemap.xml\n", ""):
        assert has(check(), f"does not name {base}sitemap.xml"), check()
    assert check() == []


def test_plant_script(site_copy):
    home = site_copy / "index.html"
    with planted(home, "</main>", "<script>document.title = 'x';</script>\n</main>"):
        assert has(sitecheck.script_problems(site_copy), "a script element")
    with planted(home, "<main>", '<main onclick="x()">'):
        assert has(sitecheck.script_problems(site_copy), "an event handler")
    with planted(home, 'href="/style.css"', 'href="https://fonts.example.org/x.css"'):
        assert has(sitecheck.script_problems(site_copy), "from off the site")
    assert sitecheck.script_problems(site_copy) == []


def test_plant_noindex_on_home(site_copy):
    with planted(site_copy / "index.html", '<meta charset="utf-8">',
                 '<meta charset="utf-8">\n<meta name="googlebot" content="noindex">'):
        assert has(sitecheck.noindex_problems(site_copy), "noindex")
    assert sitecheck.noindex_problems(site_copy) == []


def test_plant_site_not_current(site_copy, tmp_path):
    build.build(tmp_path / "fresh")
    with planted(site_copy / "style.css", "max-width: 42rem", "max-width: 43rem"):
        assert has(sitecheck.tree_differences(site_copy, tmp_path / "fresh"), "differs: style.css")
    assert sitecheck.tree_differences(site_copy, tmp_path / "fresh") == []


def test_plant_builds_differ(tmp_path):
    build.build(tmp_path / "one")
    build.build(tmp_path / "two")
    with planted(tmp_path / "two" / "sitemap.xml", "<urlset", "<urlset "):
        assert has(sitecheck.tree_differences(tmp_path / "one", tmp_path / "two"), "differs: sitemap.xml")
    assert sitecheck.tree_differences(tmp_path / "one", tmp_path / "two") == []
