# legislative-oig

A daily mirror of the report lists published by legislative-branch inspectors general (Architect of the Capitol, Library of Congress,
Government Publishing Office), as one table in a private Hugging Face dataset.

**Method.** Each source reads the office's own website with plain requests (honest User-Agent, 2 seconds between requests). A daily
GitHub Actions run fetches every list, merges new reports into `reports.parquet` keyed by (office, report id), and records the day each
report was first seen and the day any field last changed. A connection that drops mid-download is retried twice, 10 seconds
apart; error statuses are not retried. A source that fails keeps its stored rows, and the run opens an issue.

**Weaknesses.**
- Only the offices whose own sites answer plain requests are read. The Government Accountability Office OIG, the Capitol Police OIG and
  oversight.gov refuse or fail plain requests, so they are not read, and no workaround is used.
- `date` is the date the site shows; `first_seen` is when this job saw it. The two differ for anything published before the first run.
- Layout changes break a parser. Each parser fails loudly on a page with no rows or an unreadable date instead of skipping.
- Summaries are the sites' own text; the PDFs are linked, not downloaded or read.

Tests read saved pages only (`tests/data`). Spec for sources: `SPEC.md`.
