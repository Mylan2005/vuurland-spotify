"""Radioflow's RTBF JAM recently played section, read-only and fail closed."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup, NavigableString, Tag

URL = "https://radioflow.be/fr/stations/rtbf-jam-be"
CLOCK = re.compile(r"(?:[01]?\d|2[0-3]):[0-5]\d")
NON_MUSIC = re.compile(r"^(?:silent\s+beep\b|jam\s*[-–—]\s*jam\s+hot\b|(?:rtbf\s+)?jam\s+(?:hot|jingle|ident|promo)\b|(?:jingle|station\s+id|publicit[eé]|advertisement|interview)(?:\b|$))", re.I)

def clean(a,t):
    return bool(a and t and len(a)<=150 and len(t)<=300
                and a.casefold() not in {"jam","rtbf jam","rtbf - jam.","rtbf","radioflow","jingle"}
                and not NON_MUSIC.search(a) and not NON_MUSIC.search(t))

def parse_history(html, now=None):
    soup = BeautifulSoup(html, "html.parser")
    heading = next((h for h in soup.find_all("h2") if
                    h.get_text(" ",strip=True).casefold() == "titres récemment diffusés"), None)
    if heading is None:
        return []
    headings = []
    for h in heading.find_all_next(["h2","h3"]):
        if h.name == "h2":
            break
        headings.append(h)
    rows, seen, clocks = [], set(), []
    for h in headings:
        title = h.get_text(" ", strip=True)
        parts = []
        stamp = None
        for el in h.next_elements:
            if isinstance(el, Tag) and el.name in {"h2","h3"}:
                break
            if not isinstance(el, NavigableString) or h in el.parents:
                continue
            if any(p.name in {"script","style","svg","noscript"} for p in el.parents if isinstance(p,Tag)):
                continue
            val = str(el).strip()
            if not val:
                continue
            if CLOCK.fullmatch(val) or val.casefold() == "maintenant":
                stamp = val
                break
            parts.append(val)
        if stamp is None:
            continue
        if CLOCK.fullmatch(stamp):
            clocks.append(stamp)
        artist = " ".join(parts)
        key = (artist.casefold(),title.casefold())
        if clean(artist,title) and key not in seen:
            seen.add(key)
            rows.append((artist,title))
    # Never ingest the weekly charts or a cached old recent-play page.
    now = now or datetime.now(ZoneInfo("Europe/Brussels"))
    mins = now.hour*60 + now.minute
    if not clocks or min((mins - (int(c.split(":")[0])*60+int(c.split(":")[1])))%1440 for c in clocks)>90:
        return []
    return rows[:20]

def fetch_tracks():
    try:
        r = requests.get(URL, headers={"User-Agent":"Mozilla/5.0 VuurlandRadioMetadata/1.0"},timeout=(5,12))
        r.raise_for_status()
        return parse_history(r.text)
    except (requests.RequestException, ValueError, TypeError) as error:
        print(f"RTBF JAM: bron tijdelijk onbereikbaar ({type(error).__name__})")
        return []
