# The site of David T. Swanson's papers. `make env` once; then fetch, build and check.
#   make env     the environment from the lock (uv, Python 3.14)
#   make lock    the lock from pyproject.toml
#   make fetch   network: each paper's Zenodo records (the paper's, and its repository's where it has one) and its
#                deposited file, from Zenodo's public API with no token, into records/<name>/; the file's md5
#                checked against the record's. A paper deposited in a zip: the zip kept in cache/, the paper's PDF
#                taken from it. Then the paper repository's release tag, read from the local clone that local.yaml
#                names (git, nothing written there): its commit, and the abstract's source file with its blob id
#                where papers.yaml names one. Then each code section entry's archive record, into
#                records/code/<repo>/; and each paper on its own site, its record from Zenodo and its page and its
#                site's sitemap from this site's own host, into records/own_sites/<name>/. NAME=<name> fetches only
#                the entries of that name
#   make fetch-code
#                network: the account's public repositories from GitHub's public REST API (api.github.com only,
#                no token), into records/code/: the list, and for each repository its JSON, releases and tags, and
#                at its release tag the commit, the tree and the README as GitHub renders it. NAME=<repo> fetches
#                one repository only, keeping the stored list
#   make scholar-copy NAME=<name>
#                a paper's Scholar copy, offline, from the cached zip: the paper's source rebuilt with TeX as
#                released, then with the flag file scholar/<name>/scholar.tex, into records/<name>/scholar/. Needs
#                TeX and poppler; not part of check
#   make build   the site, offline, from papers.yaml and records/ only, into site/; two builds give the same bytes
#   make check   the tests, offline: the PDFs against Google Scholar's rules, every page's tags against their
#                sources, the site's links, sitemap and robots.txt, site/ current, and a planted fault for each check
#   make serve   serve site/ on http://127.0.0.1:$(PORT)/ to look at it
# Python runs isolated (-I) wherever it reads fetched files, which are data.

PY := $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,.venv/bin/python)
PORT ?= 8000

.PHONY: env lock fetch fetch-code scholar-copy build check serve

env:
	uv venv --python 3.14 .venv
	uv sync --frozen

lock:
	uv lock

fetch:
	$(PY) -I -X utf8 tools/fetch.py $(NAME)

fetch-code:
	$(PY) -I -X utf8 tools/fetchcode.py $(NAME)

scholar-copy:
	$(PY) -I -X utf8 tools/scholarcopy.py $(NAME)

build:
	$(PY) -I -X utf8 tools/build.py

check:
	$(PY) -I -X utf8 -m pytest

serve:
	$(PY) -I -m http.server $(PORT) --bind 127.0.0.1 --directory site
