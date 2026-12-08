"""Indie Folk history, separate from the Post Metal recorder.
Read public recently played metadata only. Unavailable or stale feeds fail closed.
No Spotify API calls, no fabricated tracks, no retrospective backfill.
"""
import re
import requests
from bs4 import BeautifulSoup
URL = "https://fulldial.com/radio-caprice-indie-folk-ru/playlist/"

def parse_history(html):
    soup = BeautifulSoup(html, "html.parser")
    heading = next((h for h in soup.find_all(["h1", "h2"]) if "recently played on radio caprice - indie folk" in h.get_text(" ", strip=True).casefold()), None)
    if heading is None:
        return []
    if "stream unavailable right now" in soup.get_text(" ", strip=True).casefold():
        return []
    table = heading.find_next("table")
    if table is None:
        return []
    out, seen = [], set()
    for tr in table.find_all("tr"):
        cells = tr.find_all("td", recursive=False)
        if len(cells) != 3:
            continue
        stamp, a, t = [c.get_text(" ", strip=True) for c in cells]
        if not re.fullmatch(r"\d{1,2}:\d{2}(?:\s*[AP]M)?", stamp, re.I):
            continue
        if not a or not t or len(a)>150 or len(t)>300:
            continue
        if a.casefold() in {"radio caprice", "radio caprice - indie folk", "station id", "jingle"} or t.casefold() in {"jingle", "station id", "advertisement"}:
            continue
        key = (a.casefold(), t.casefold())
        if key not in seen:
            seen.add(key)
            out.append((a,t))
    return out[:40]

def fetch_tracks():
    try:
        r = requests.get(URL, headers={"User-Agent":"VuurlandSpotifySync/1.0"}, timeout=(5,10))
        r.raise_for_status()
        return parse_history(r.text)
    except (requests.RequestException, ValueError, TypeError) as error:
        print(f"Radio Caprice Indie Folk: bron tijdelijk onbereikbaar ({type(error).__name__})")
        return []
