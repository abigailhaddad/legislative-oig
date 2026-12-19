"""Architect of the Capitol OIG: https://www.aocoig.gov/reports (one Drupal listing of every report type, ?page=N)."""
import re
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

KEY = "aoc"
OIG = "Architect of the Capitol OIG"
BASE = "https://www.aocoig.gov"
LIST_URL = BASE + "/reports"


def _date(text: str, ctx: str) -> str:
    try:
        return datetime.strptime(" ".join(text.split()), "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError as e:
        raise ValueError(f"aoc: unreadable date {text!r} ({ctx})") from e


def parse(page_text: str, page_url: str) -> list[dict]:
    """Parse one listing page (/reports?page=N) into rows (no PDF yet; see parse_detail)."""
    soup = BeautifulSoup(page_text, "html.parser")
    rows = []
    for div in soup.select("div.views-row"):
        a = div.select_one(".views-field-title a[href]")
        t = div.select_one(".views-field-field-date-issued time")
        if a is None or t is None:
            raise ValueError("aoc: listing row without title link or date")
        url = urljoin(page_url, a["href"])
        path = url.split(BASE)[-1].strip("/").split("/")  # reports/<type>/<slug>
        slug = path[-1]
        rtype = path[1].replace("-", " ") if len(path) > 2 else ""
        rows.append({
            "oig": OIG, "report_id": slug, "title": " ".join(a.get_text().split()),
            "date": _date(t.get_text(), url), "url": url, "pdf_url": "",
            "report_type": rtype, "summary": "",
        })
    if not rows:
        raise ValueError("aoc: zero rows on listing page (layout changed?)")
    return rows


def max_page(page_text: str) -> int:
    pages = [int(n) for n in re.findall(r'href="\?page=(\d+)"', page_text)]
    return max(pages) if pages else 0


def parse_detail(page_text: str, page_url: str) -> dict:
    """Report number, type, date and PDF link from a report's own page."""
    soup = BeautifulSoup(page_text, "html.parser")
    out = {}
    num = soup.select_one(".reports__field-report-number .field__item")
    if num and num.get_text(strip=True):
        out["report_id"] = num.get_text(strip=True)
    typ = soup.select_one(".reports__field-report-type .field__item")
    if typ and typ.get_text(strip=True):
        out["report_type"] = typ.get_text(strip=True).lower()
    d = soup.select_one(".reports__field-date-issued time")
    if d:
        out["date"] = _date(d.get_text(), page_url)
    pdf = soup.select_one(".reports__field-read-report-pdf a[href]")
    if pdf:
        out["pdf_url"] = urljoin(page_url, pdf["href"])
    return out


def fetch(get=None, known: dict | None = None) -> tuple[list[dict], dict]:
    """known: stored rows by url. A listed report whose url, title and date match a stored row reuses it (no detail request)."""
    known = known or {}
    if get is None:
        from src.http import get
    first = get(LIST_URL)
    last = max_page(first)
    rows = parse(first, LIST_URL)
    for n in range(1, last + 1):
        rows += parse(get(f"{LIST_URL}?page={n}"), f"{LIST_URL}?page={n}")
    seen, uniq = set(), []
    for r in rows:
        if r["url"] not in seen:
            seen.add(r["url"])
            uniq.append(r)
    reused = 0
    for r in uniq:
        k = known.get(r["url"])
        if k and k.get("title") == r["title"] and k.get("date") == r["date"]:
            r.update({f: k[f] for f in ("report_id", "pdf_url", "report_type", "summary") if f in k})
            reused += 1
            continue
        det = parse_detail(get(r["url"]), r["url"])
        if det.get("date") and det["date"] != r["date"]:
            raise ValueError(f"aoc: date mismatch list vs detail for {r['url']}")
        r.update({k: v for k, v in det.items() if v})
    return uniq, {"pages": last + 1, "listed": len(rows), "duplicates": len(rows) - len(uniq), "reused": reused}
