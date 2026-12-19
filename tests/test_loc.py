import glob
import re

import pytest

from src.sources import loc

D = "tests/data/"
BASE = loc.BASE


def page(name):
    return open(D + name, encoding="utf-8").read()


def url_for(name):
    if name == "loc_index.html":
        return BASE
    return f"{BASE}fiscal-year-{name[6:10]}/"


def parse_all():
    out = {}
    for f in sorted(glob.glob(D + "loc_*.html")):
        name = f.split("/")[-1]
        out[name] = loc.parse(page(name), url_for(name))
    return out


def test_every_fy_page_saved():
    names = {f.split("/")[-1] for f in glob.glob(D + "loc_*.html")}
    assert names == {"loc_index.html"} | {f"loc_fy{y}.html" for y in range(2014, 2027)}
    links = set(re.findall(r"/reports/fiscal-year-(\d{4})/", page("loc_index.html")))
    assert links == {str(y) for y in range(2014, 2027)}


def test_row_counts_match_independent_count():
    parsed = parse_all()
    for name, rows in parsed.items():
        h = page(name)
        # independent count: <li> items that carry a "Month YYYY" date, inside the main content column,
        # excluding the nav list (those items have no month-year)
        body = h[h.index('<div class="content">'):h.index('<div class="content-footer">')]
        items = re.findall(r"<li>(.*?)</li>", body, re.S)
        dated = [i for i in items if re.search(
            r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}",
            re.sub(r"<[^>]+>", " ", i))]
        assert len(rows) == len(dated), name
    assert sum(len(r) for r in parsed.values()) == 155


def test_fields_and_uniqueness():
    allrows = [r for rows in parse_all().values() for r in rows]
    for r in allrows:
        assert set(r) == {"oig", "report_id", "title", "date", "url", "pdf_url", "report_type", "summary"}
        assert all(isinstance(v, str) for v in r.values())
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["date"]) and r["title"] and r["report_id"]
        assert r["oig"] == loc.OIG
    assert len({r["report_id"] for r in allrows}) == len(allrows)


def test_known_rows():
    p = parse_all()
    by = {r["report_id"]: r for r in p["loc_fy2026.html"]}
    r = by["2025-SP-101"]
    assert r["title"] == "Evaluation of the Library of Congress’s Senior Level Executives’ Travel Costs"
    assert r["date"] == "2026-03-01" and r["report_type"] == "evaluation"
    assert r["url"] == BASE + "fiscal-year-2026/"
    assert r["pdf_url"].startswith("https://www.loc.gov/static/portals/about/office-of-the-inspector-general/") \
        and r["pdf_url"].endswith(".pdf")
    assert "Not for Public Release" in by["2024-IT-102"]["title"] and by["2024-IT-102"]["pdf_url"] == ""
    # FY2025 Surplus Books row: source li = "Surplus Books Program Evaluation, May 2025 (PDF, 1.3 MB) text version"
    s = next(r for r in p["loc_fy2025.html"] if r["report_id"] == "surplus-books-program-final-report")
    assert (s["title"], s["date"], s["report_type"]) == ("Surplus Books Program Evaluation", "2025-05-01", "evaluation")
    assert s["pdf_url"].endswith("/reports/documents/surplus-books-program-final-report.pdf")
    # title containing an earlier month-year: the trailing date is the issue date
    d = next(r for r in p["loc_fy2017.html"] if r["title"].startswith("July 2016 Disaster Recovery"))
    assert d["date"] == "2017-02-01"


def test_semiannual_and_fy2027():
    idx = parse_all()["loc_index.html"]
    semi = [r for r in idx if r["report_type"] == "semiannual report"]
    assert len(semi) == 26
    m16 = next(r for r in semi if r["date"] == "2016-03-31")
    assert m16["pdf_url"].endswith("/documents/march-2016-semiannual-report.pdf")
    assert m16["title"] == "Semiannual Report to Congress, period ending March 2016"
    assert any(r["date"] == "2014-09-30" for r in semi)
    fy27 = [r for r in idx if r["report_type"] != "semiannual report"]
    assert {r["report_id"] for r in fy27} == {"2026-FN-101", "2025-IT-102", "2025-IT-103"}


def test_zero_rows_and_undated_raise():
    with pytest.raises(ValueError):
        loc.parse("<html><body><div class='content'><h2>x</h2></div></body></html>", BASE)
    bad = "<div class='content'><h3>Fiscal Year 2026 (Issued ...)</h3><ul><li>Some report with no date</li></ul></div>"
    with pytest.raises(ValueError):
        loc.parse(bad, BASE)


def test_fetch_with_saved_pages():
    pages = {url_for(f.split("/")[-1]): open(f, encoding="utf-8").read() for f in glob.glob(D + "loc_*.html")}
    rows, info = loc.fetch(get=lambda u: pages[u])
    assert len(rows) == 155 and len(info["pages"]) == 14
    assert rows[0]["date"] == "2014-02-01" and rows[-1]["date"] == "2026-11-01"
