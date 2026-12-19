import pandas as pd

from src.refresh import FIELDS, merge


def row(rid, title="t", date="2026-01-01"):
    return dict(oig="X", report_id=rid, title=title, date=date, url="u", pdf_url="", report_type="audit", summary="")


def test_new_rows_changed_rows_and_failed_sources_are_kept():
    first = merge(pd.DataFrame(), [row("1"), row("2")], "2026-12-01")
    assert list(first.first_seen) == ["2026-12-01"] * 2
    second = merge(first, [row("1", title="renamed"), row("3", date="2026-12-02")], "2026-12-05")   # row 2 not seen: kept
    by = second.set_index("report_id")
    assert set(by.index) == {"1", "2", "3"}
    assert by.loc["1", "title"] == "renamed" and by.loc["1", "first_seen"] == "2026-12-01" and by.loc["1", "last_changed"] == "2026-12-05"
    assert by.loc["2", "last_changed"] == "2026-12-01" and by.loc["3", "first_seen"] == "2026-12-05"
    assert list(second.columns[:2]) == ["oig", "report_id"] and set(FIELDS) <= set(second.columns)
