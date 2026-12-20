"""Plain, polite HTTP: honest User-Agent, 2 s between requests, no evasion. A blocked response raises.

A connection that drops mid-response (or never opens) is retried up to 3 attempts, 10 s apart, and each retry is printed.
HTTP error statuses (403, 404, 5xx) are not retried: they raise on the first response."""
import time

import requests

UA = "legislative-oig-mirror/0.1 (public reports mirror; GitHub Actions)"
ATTEMPTS = 3
RETRY_WAIT = 10.0
DROPPED = (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError)
_last = [0.0]


def _get_once(url: str, params: dict | None) -> str:
    wait = 2.0 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    try:
        r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=60)
    finally:
        _last[0] = time.time()
    r.raise_for_status()
    return r.text


def get(url: str, params: dict | None = None) -> str:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return _get_once(url, params)
        except DROPPED as exc:
            if attempt == ATTEMPTS:
                raise
            print(f"  dropped connection on {url} (attempt {attempt}/{ATTEMPTS}): {type(exc).__name__}; retrying in {RETRY_WAIT:.0f} s")
            time.sleep(RETRY_WAIT)
