"""Library of Congress Office of the Inspector General: audits/other reports by fiscal year + semiannual reports.

Site facts (checked 2026-12-19): the /reports/ index page lists every semiannual report and the newest fiscal
year (FY2027 so far, no page of its own); /reports/fiscal-year-YYYY/ pages (2014-2026) list that year's audits.
No pagination. Dates are month + year only, so `date` is the 1st of the month for audits/other reports and the
period-ending day (Mar 31 / Sep 30) for semiannual reports. Reports marked "Not for Public Release" are listed
without any link; they are kept (pdf_url ""), because the listing itself is public.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

KEY = "loc"
OIG = "Library of Congress Office of the Inspector General"
BASE = "https://www.loc.gov/about/office-of-the-inspector-general/reports/"

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
DATE_RE = re.compile(r"\b(" + "|".join(MONTHS) + r")\s+(\d{4})\b")
NUM_RE = re.compile(r"^(\d{4}-[A-Z]{2}-\d{3}),\s*")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:80]


def _report_type(title: str) -> str:
    t = title.lower()
    for needle, name in [("management advisory", "management advisory memorandum"), ("inspection", "inspection"),
                         ("evaluation", "evaluation"), ("audit", "audit")]:
        if needle in t:
            return name
    return "report"


def parse(page_text: str, page_url: str) -> list[dict]:
    soup = BeautifulSoup(page_text, "html.parser")
    content = soup.select_one("div.content")
    if content is None:
        raise ValueError(f"loc: layout changed (no div.content) at {page_url}")
    rows = []
    for ul in content.find_all("ul"):
        head = ul.find_previous(["h2", "h3"])
        htxt = _clean(head.get_text(" ")) if head else ""
        semi = htxt.startswith("Semiannual")
        if not (semi or "Issued" in htxt):
            continue  # navigation lists such as the fiscal-year link list
        for li in ul.find_all("li", recursive=False):
            text = _clean(li.get_text(" "))
            dates = list(DATE_RE.finditer(text))
            if not dates:
                raise ValueError(f"loc: no date in list item at {page_url}: {text[:120]}")
            d = dates[-1]
            month, year = MONTHS.index(d.group(1)) + 1, int(d.group(2))
            if semi:
                day = 31 if month == 3 else 30 if month == 9 else None
                if day is None:
                    raise ValueError(f"loc: semiannual period not Mar/Sep: {text}")
            else:
                day = 1
            title = text[: d.start()].strip(" ,.")
            m = NUM_RE.match(title)
            number = ""
            if m:
                number, title = m.group(1), title[m.end():]
            pdf = ""
            for a in li.find_all("a", href=True):
                if not _clean(a.get_text(" ")).lower().startswith("text version"):
                    pdf = urljoin(page_url, a["href"])
                    break
            if semi:
                title = f"Semiannual Report to Congress, period ending {d.group(1)} {year}"
            stem = pdf.rsplit("/", 1)[-1].rsplit(".", 1)[0] if pdf else ""
            rid = number or stem or f"{_slug(title)}-{year}-{month:02d}"
            rows.append({
                "oig": OIG, "report_id": rid, "title": title, "date": f"{year:04d}-{month:02d}-{day:02d}",
                "url": page_url, "pdf_url": pdf,
                "report_type": "semiannual report" if semi else _report_type(title), "summary": "",
            })
    if not rows:
        raise ValueError(f"loc: zero rows (layout changed) at {page_url}")
    return rows


def fetch(get=None) -> tuple[list[dict], dict]:
    if get is None:
        from src.http import get
    index = get(BASE)
    years = sorted(set(re.findall(r"/reports/fiscal-year-(\d{4})/", index)))
    if not years:
        raise ValueError("loc: no fiscal-year links on index (layout changed)")
    pages = [(BASE, index)] + [(f"{BASE}fiscal-year-{y}/", None) for y in years]
    rows, seen, per_page = [], {}, {}
    for url, text in pages:
        if text is None:
            text = get(url)
        got = parse(text, url)
        per_page[url] = len(got)
        for r in got:
            k = (r["report_id"], r["date"], r["title"])
            if k in seen:
                raise ValueError(f"loc: duplicate row {k} on {url} and {seen[k]}")
            seen[k] = url
            rows.append(r)
    rows.sort(key=lambda r: (r["date"], r["report_id"]))
    return rows, {"pages": per_page, "fiscal_years": years}
