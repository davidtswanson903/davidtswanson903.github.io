"""make build: the site, offline, from papers.yaml and records/ only, into site/.

Every field a page carries comes from tools/sources.py's reading of the stored records, and a repository's page from
tools/repos.py's reading of its stored GitHub records; the only words of the site's own are its labels (Abstract,
Keywords, PDF, DOI, Repository, Licence, Publications, Code, Papers, Files, Not found, the type line of a paper
inside a deposit, a repository's ref line) and the sentence a Scholar copy's page adds. A page's PDF is the deposited
bytes, or on the scholar-copy route the stored Scholar copy. A paper whose page lives on a site of its own
(papers.yaml's own_sites) gets no page, PDF or tag here: the publications page lists it, linking its page there, its
repository's page links it, and robots.txt names its site's sitemap after this site's. The output is the same bytes
on every run: no date but the records' publication dates and the repositories' commit dates, files written in one
order with LF line ends.

It also writes .zenodo.json, the site's own archive record on Zenodo (tools/zenodo.py), and CITATION.cff, the
site's citation file (tools/citation.py), when it builds site/.

    python -I tools/build.py [OUT]     (OUT defaults to site/)
"""
from __future__ import annotations

import json
import shutil
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import citation  # noqa: E402
import common  # noqa: E402
import repos  # noqa: E402
import sources  # noqa: E402
import zenodo  # noqa: E402
from repos import Code  # noqa: E402
from sources import OwnSitePaper, Paper, Person, Related, Repository  # noqa: E402

STYLE = """\
:root { color-scheme: light dark; }
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body {
  margin: 0 auto;
  max-width: 42rem;
  padding: 1.5rem 1.25rem 3rem;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.0625rem;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
header { margin-bottom: 2rem; }
h1 { font-size: 1.6rem; line-height: 1.25; margin: 0 0 0.75rem; }
h2 { font-size: 1.15rem; margin: 2rem 0 0.5rem; }
p { margin: 0 0 0.75rem; }
a { color: #1a4f8b; }
.byline, .meta, .links, .note, .related { margin: 0.25rem 0; }
.keywords { font-size: 0.95rem; }
ul.papers { list-style: none; margin: 0; padding: 0; }
ul.papers li { margin: 0 0 1.25rem; }
.lead { font-size: 1.1rem; }
.topics, .licence, .paper, .source, .count { margin: 0.25rem 0; }
h3 { font-size: 1.05rem; margin: 1.5rem 0 0.5rem; }
h4, h5 { font-size: 1rem; margin: 1.25rem 0 0.5rem; }
pre { overflow-x: auto; font-size: 0.875rem; line-height: 1.45; }
code { font-size: 0.9em; }
table { border-collapse: collapse; display: block; overflow-x: auto; margin: 0 0 0.75rem; }
th, td { border: 1px solid #8888; padding: 0.2rem 0.4rem; vertical-align: top; text-align: left; }
ul.files { font-size: 0.95rem; margin: 0 0 0.75rem; padding-left: 1.25rem; }
@media (prefers-color-scheme: dark) {
  a { color: #8ab4f8; }
}
"""

ROBOTS = "User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n"
# The one sentence a page on the scholar-copy route adds, linking the record that holds the deposited file; its
# changes are the title's size, and the References heading where the deposited PDF has none.
COPY_NOTE = ('<p class="note">The PDF here is the paper as deposited, with only {changes}; the deposited file is in '
             "the {record}.</p>")
COPY_CHANGES = {False: "its title set larger",
                True: "its title set larger and a References heading added over its bibliography"}


def a(href: str, text: str) -> str:
    return f'<a href="{escape(href)}">{escape(text, quote=False)}</a>'


def head(title: str, canonical: str | None, extra: list[str]) -> list[str]:
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{escape(title, quote=False)}</title>",
    ]
    if canonical:
        lines.append(f'<link rel="canonical" href="{escape(canonical)}">')
    lines += extra
    lines += ['<link rel="stylesheet" href="/style.css">', "</head>"]
    return lines


def meta(key: str, content: str, attr: str = "name") -> str:
    return f'<meta {attr}="{escape(key)}" content="{escape(content)}">'


def person_line(people: tuple[Person, ...]) -> str:
    parts = []
    for person in people:
        part = escape(person.display, quote=False)
        if person.orcid_url:
            part += " · ORCID " + a(person.orcid_url, person.orcid_url)
        parts.append(part)
    return "; ".join(parts)


def person_ld(c: Person) -> dict:
    return {"@type": "Person", "name": c.display, "givenName": c.given, "familyName": c.family,
            **({"identifier": c.orcid_url, "sameAs": c.orcid_url} if c.orcid_url else {})}


def script_ld(data: dict) -> str:
    body = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{body}\n</script>'


def json_ld(p: Paper, url: str, pdf_url: str) -> str:
    article = {
        "@context": "https://schema.org",
        "@type": "ScholarlyArticle",
        "@id": url,
        "url": url,
        "name": p.title,
        "headline": p.title,
        "abstract": "\n\n".join(p.abstract_text),
        "author": [person_ld(c) for c in p.creators],
        "datePublished": p.date,
        "identifier": {"@type": "PropertyValue", "propertyID": "DOI", "value": p.doi, "url": p.doi_url},
        "sameAs": p.record_url,
        "license": p.licence.url,
        "keywords": list(p.keywords),
        "inLanguage": p.language,
        "encoding": {"@type": "MediaObject", "contentUrl": pdf_url, "encodingFormat": "application/pdf"},
    }
    r = p.repository
    if r:
        article["isBasedOn"] = {
            "@type": "SoftwareSourceCode",
            "name": r.title,
            "identifier": r.doi_url,
            "sameAs": r.record_url,
            **({"codeRepository": r.github} if r.github else {}),
            "license": r.licence.url,
            **({"version": r.version} if r.version else {}),
        }
    return script_ld(article)


def repository_section(r: Repository | None, code: str | None = None) -> list[str]:
    """The paper's repository: its title and version, its GitHub address, its DOI and its licence, and its page on
    this site where it has one (`code`, the repository's name); nothing where the paper has none."""
    if r is None:
        return []
    line = escape(r.title, quote=False) + (f", version {escape(r.version, quote=False)}" if r.version else "")
    links = ([a(r.github, r.github)] if r.github else []) + [f"DOI {a(r.doi_url, r.doi)}",
                                                             f"Licence {a(r.licence.url, r.licence.title)}"]
    if code:
        links.append(a(f"/code/{code}/", "Files and README"))
    return ["<h2>Repository</h2>", f"<p>{line}</p>", f'<p class="links">{" · ".join(links)}</p>']


def related_section(related: tuple[Related, ...]) -> list[str]:
    """The other papers of the site the record relates the paper to: the relation, the paper's page and the DOI
    the record names; nothing where there are none."""
    if not related:
        return []
    return ["<h2>Related works</h2>"] + [
        f'<p class="related">{escape(r.label, quote=False)} {a(f"/papers/{r.name}/", r.title)} · DOI '
        f'{a(f"https://doi.org/{r.doi}", r.doi)}</p>' for r in related]


def paper_page(p: Paper, base: str, owner: Person, code: str | None = None) -> str:
    url = f"{base}papers/{p.name}/"
    pdf = f"{p.name}.pdf"
    tags = [meta("description", p.description), meta("citation_title", p.title)]
    tags += [meta("citation_author", c.name) for c in p.creators]
    tags += [
        meta("citation_publication_date", p.scholar_date),
        meta("citation_pdf_url", url + pdf),
        meta("citation_doi", p.doi),
        meta("citation_abstract_html_url", url),
        meta("citation_language", p.language),
        meta("citation_keywords", "; ".join(p.keywords)),
        meta("DC.title", p.title),
    ]
    tags += [meta("DC.creator", c.name) for c in p.creators]
    tags += [
        meta("DC.date", p.date),
        meta("DC.identifier", p.doi_url),
        meta("DC.rights", p.licence.url),
        meta("og:type", "article", "property"),
        meta("og:title", p.title, "property"),
        meta("og:description", p.description, "property"),
        meta("og:url", url, "property"),
        meta("og:site_name", owner.display, "property"),
        meta("article:published_time", p.date, "property"),
    ]
    tags += [meta("article:author", c.orcid_url, "property") for c in p.creators if c.orcid_url]
    tags.append(json_ld(p, url, url + pdf))
    body = [
        "<body>",
        f"<header>{a('/', owner.display)}</header>",
        "<main>",
        "<article>",
        f"<h1>{escape(p.title, quote=False)}</h1>",
        f'<p class="byline">{person_line(p.creators)}</p>',
        f'<p class="meta">{escape(p.resource_type, quote=False)}, published {escape(p.date, quote=False)}</p>',
        f'<p class="links">{a(pdf, "PDF")} · DOI {a(p.doi_url, p.doi)} · {a(p.record_url, "Zenodo")}</p>',
        *([COPY_NOTE.format(changes=COPY_CHANGES[p.copy_adds_heading], record=a(p.record_url, "Zenodo record"))]
          if p.route == "scholar-copy" else []),
        "<h2>Abstract</h2>",
        '<div id="abstract">',
        *[f"<p>{paragraph}</p>" for paragraph in p.abstract_html],
        "</div>",
        "<h2>Keywords</h2>",
        f'<p class="keywords">{escape("; ".join(p.keywords), quote=False)}</p>',
        *related_section(p.related),
        *repository_section(p.repository, code),
        "<h2>Licence</h2>",
        f"<p>{a(p.licence.url, p.licence.title)}</p>",
        "</article>",
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(head(p.title, url, tags) + body) + "\n"


def publications(papers: list[Paper], base: str, owner: Person, code: list[Code] | None = None,
                 own: list[OwnSitePaper] | None = None) -> str:
    """The publications page: one entry per paper, newest first, then by title, a paper on its own site linking its
    page there; then one entry per repository with a page, in name order, with its description."""
    entries = [(p.date, p.title, f"/papers/{p.name}/", p.resource_type) for p in papers]
    entries += [(o.date, o.title, o.url, o.resource_type) for o in own or []]
    items = []
    for date, title, href, kind in sorted(sorted(entries, key=lambda e: e[1]), key=lambda e: e[0], reverse=True):
        items.append(f"<li>{a(href, title)}<br>"
                     f'<span class="meta">{escape(kind, quote=False)}, {escape(date, quote=False)}'
                     "</span></li>")
    repositories = []
    for c in sorted(code or [], key=lambda c: c.name):
        about = f'<br><span class="meta">{escape(c.description, quote=False)}</span>' if c.description else ""
        repositories.append(f"<li>{a(f'/code/{c.name}/', c.name)}{about}</li>")
    orcid = f"<p>ORCID {a(owner.orcid_url, owner.orcid_url)}</p>" if owner.orcid_url else ""
    body = [
        "<body>",
        "<main>",
        f"<h1>{escape(owner.display, quote=False)}</h1>",
        *([orcid] if orcid else []),
        "<h2>Publications</h2>",
        '<ul class="papers">',
        *items,
        "</ul>",
        *(["<h2>Code</h2>", '<ul class="papers">', *repositories, "</ul>"] if repositories else []),
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(head(owner.display, base, []) + body) + "\n"


# A repository's ref line, by the kind of ref its page shows.
REF_KINDS = {"release": "Release", "tag": "Tag"}


def code_papers(c: Code) -> list[tuple[str, str]]:
    """The papers a repository's page links, in order, once each: each paper whose repository it is, then that
    paper's related works, then the paper on the repository's own site; as (the page's link, title)."""
    out: list[tuple[str, str]] = []
    for p in c.papers:
        for href, title in [(p.href, p.title)] + [(f"/papers/{r.name}/", r.title) for r in p.related]:
            if (href, title) not in out:
                out.append((href, title))
    return out


def absolute(href: str, base: str) -> str:
    """A page's address from its link: a path on this site under the base; an absolute address as it is."""
    return base + href[1:] if href.startswith("/") else href


def code_json_ld(c: Code, url: str, base: str, owner: Person) -> str:
    """A schema.org SoftwareSourceCode: the repository at its ref, its author the site's owner, and the papers it
    supports as subjectOf."""
    data: dict = {"@context": "https://schema.org", "@type": "SoftwareSourceCode", "@id": url, "url": url,
                  "name": c.name}
    if c.description:
        data["description"] = c.description
    data["codeRepository"] = c.github
    if c.licence and c.licence.url:
        data["license"] = c.licence.url
    data["version"] = c.ref
    data["dateModified"] = c.date
    if c.topics:
        data["keywords"] = list(c.topics)
    data["author"] = [person_ld(owner)]
    if c.archive:
        data["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": c.archive.doi,
                              "url": c.archive.doi_url}
    papers = code_papers(c)
    if papers:
        data["subjectOf"] = [{"@type": "ScholarlyArticle", "@id": absolute(h, base), "url": absolute(h, base),
                              "name": t} for h, t in papers]
    return script_ld(data)


def file_lists(c: Code) -> list[str]:
    """Every file at the ref, linking its GitHub address there: the top folder's files first, then each folder's
    under its name, each list sorted by path."""
    groups: dict[str, list[repos.File]] = {}
    for f in c.files:
        groups.setdefault(f.path.split("/", 1)[0] + "/" if "/" in f.path else "", []).append(f)
    out = []
    for folder in sorted(groups):
        if folder:
            out.append(f"<h3>{escape(folder, quote=False)}</h3>")
        out += ['<ul class="files">', *[f"<li>{a(f.url, f.path)}</li>" for f in sorted(groups[folder],
                                                                                   key=lambda f: f.path)], "</ul>"]
    return out


def code_page(c: Code, base: str, owner: Person) -> str:
    url = f"{base}code/{c.name}/"
    tags = [meta("description", c.meta_description)] if c.meta_description else []
    tags += [meta("og:type", "website", "property"), meta("og:title", c.name, "property")]
    tags += [meta("og:description", c.meta_description, "property")] if c.meta_description else []
    tags += [meta("og:url", url, "property"), meta("og:site_name", owner.display, "property"),
             code_json_ld(c, url, base, owner)]
    ref = escape(c.ref, quote=False)
    links = [a(c.tree_url, f"GitHub at {c.ref}")] + ([f"DOI {a(c.archive.doi_url, c.archive.doi)}"]
                                                     if c.archive else [])
    licence = ""
    if c.licence:
        name = a(c.licence.url, c.licence.name) if c.licence.url else escape(c.licence.name, quote=False)
        licence = f'<p class="licence">Licence {name} ({escape(c.licence.spdx, quote=False)})</p>'
    papers = []
    for p in c.papers:
        related = "".join(f" · {escape(r.label, quote=False)} {a(f'/papers/{r.name}/', r.title)}" for r in p.related)
        papers.append(f'<p class="paper">{a(p.href, p.title)}{related}</p>')
    body = [
        "<body>",
        f"<header>{a('/', owner.display)}</header>",
        "<main>",
        "<article>",
        f"<h1>{escape(c.name, quote=False)}</h1>",
        *([f'<p class="lead">{escape(c.description, quote=False)}</p>'] if c.description else []),
        f'<p class="meta">{REF_KINDS[c.kind]} {ref}, committed {escape(c.date, quote=False)}</p>',
        f'<p class="links">{" · ".join(links)}</p>',
        *([f'<p class="topics">Topics {escape("; ".join(c.topics), quote=False)}</p>'] if c.topics else []),
        *([licence] if licence else []),
        *(["<h2>Papers</h2>", *papers] if papers else []),
        f'<p class="source">README {a(c.readme_url, c.readme_path)} at {ref}</p>',
        '<div id="readme">',
        c.readme_html,
        "</div>",
        "<h2>Files</h2>",
        f'<p class="count">{len(c.files)} files at {ref}</p>',
        '<div id="files">',
        *file_lists(c),
        "</div>",
        "</article>",
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(head(c.name, url, tags) + body) + "\n"


def not_found(owner: Person) -> str:
    body = ["<body>", f"<header>{a('/', owner.display)}</header>", "<main>", "<h1>Not found</h1>",
            f"<p>{a('/', 'Publications')}</p>", "</main>", "</body>", "</html>"]
    return "\n".join(head("Not found", None, []) + body) + "\n"


def sitemap(papers: list[Paper], base: str, code: list[Code] | None = None) -> str:
    urls = [f"<url><loc>{escape(base)}</loc></url>"]
    for p in sorted(papers, key=lambda p: p.name):
        urls.append(f"<url><loc>{escape(base)}papers/{escape(p.name)}/</loc><lastmod>{p.date}</lastmod></url>")
    for c in sorted(code or [], key=lambda c: c.name):
        urls.append(f"<url><loc>{escape(base)}code/{escape(c.name)}/</loc><lastmod>{c.date}</lastmod></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")


def robots(base: str, own: list[OwnSitePaper] | None = None) -> str:
    """robots.txt: every agent allowed, this site's sitemap named, then each paper's own site's, in name order."""
    return ROBOTS.format(base=base) + "".join(f"Sitemap: {o.sitemap}\n" for o in sorted(own or [],
                                                                                      key=lambda o: o.name))


def site_owner(papers: list[Paper]) -> Person:
    """The one creator every paper shares, by ORCID iD: the person whose site this is."""
    shared = None
    for p in papers:
        ids = {c.orcid: c for c in p.creators if c.orcid}
        shared = ids if shared is None else {k: v for k, v in ids.items() if k in shared}
    if not shared or len(shared) != 1:
        raise ValueError(f"the papers share {len(shared or {})} creators with an ORCID iD, not one")
    return next(iter(shared.values()))


def files(settings: dict, records: Path = common.RECORDS) -> dict[str, bytes]:
    """Every file of the site, by its path under the site's root."""
    base = settings["site"]["base"]
    if not base.startswith("https://") or not base.endswith("/"):
        raise ValueError(f"the site's base {base} must be https and end with /")
    out: dict[str, bytes] = {}
    papers = []
    known, dois = sources.licences(settings, records), sources.site_dois(settings, records)
    for entry in settings["papers"]:
        stored = common.Stored.of(entry, records)
        papers.append(sources.load(entry, stored, known, dois))
        if entry["route"] == "deposited":
            pdf = stored.pdf.read_bytes()
        elif entry["route"] == "scholar-copy":
            pdf = stored.copy.read_bytes()
        else:
            raise ValueError(f"{entry['name']}: no route {entry['route']}")
        out[f"papers/{entry['name']}/{entry['name']}.pdf"] = pdf
    owner = site_owner(papers)
    own = [sources.load_own_site(e, base, common.StoredOwnSite.of(e["name"], records))
           for e in settings.get("own_sites") or []]
    clashes = {o.name for o in own} & {p.name for p in papers}
    if clashes:
        raise ValueError(f"papers.yaml lists {', '.join(sorted(clashes))} both as a paper and on its own site")
    code = repos.load_all(settings, papers, records, own)
    paged = {c.github: c.name for c in code}
    for entry, p in zip(settings["papers"], papers, strict=True):
        out[f"papers/{p.name}/index.html"] = paper_page(p, base, owner, paged.get(entry.get("github"))).encode()
    for c in code:
        out[f"code/{c.name}/index.html"] = code_page(c, base, owner).encode()
    google = settings["site"].get("google_verification_file")
    if google:
        if not (google.startswith("google") and google.endswith(".html") and google[6:-5].isalnum()):
            raise ValueError(f"not a Google verification file name: {google}")
        out[google] = f"google-site-verification: {google}".encode()
    out["index.html"] = publications(papers, base, owner, code, own).encode()
    out["404.html"] = not_found(owner).encode()
    out["sitemap.xml"] = sitemap(papers, base, code).encode()
    out["robots.txt"] = robots(base, own).encode()
    out["style.css"] = STYLE.encode()
    out[".nojekyll"] = b""
    for o in own:
        # The own site is served at <base><name>/; this site writes nothing there.
        if any(path.startswith(f"{o.name}/") for path in out):
            raise ValueError(f"the site would write under {o.name}/, where {o.name}'s own site is served")
    return out


def build(out: Path, settings: dict | None = None, records: Path = common.RECORDS) -> None:
    content = files(settings or common.config(), records)
    if out.exists():
        shutil.rmtree(out)
    for path in sorted(content):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content[path])


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else common.SITE
    build(out)
    print(f"built {out}")
    if out == common.SITE:
        common.ZENODO.write_text(zenodo.text(zenodo.record(common.config())), encoding="utf-8", newline="\n")
        print(f"wrote {common.ZENODO.name}")
        common.CITATION.write_text(citation.text(citation.record(common.config())), encoding="utf-8", newline="\n")
        print(f"wrote {common.CITATION.name}")
    for name, reason in sorted(repos.unpaged(common.config()).items()):
        print(f"not paged: {name} ({reason})")


if __name__ == "__main__":
    main()
