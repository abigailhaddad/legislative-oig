"""Plain, polite HTTP: honest User-Agent, 2 s between requests, no evasion. A blocked response raises."""
import time

import requests

UA = "legislative-oig-mirror/0.1 (public reports mirror; GitHub Actions)"
_last = [0.0]


def get(url: str, params: dict | None = None) -> str:
    wait = 2.0 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=60)
    _last[0] = time.time()
    r.raise_for_status()
    return r.text
