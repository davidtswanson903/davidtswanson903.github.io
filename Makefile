# The site of David T. Swanson's papers. `make env` once; then fetch, build and check.
#   make env     the environment from the lock (uv, Python 3.14)
#   make lock    the lock from pyproject.toml
#   make fetch   the only step with network: each paper's Zenodo records (the paper's, and its repository's where
#                it has one) and its deposited PDF, from Zenodo's public API with no token, into records/<name>/;
#                the PDF's md5 checked against the record's. Then the paper repository's release tag, read from the
#                local clone that local.yaml names (git, nothing written there): its commit, and the abstract's
#                source file with its blob id where papers.yaml names one. NAME=<name> fetches one paper only
#   make build   the site, offline, from papers.yaml and records/ only, into site/; two builds give the same bytes
#   make check   the tests, offline: the PDFs against Google Scholar's rules, every page's tags against their
#                sources, the site's links, sitemap and robots.txt, site/ current, and a planted fault for each check
#   make serve   serve site/ on http://127.0.0.1:$(PORT)/ to look at it
# Python runs isolated (-I) wherever it reads fetched files, which are data.

PY := $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,.venv/bin/python)
PORT ?= 8000

.PHONY: env lock fetch build check serve

env:
	uv venv --python 3.14 .venv
	uv sync --frozen

lock:
	uv lock

fetch:
	$(PY) -I -X utf8 tools/fetch.py $(NAME)

build:
	$(PY) -I -X utf8 tools/build.py

check:
	$(PY) -I -X utf8 -m pytest

serve:
	$(PY) -I -m http.server $(PORT) --bind 127.0.0.1 --directory site
