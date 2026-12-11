"""make build: the site, offline, from papers.yaml and records/ only, into site/.

Every field a page carries comes from tools/sources.py's reading of the stored records; the only words of the
site's own are its labels (Abstract, Keywords, PDF, DOI, Repository, Licence, Publications, Not found, the type line
of a paper inside a deposit) and the sentence a Scholar copy's page adds. A page's PDF is the deposited bytes, or on
the scholar-copy route the copy make scholar-copy stored. The output is the same bytes on every run: no date but the
records' publication dates, files written in one order with LF line ends.

    python -I tools/build.py [OUT]     (OUT defaults to site/)
"""
from __future__ import annotations

import json
import shutil
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import sources  # noqa: E402
from sources import Paper, Person, Related, Repository  # noqa: E402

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
@media (prefers-color-scheme: dark) {
  a { color: #8ab4f8; }
}
"""

ROBOTS = "User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n"
# The one sentence a page on the scholar-copy route adds, linking the record that holds the deposited file.
COPY_NOTE = ('<p class="note">The PDF here is the paper as deposited, with only its title set larger; the deposited '
             "file is in the {record}.</p>")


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


def json_ld(p: Paper, url: str, pdf_url: str) -> str:
    article = {
        "@context": "https://schema.org",
        "@type": "ScholarlyArticle",
        "@id": url,
        "url": url,
        "name": p.title,
        "headline": p.title,
        "abstract": "\n\n".join(p.abstract_text),
        "author": [
            {"@type": "Person", "name": c.display, "givenName": c.given, "familyName": c.family,
             **({"identifier": c.orcid_url, "sameAs": c.orcid_url} if c.orcid_url else {})}
            for c in p.creators
        ],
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
    body = json.dumps(article, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{body}\n</script>'


def repository_section(r: Repository | None) -> list[str]:
    """The paper's repository: its title and version, its GitHub address, its DOI and its licence; nothing where
    the paper has none."""
    if r is None:
        return []
    line = escape(r.title, quote=False) + (f", version {escape(r.version, quote=False)}" if r.version else "")
    links = ([a(r.github, r.github)] if r.github else []) + [f"DOI {a(r.doi_url, r.doi)}",
                                                             f"Licence {a(r.licence.url, r.licence.title)}"]
    return ["<h2>Repository</h2>", f"<p>{line}</p>", f'<p class="links">{" · ".join(links)}</p>']


def related_section(related: tuple[Related, ...]) -> list[str]:
    """The other papers of the site the record relates the paper to: the relation, the paper's page and the DOI
    the record names; nothing where there are none."""
    if not related:
        return []
    return ["<h2>Related works</h2>"] + [
        f'<p class="related">{escape(r.label, quote=False)} {a(f"/papers/{r.name}/", r.title)} · DOI '
        f'{a(f"https://doi.org/{r.doi}", r.doi)}</p>' for r in related]


def paper_page(p: Paper, base: str, owner: Person) -> str:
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
        *([COPY_NOTE.format(record=a(p.record_url, "Zenodo record"))] if p.route == "scholar-copy" else []),
        "<h2>Abstract</h2>",
        '<div id="abstract">',
        *[f"<p>{paragraph}</p>" for paragraph in p.abstract_html],
        "</div>",
        "<h2>Keywords</h2>",
        f'<p class="keywords">{escape("; ".join(p.keywords), quote=False)}</p>',
        *related_section(p.related),
        *repository_section(p.repository),
        "<h2>Licence</h2>",
        f"<p>{a(p.licence.url, p.licence.title)}</p>",
        "</article>",
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(head(p.title, url, tags) + body) + "\n"


def publications(papers: list[Paper], base: str, owner: Person) -> str:
    """The publications page: one entry per paper, newest first, then by title."""
    items = []
    for p in sorted(sorted(papers, key=lambda p: p.title), key=lambda p: p.date, reverse=True):
        items.append(f"<li>{a(f'/papers/{p.name}/', p.title)}<br>"
                     f'<span class="meta">{escape(p.resource_type, quote=False)}, {escape(p.date, quote=False)}'
                     "</span></li>")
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
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(head(owner.display, base, []) + body) + "\n"


def not_found(owner: Person) -> str:
    body = ["<body>", f"<header>{a('/', owner.display)}</header>", "<main>", "<h1>Not found</h1>",
            f"<p>{a('/', 'Publications')}</p>", "</main>", "</body>", "</html>"]
    return "\n".join(head("Not found", None, []) + body) + "\n"


def sitemap(papers: list[Paper], base: str) -> str:
    urls = [f"<url><loc>{escape(base)}</loc></url>"]
    for p in sorted(papers, key=lambda p: p.name):
        urls.append(f"<url><loc>{escape(base)}papers/{escape(p.name)}/</loc><lastmod>{p.date}</lastmod></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")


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
    for p in papers:
        out[f"papers/{p.name}/index.html"] = paper_page(p, base, owner).encode()
    google = settings["site"].get("google_verification_file")
    if google:
        if not (google.startswith("google") and google.endswith(".html") and google[6:-5].isalnum()):
            raise ValueError(f"not a Google verification file name: {google}")
        out[google] = f"google-site-verification: {google}".encode()
    out["index.html"] = publications(papers, base, owner).encode()
    out["404.html"] = not_found(owner).encode()
    out["sitemap.xml"] = sitemap(papers, base).encode()
    out["robots.txt"] = ROBOTS.format(base=base).encode()
    out["style.css"] = STYLE.encode()
    out[".nojekyll"] = b""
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


if __name__ == "__main__":
    main()
