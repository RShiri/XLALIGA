"""Token-free fallback for FotMob's JSON API: read the same data out of the public HTML page.

Since 30 Nov 2026 every ``www.fotmob.com/api/data/*`` call without a signed ``x-mas`` header
answers 401. The site's own pages are still served to anyone, and each one embeds the payload
its API call would have returned in ``<script id="__NEXT_DATA__">`` → ``props.pageProps``:

  /api/data/leagues?id=87&season=2026%2F2027  →  /leagues/87/fixtures/x?season=2026-2027
      pageProps has fixtures / table / stats / details, like the API's league payload
  /api/data/matchDetails?matchId=N            →  /match/N
      pageProps has general / header / content (stats, shotmap, lineup, playerStats …)

``/api/data/matches?date=`` (the all-leagues day view) has no page equivalent, so the day
sweep in build_schedule.py still depends on the API; the season view replaces it anyway.
"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36")
_NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)


def page_url_for(api_url: str) -> "str | None":
    """The public page that embeds the same payload as ``api_url``, or None if there is none."""
    parts = urllib.parse.urlsplit(api_url)
    if parts.netloc != "www.fotmob.com" or not parts.path.startswith("/api/"):
        return None
    q = urllib.parse.parse_qs(parts.query)
    endpoint = parts.path.rsplit("/", 1)[-1]
    if endpoint == "leagues" and q.get("id"):
        url = f"https://www.fotmob.com/leagues/{q['id'][0]}/fixtures/x"
        if q.get("season"):
            url += "?season=" + urllib.parse.quote(q["season"][0].replace("/", "-"))
        return url
    if endpoint == "matchDetails" and q.get("matchId"):
        return f"https://www.fotmob.com/match/{q['matchId'][0]}"
    return None


def page_props(page_url: str, retries: int = 2) -> "dict | None":
    """``props.pageProps`` of a FotMob page, or None."""
    headers = {"User-Agent": UA, "Accept": "text/html", "Accept-Encoding": "gzip"}
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(page_url, headers=headers),
                                        timeout=30) as r:
                body = r.read()
            if body[:2] == b"\x1f\x8b":
                body = gzip.decompress(body)
            m = _NEXT_DATA.search(body.decode("utf-8", "replace"))
            props = json.loads(m.group(1)).get("props", {}).get("pageProps") if m else None
            return props if isinstance(props, dict) and props else None
        except (OSError, ValueError) as exc:
            if attempt == retries:
                print(f"  ! page fallback {page_url}: {exc}")
                return None
            time.sleep(1.5 * attempt)
    return None


def fetch_via_page(api_url: str, verbose: bool = True) -> "dict | None":
    """The API payload for ``api_url`` read from its public page, or None."""
    page = page_url_for(api_url)
    if not page:
        return None
    props = page_props(page)
    if props and verbose:
        print(f"  ↳ read from the public page instead ({page})")
    return props
