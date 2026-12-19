# Source interface (every file in src/sources/)

Each source is one module `src/sources/<key>.py` (keys: aoc, loc, gpo) exposing:

    KEY = "aoc"
    OIG = "Architect of the Capitol OIG"
    def parse(page_text: str, page_url: str) -> list[dict]      # pure, no network
    def fetch(get=None) -> tuple[list[dict], dict]              # rows, info; get(url) -> text, default src/http.py get

Row fields (all str, "" if absent, never None): oig, report_id (stable id; the report number if the site gives one, else the URL slug),
title, date (ISO yyyy-mm-dd, the publication/issue date), url (the report's own page), pdf_url, report_type (audit, evaluation,
semiannual report, ...), summary (the site's own blurb, nothing generated).

Rules
- Use src/http.py `get` only (honest User-Agent, 2 s between requests). Plain requests only. A 403/406/blocked page is a reported failure
  (raise), never worked around: no browser headers, no proxies.
- A row whose date can't be read raises; it is never skipped. A page with zero rows raises ("layout changed").
- Read the whole archive the site lists (all pages / all fiscal years), so the first run backfills.
- Tests (tests/test_<key>.py) use saved real pages in tests/data/<key>_*.html only; never live. Count rows independently of the parser
  (e.g. count a repeated HTML marker) and assert equality; assert 2-3 known rows field by field against the saved page.
- Python 3.12, requests + beautifulsoup4 only. Run tests with `python -m pytest -q tests/test_<key>.py` from the repo root.
- Touch only your own files (src/sources/<key>.py, tests/test_<key>.py, tests/data/<key>_*). No commits, no pushes.
