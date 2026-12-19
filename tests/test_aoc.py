from pathlib import Path

import pytest

from src.sources import aoc

D = Path(__file__).parent / "data"


def read(n):
    return (D / n).read_text()


def test_row_counts_match_marker_count():
    for n in ["aoc_reports.html", "aoc_p1.html", "aoc_p25.html"]:
        t = read(n)
        assert len(aoc.parse(t, aoc.LIST_URL)) == t.count('class="views-row evo-views-row'), n


def test_first_page_rows():
    rows = aoc.parse(read("aoc_reports.html"), aoc.LIST_URL)
    r = rows[0]
    assert r["title"] == "Fiscal Year 2026 Financial Statements Audit Management Letter"
    assert r["date"] == "2026-12-03" and r["oig"] == aoc.OIG
    assert r["url"] == aoc.BASE + "/reports/audit/fiscal-year-2026-financial-statements-audit-management-letter"
    assert r["report_type"] == "audit" and r["summary"] == ""
    sar = next(x for x in rows if x["report_id"] == "semiannual-report-to-congress-26-2")
    assert sar["date"] == "2026-11-23" and sar["report_type"] == "semiannual reports"
    assert all(x["date"] and x["title"] and x["url"] for x in rows)


def test_last_page_and_pagination():
    assert aoc.max_page(read("aoc_reports.html")) == 25
    assert len(aoc.parse(read("aoc_p25.html"), aoc.LIST_URL)) == 1
    with pytest.raises(ValueError):
        aoc.parse(read("aoc_p26.html"), aoc.LIST_URL)  # empty page = layout/limit error


def test_detail():
    d = aoc.parse_detail(read("aoc_detail_audit.html"), aoc.BASE + "/reports/audit/x")
    assert d["report_id"] == "OIG-AUD-2026-03" and d["date"] == "2026-09-28" and d["report_type"] == "audit"
    assert d["pdf_url"].endswith("/evo-media-document/uac-audit-final-report-2026-aud-03_final.pdf")
    s = aoc.parse_detail(read("aoc_detail_sar.html"), aoc.BASE + "/reports/semiannual-reports/x")
    assert s["report_id"] == "AOCOIG-SAR 26-2" and s["date"] == "2026-11-23"
    assert s["pdf_url"].endswith("aoc_sar-26-02_508c_261120.pdf")


def test_bad_date_raises():
    t = read("aoc_reports.html").replace("December 3, 2026", "Dec-ish 2026", 1)
    with pytest.raises(ValueError):
        aoc.parse(t, aoc.LIST_URL)


def test_fetch_with_fake_get():
    def get(url):
        if url == aoc.LIST_URL:
            return read("aoc_reports.html")
        if url.endswith("?page=25"):
            return read("aoc_p25.html")
        if "?page=" in url:
            return read("aoc_p1.html")
        return "<html></html>"  # detail pages: enrichment tested in test_detail
    rows, info = aoc.fetch(get)
    assert info["pages"] == 26 and info["listed"] == 12 + 24 * 12 + 1
    assert len(rows) == len(set(r["url"] for r in rows))


def test_known_rows_skip_the_detail_requests():
    from src.sources import aoc
    calls = []
    first = open("tests/data/aoc_reports.html").read()
    rows = aoc.parse(first, aoc.LIST_URL)
    known = {r["url"]: dict(r, report_id="K", pdf_url="p", report_type="audit", summary="") for r in rows}

    def get(url, params=None):
        calls.append(url)
        return first if url == aoc.LIST_URL else open("tests/data/aoc_p26.html").read()
    monkey = aoc.max_page
    aoc.max_page = lambda page: 0
    try:
        out, info = aoc.fetch(get, known)
    finally:
        aoc.max_page = monkey
    assert info["reused"] == len(out) and calls == [aoc.LIST_URL] and all(r["report_id"] == "K" for r in out)
