from __future__ import annotations

import time

import requests

from . import SourceError

USER_AGENT = "macropricer/0.1 (public research site; read-only)"


def get(url: str, params: dict | None = None, timeout: float = 20, retries: int = 2) -> requests.Response:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            r = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT})
            if r.status_code == 429 or r.status_code >= 500:
                raise SourceError(f"HTTP {r.status_code} from {url}")
            r.raise_for_status()
            return r
        except (requests.RequestException, SourceError) as e:
            last = e
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise SourceError(f"GET {url} failed: {last}")


def get_json(url: str, params: dict | None = None, **kw) -> dict:
    r = get(url, params, **kw)
    try:
        return r.json()
    except ValueError as e:
        raise SourceError(f"non-JSON response from {url}") from e
