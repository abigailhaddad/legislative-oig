"""Health check on the pushed table: every source present, nothing missing a date or link, newest date per source printed.
Exits non-zero (the workflow then opens an issue) if a source has no rows or any row lacks a title, date or url."""
import os
import sys

import pandas as pd
from huggingface_hub import hf_hub_download

REPO = os.environ.get("HF_REPO", "abigailhaddad/legislative-oig-reports")
df = pd.read_parquet(hf_hub_download(REPO, "reports.parquet", repo_type="dataset", token=os.environ["HF_TOKEN"]))
bad = 0
for oig, g in df.groupby("oig"):
    print(f"{oig}: {len(g)} reports, newest {g['date'].max()}, oldest {g['date'].min()}")
    miss = g[(g.title == "") | (g.date == "") | (g.url == "")]
    if len(miss):
        bad += 1
        print(f"  {len(miss)} rows missing title/date/url")
if df.duplicated(["oig", "report_id", "url"]).any():
    bad += 1
    print("duplicate keys")
if df["oig"].nunique() < 3:
    bad += 1
    print("a source has no rows")
sys.exit(1 if bad else 0)
