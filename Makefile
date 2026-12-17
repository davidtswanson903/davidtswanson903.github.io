# The site of David T. Swanson's papers. `make env` once; then build and check.
#   make env     the environment from the lock (uv, Python 3.14)
#   make lock    the lock from pyproject.toml
#   make build   the site, offline, from papers.yaml and records/ only, into site/, and .zenodo.json and CITATION.cff
#                from papers.yaml, records/ and README.md; two builds give the same bytes
#   make check   the tests, offline: the PDFs against Google Scholar's rules, every page's tags against their
#                sources, the site's links, sitemap and robots.txt, site/, .zenodo.json and CITATION.cff current, and
#                a planted fault for each check
#   make serve   serve site/ on http://127.0.0.1:$(PORT)/ to look at it
# Python runs isolated (-I) wherever it reads the stored records, which are data.

PY := $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,.venv/bin/python)
PORT ?= 8000

.PHONY: env lock build check serve

env:
	uv venv --python 3.14 .venv
	uv sync --frozen

lock:
	uv lock

build:
	$(PY) -I -X utf8 tools/build.py

check:
	$(PY) -I -X utf8 -m pytest

serve:
	$(PY) -I -m http.server $(PORT) --bind 127.0.0.1 --directory site
