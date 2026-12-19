"""GPO OIG: audits, inspections, semiannual reports (current listings only; see ARCHIVE_NOTE)."""
import re
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

KEY = "gpo"
OIG = "U.S. Government Publishing Office OIG"
BASE = "https://www.gpo.gov/who-we-are/our-agency/inspector-general/"
PAGES = {
    "audits-inspections-technology": "audit",
    "inspections": "inspection",
    "semiannual-reports-to-congress": "semiannual report",
}
ARCHIVE_NOTE = ("Older fiscal years sit behind an ASP.NET postback dropdown (POST + __VIEWSTATE); "
                "not fetched because src/http.py only does GET.")


def parse(page_text: str, page_url: str) -> list[dict]:
    slug = page_url.rstrip("/").rsplit("/", 1)[-1]
    rtype = PAGES[slug]
    soup = BeautifulSoup(page_text, "html.parser")
    rows = []
    for h in soup.select("h2.lead"):
        box = h.find_parent("div", class_="col-lg-4")
        a = box.find("a", href=True) if box else None
        if a is None:
            raise ValueError(f"GPO: report heading without a link: {h.get_text(' ', strip=True)!r}")
        text = h.get_text(" ", strip=True)
        m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})\s*$", text)
        if not m:
            raise ValueError(f"GPO: unreadable date in {text!r}")
        date = datetime.strptime(m.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
        title = text[: m.start()].strip()
        if rtype == "semiannual report":
            title = f"Semiannual Report to Congress - {m.group(1)}"
        pdf = urljoin(page_url, a["href"])
        rows.append({
            "oig": OIG,
            "report_id": pdf.rsplit("/", 1)[-1].rsplit(".", 1)[0],
            "title": title,
            "date": date,
            "url": page_url,
            "pdf_url": pdf,
            "report_type": rtype,
            "summary": "",
        })
    if not rows:
        raise ValueError("GPO: zero rows (layout changed)")
    return rows


def fetch(get=None) -> tuple[list[dict], dict]:
    if get is None:
        from src.http import get
    rows = []
    for slug in PAGES:
        url = BASE + slug
        rows += parse(get(url), url)
    ids = [r["report_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("GPO: duplicate report_id")
    return rows, {"pages": len(PAGES), "archive_not_fetched": ARCHIVE_NOTE}
