"""Fetch every source, merge into one table keyed by (oig, report_id, url), push reports.parquet to the private HF dataset.

A source that raises is reported and its old rows are kept (never dropped); the job then exits non-zero so the health issue opens.
New rows get first_seen = today (UTC); rows already stored keep theirs. If a stored row's fields changed, last_changed is set.
usage: python src/refresh.py [--no-push]      needs HF_TOKEN (write) unless --no-push
"""
import datetime as dt
import importlib
import inspect
import io
import os
import sys

import pandas as pd

REPO = os.environ.get("HF_REPO", "abigailhaddad/legislative-oig-reports")
SOURCES = ["aoc", "loc", "gpo"]
FIELDS = ["oig", "report_id", "title", "date", "url", "pdf_url", "report_type", "summary"]


def merge(old: pd.DataFrame, new_rows: list[dict], today: str) -> pd.DataFrame:
    new = pd.DataFrame(new_rows, columns=FIELDS).astype(str)
    key = ["oig", "report_id", "url"]   # report ids repeat in AOC (different reports) and LOC/GPO rows share a listing url: only the pair is unique
    if old.empty:
        new["first_seen"], new["last_changed"] = today, today
        return new.sort_values(["date", "oig", "report_id"], ascending=[False, True, True]).reset_index(drop=True)
    m = old.merge(new, on=key, how="outer", suffixes=("", "_new"), indicator=True)
    for f in [f for f in FIELDS if f not in key]:
        changed = (m["_merge"] == "both") & (m[f] != m[f + "_new"])
        m.loc[changed, "last_changed"] = today
        m[f] = m[f + "_new"].where(m["_merge"] != "left_only", m[f]).where(m["_merge"] != "both", m[f + "_new"])
    only_new = m["_merge"] == "right_only"
    m.loc[only_new, ["first_seen", "last_changed"]] = today
    m = m[key + [f for f in FIELDS if f not in key] + ["first_seen", "last_changed"]]
    return m.sort_values(["date", "oig", "report_id"], ascending=[False, True, True]).reset_index(drop=True)


def main(push: bool = True) -> int:
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    old = pd.DataFrame()
    if push:
        from huggingface_hub import hf_hub_download
        try:
            old = pd.read_parquet(hf_hub_download(REPO, "reports.parquet", repo_type="dataset", token=os.environ["HF_TOKEN"]))
        except Exception as exc:  # noqa: BLE001
            if "404" not in str(exc) and "EntryNotFound" not in type(exc).__name__:
                raise
    known = {r["url"]: r for r in old.to_dict("records")} if len(old) else {}
    rows, failed = [], []
    for k in SOURCES:
        try:
            fetch = importlib.import_module(f"src.sources.{k}").fetch
            r, info = fetch(known=known) if "known" in inspect.signature(fetch).parameters else fetch()
            print(f"{k}: {len(r)} rows {info}")
            rows += r
        except Exception as exc:  # noqa: BLE001
            failed.append(k)
            print(f"{k}: FAILED {type(exc).__name__}: {exc}")
    merged = merge(old, rows, today)
    # a failed source keeps its stored rows: merge() is an outer join, so nothing is dropped
    print(f"total {len(merged)} rows (was {len(old)}); failed sources: {failed or 'none'}")
    assert len(merged) >= len(old), "rows disappeared"
    if push:
        from huggingface_hub import HfApi
        buf = io.BytesIO()
        merged.to_parquet(buf, index=False)
        HfApi(token=os.environ["HF_TOKEN"]).upload_file(path_or_fileobj=buf.getvalue(), path_in_repo="reports.parquet",
                                                         repo_id=REPO, repo_type="dataset", commit_message=f"refresh {today}: {len(merged)} rows")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main("--no-push" not in sys.argv))
