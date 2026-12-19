import re
from pathlib import Path

from src.sources import gpo

D = Path(__file__).parent / "data"
B = gpo.BASE


def load(slug):
    return gpo.parse((D / f"gpo_{slug}.html").read_text(), B + slug)


def test_counts_match_marker():
    for slug in gpo.PAGES:
        html = re.sub(r"<!--.*?-->", "", (D / f"gpo_{slug}.html").read_text(), flags=re.S)
        # independent count: one <h2 class="lead"> per report
        assert len(load(slug)) == html.count('<h2 class="lead"')


def test_audit_rows():
    rows = {r["report_id"]: r for r in load("audits-inspections-technology")}
    r = rows["oig-26-06-cybersecurity-incident-response"]
    assert r["title"] == "Cybersecurity Incident Response Maturity Assessment"
    assert r["date"] == "2026-03-30" and r["report_type"] == "audit"
    assert r["pdf_url"] == "https://www.gpo.gov/docs/default-source/inspector-general/audits/2026/oig-26-06-cybersecurity-incident-response.pdf"
    r = rows["oig-25-07_fleet-management_signed"]
    assert (r["title"], r["date"]) == ("Fleet Management", "2025-03-21")


def test_inspection_and_semiannual_rows():
    r = {x["report_id"]: x for x in load("inspections")}["26-06-sp-shutdown-procedures"]
    assert (r["title"], r["date"], r["report_type"]) == ("GPO Shutdown Procedures", "2026-10-29", "inspection")
    s = {x["date"]: x for x in load("semiannual-reports-to-congress")}["2024-03-31"]
    assert s["report_type"] == "semiannual report"
    assert s["pdf_url"].endswith("/semi-annual/2024/gpo-oig_sarc-report_spring-2024.pdf")


def test_fetch_offline():
    pages = {B + s: (D / f"gpo_{s}.html").read_text() for s in gpo.PAGES}
    rows, info = gpo.fetch(get=pages.__getitem__)
    assert len(rows) == 18 and all(isinstance(v, str) for r in rows for v in r.values())
