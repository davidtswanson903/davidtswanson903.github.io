"""The repositories' pages against their stored GitHub and Zenodo records: every public repository paged or reasoned,
each page's fields, README and file list, the archive check, the home page and the paper pages' links; the ref
rule, the README's links, and make fetch-code reading GitHub's API only; then each check's planted fault in a copy of
the site or of the records."""
from __future__ import annotations

import json
import re
from html import escape, unescape

import pytest

import build
import common
import fetch
import fetchcode
import repocheck
import repos
from plant import has, planted

SETTINGS = common.config()
ACCOUNT = common.github_account(SETTINGS["site"]["base"])
PAGED, REASONS = repocheck.expected_paging(SETTINGS, common.RECORDS)
NAMES = sorted(PAGED)
WITH_IMAGE = next(n for n in NAMES if b"<img" in common.StoredCode.of(n).readme.read_bytes())
WITH_MATH = next((n for n in NAMES if b"<math-renderer" in common.StoredCode.of(n).readme.read_bytes()), None)
WITH_ARCHIVE = next(e["name"] for e in SETTINGS.get("code") or [])
UNPAGED = next(n for n, reason in REASONS.items() if reason == repos.NO_RELEASE_TAG) if \
    repos.NO_RELEASE_TAG in REASONS.values() else None


def test_every_repository_paged_or_reasoned():
    assert repocheck.paging_problems(common.SITE, SETTINGS) == []
    assert repocheck.unknown_code_entries(SETTINGS) == []


def test_reasons_are_the_rule(settings):
    """The build's unpaged repositories and their reasons are the check's, each from the rule."""
    assert repos.unpaged(settings) == REASONS
    assert set(REASONS.values()) <= {repos.NO_RELEASE_TAG, repos.SITE_ITSELF}


@pytest.mark.parametrize("name", NAMES)
def test_code_records(name):
    assert repocheck.source_problems(name, SETTINGS, common.RECORDS) == []
    assert repocheck.archive_problems(name, SETTINGS) == []


@pytest.mark.parametrize("name", NAMES)
def test_code_page(name):
    assert repocheck.page_problems(common.SITE, name, SETTINGS) == []


def test_home_and_paper_pages_link_the_code_pages():
    assert repocheck.home_problems(common.SITE, SETTINGS) == []
    assert repocheck.paper_link_problems(common.SITE, SETTINGS) == []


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


def test_readme_links_and_images():
    """A relative link becomes the GitHub address at the ref of the file (blob) or folder (tree) it names, a place
    in the README the README's address; an image becomes its alt text in a link to the file, or in the link it sits
    in; a link naming nothing at the ref, or leaving the repository, stops the build."""
    github, paths = "https://github.com/o/r", {"README.md": "blob", "docs": "tree", "docs/a b.md": "blob"}
    link = repos.resolver(github, "v1.0.0", "README.md", paths)
    page = repos.reduce_readme(
        '<div id="readme" class="md" data-path="README.md"><article class="markdown-body">'
        '<p dir="auto"><a href="docs/a%20b.md#x">a</a> <a href="docs/">d</a> <a href="#top">t</a> '
        '<img src="docs/a%20b.md" alt="pic"> <a href="https://example.org/"><img src="https://camo.example/1" '
        'alt="badge"></a></p></article></div>', link)
    assert page == ('<p><a href="https://github.com/o/r/blob/v1.0.0/docs/a%20b.md#x">a</a> '
                    '<a href="https://github.com/o/r/tree/v1.0.0/docs">d</a> '
                    '<a href="https://github.com/o/r/blob/v1.0.0/README.md#top">t</a> '
                    '<a href="https://github.com/o/r/blob/v1.0.0/docs/a%20b.md">pic</a> '
                    '<a href="https://example.org/">badge</a></p>')
    for bad in ("missing.md", "../outside.md", "javascript:alert(1)"):
        with pytest.raises(ValueError):
            link(bad)


def test_readme_math():
    """GitHub's math-renderer is carried as code holding its text as stored, the TeX source with its delimiters,
    every attribute dropped; a formula holding an element the page does not carry still stops the build."""
    link = repos.resolver("https://github.com/o/r", "v1.0.0", "README.md", {"README.md": "blob"})
    math = '<math-renderer class="js-inline-math" style="display: inline-block" data-run-id="1">{}</math-renderer>'
    page = repos.reduce_readme('<div id="readme" class="md" data-path="README.md"><p dir="auto">so '
                               + math.format("$a &lt; b^{2}$") + ", and</p></div>", link)
    assert page == "<p>so <code>$a &lt; b^{2}$</code>, and</p>"
    with pytest.raises(ValueError, match="<span> is not carried"):
        repos.reduce_readme('<div id="readme" class="md" data-path="README.md"><p>'
                            + math.format("<span>$a$</span>") + "</p></div>", link)


def test_fetch_refuses_other_addresses():
    """make fetch-code reads https://api.github.com/ only: a path that would leave it is refused before any
    request."""
    for path in ("/evil.example/x", "repos/../../x", "//evil.example/"):
        with pytest.raises(SystemExit, match="refused"):
            fetchcode.Client().get(path)


def test_no_email_stored():
    """No stored record and no built file holds an email address but GitHub's own, and each stored commit's two
    emails are null."""
    assert repocheck.email_problems(common.RECORDS, common.SITE) == []


def test_redact_nulls_the_emails_only():
    """make fetch-code's redaction of a commit as served: its two emails become null, and every other byte stays."""
    who = {"name": "N", "email": "someone@example.org", "date": "2026-01-01T00:00:00Z"}
    served = json.dumps({"sha": "0" * 40, "author": who, "committer": who, "message": "café/\"x\""},
                        ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    assert fetchcode.redact(served) == served.replace(b'"someone@example.org"', b"null")


# --------------------------------------------------------------------------------------------- planted faults
def _page(site, name):
    return site / "code" / name / "index.html"


def test_plant_script_in_stored_readme(records_copy, site_copy):
    """A script element in a stored README stops the build, and the committed page no longer has the stored
    README's words; a script on a page's README fails; each passes restored."""
    name = NAMES[0]
    readme = common.StoredCode.of(name, records_copy).readme
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS, records_copy)  # noqa: E731
    assert check() == []
    with planted(readme, '<p dir="auto">', '<script>alert(1)</script><p dir="auto">'):
        with pytest.raises(ValueError, match="<script> is not carried"):
            build.files(SETTINGS, records_copy)
        assert has(check(), "the README's words are not the stored README's"), check()
    with planted(_page(site_copy, name), '<div id="readme">\n', '<div id="readme">\n<script>alert(1)</script>'):
        assert has(check(), "a script element <script>"), check()
    assert check() == []


def test_plant_image(site_copy):
    """An image on a page's README fails, as an image and for its attributes, and passes restored."""
    name = NAMES[0]
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS)  # noqa: E731
    with planted(_page(site_copy, name), '<div id="readme">\n',
                 '<div id="readme">\n<img src="https://example.org/x.png" alt="">'):
        assert has(check(), "an image <img>") and has(check(), "<img> carries src"), check()
    assert check() == []


def test_plant_relative_link(site_copy):
    """A README link left relative fails, and passes restored."""
    name = WITH_IMAGE
    page = _page(site_copy, name)
    raw = repocheck.StoredReadme(common.StoredCode.of(name).readme.read_text(encoding="utf-8")).links_kept
    relative = next(h for h in raw if not h.startswith(("http:", "https:", "mailto:")))
    tag = PAGED[name][0]
    absolute = f'href="https://github.com/{repocheck.account(SETTINGS)}/{name}/blob/{tag}/{relative}"'
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS)  # noqa: E731
    with planted(page, absolute, f'href="{relative}"'):
        assert has(check(), f"a relative link {relative}") and has(check(), "the README's links are not"), check()
    assert check() == []


def test_plant_formula(site_copy):
    """A formula's text changed on a page, the code that carries a README's math-renderer, fails the README's words
    check, and passes restored."""
    if WITH_MATH is None:
        pytest.skip("no stored README holds a formula")
    name = WITH_MATH
    readme = common.StoredCode.of(name).readme.read_text(encoding="utf-8")
    formula = unescape(re.search(r"<math-renderer[^>]*>([^<]*)</math-renderer>", readme).group(1))
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS)  # noqa: E731
    assert check() == []
    altered = formula[:-1] + " + 2" + formula[-1]  # a term added before the closing delimiter
    with planted(_page(site_copy, name), f"<code>{escape(formula, quote=False)}</code>",
                 f"<code>{escape(altered, quote=False)}</code>"):
        assert has(check(), "the README's words are not the stored README's"), check()
    assert check() == []


def test_plant_file_missing(site_copy):
    """A file missing from the list fails, and passes restored."""
    name = NAMES[0]
    page = _page(site_copy, name)
    line = next(t for t in page.read_text(encoding="utf-8").split('<div id="files">', 1)[1].splitlines()
                if t.startswith("<li>"))
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS)  # noqa: E731
    with planted(page, line + "\n", ""):
        assert has(check(), "the file list is not"), check()
    assert check() == []


def test_plant_unreasoned(records_copy, site_copy):
    """A public repository neither paged nor reasoned fails: one given a release tag but no page, and a paged one
    whose page is gone; each passes restored."""
    check = lambda records=common.RECORDS: repocheck.paging_problems(site_copy, SETTINGS, records)  # noqa: E731
    if UNPAGED:
        tags = common.StoredCode.of(UNPAGED, records_copy).tags
        assert check(records_copy) == []
        with planted(tags, b"[]", json.dumps([{"name": "v9.9.9", "commit": {"sha": "0" * 40}}]).encode()):
            assert has(check(records_copy), f"{UNPAGED} is neither paged nor reasoned"), check(records_copy)
        assert check(records_copy) == []
    page = _page(site_copy, NAMES[0])
    original = page.read_bytes()
    page.unlink()
    assert has(check(), f"{NAMES[0]} is neither paged nor reasoned")
    page.write_bytes(original)
    assert check() == []


def test_plant_archive_without_zip(records_copy):
    """A DOI whose record holds no zip of the repository at the ref fails the check and stops the build; a record
    not published fails too; each passes restored."""
    name = WITH_ARCHIVE
    stored = common.StoredCode.of(name, records_copy)
    key = next(f["key"] for f in common.load_json(stored.archive)["files"])
    check = lambda: repocheck.archive_problems(name, SETTINGS, records_copy)  # noqa: E731
    assert check() == []
    with planted(stored.archive, f'"key": "{key}"', '"key": "other.zip"'):
        assert has(check(), "holds no zip"), check()
        with pytest.raises(ValueError, match="holds no zip"):
            build.files(SETTINGS, records_copy)
    with planted(stored.archive, '"status": "published"', '"status": "draft"'):
        assert has(check(), "is not published"), check()
    assert check() == []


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


PAGE_PLANTS = {
    "a citation tag": ('<meta property="og:type"', '<meta name="citation_title" content="x">\n<meta property="og:type"',
                       "a citation_title tag"),
    "a ref line not the records'": ('<p class="meta">', '<p class="meta">Branch main, ', "the ref line is not"),
    "a README word altered": ('<div id="readme">\n<h2>', '<div id="readme">\n<h2>Altered ', "the README's words"),
    "a second h1": ('<div id="readme">\n', '<div id="readme">\n<h1>x</h1>', "an element <h1>"),
    "the JSON-LD's version": ('"version": "', '"version": "x', "JSON-LD version"),
    "a JSON-LD property no source gives": ('"@type": "SoftwareSourceCode",',
                                           '"@type": "SoftwareSourceCode",\n  "citation": "x",', "JSON-LD carries"),
    "an attribute kept": ('<div id="readme">\n<h2>', '<div id="readme">\n<h2 id="x">', "<h2> carries id"),
}


@pytest.mark.parametrize("plant", PAGE_PLANTS, ids=list(PAGE_PLANTS))
def test_plant_code_page(site_copy, plant):
    name = NAMES[0]
    old, new, phrase = PAGE_PLANTS[plant]
    check = lambda: repocheck.page_problems(site_copy, name, SETTINGS)  # noqa: E731
    assert check() == []
    with planted(_page(site_copy, name), old, new):
        assert has(check(), phrase), check()
    assert check() == []


def test_plant_links_elsewhere(site_copy):
    """The home page missing a repository, and a paper page missing its repository's page, each fail and pass
    restored."""
    name = NAMES[0]
    with planted(site_copy / "index.html", f'<li><a href="/code/{name}/">', '<li><a href="/code/missing/">'):
        assert has(repocheck.home_problems(site_copy, SETTINGS), "Code section")
    paper = next(e["name"] for e in SETTINGS["papers"] if e.get("github", "").endswith("/" + name))
    with planted(site_copy / "papers" / paper / "index.html", f' · <a href="/code/{name}/">Files and README</a>', ""):
        assert has(repocheck.paper_link_problems(site_copy, SETTINGS), f"{paper}: its page links")
    assert repocheck.home_problems(site_copy, SETTINGS) == []
    assert repocheck.paper_link_problems(site_copy, SETTINGS) == []


def test_plant_email(records_copy, site_copy):
    """An address in a stored commit, and one on a page, each fail the check, which never prints the address; each
    passes restored."""
    name = NAMES[0]
    commit = common.StoredCode.of(name, records_copy).commit
    check = lambda: repocheck.email_problems(records_copy, site_copy)  # noqa: E731
    assert check() == []
    with planted(commit, '"email":null', '"email":"someone@example.org"'):
        assert has(check(), "holds 1 email address not GitHub's"), check()
        assert has(check(), "the author's email is not null"), check()
        assert not has(check(), "someone@example.org")
    with planted(_page(site_copy, name), '<div id="readme">\n', '<div id="readme">\n<p>someone@example.org</p>'):
        assert has(check(), f"site/code/{name}/index.html holds 1 email address"), check()
    assert check() == []
