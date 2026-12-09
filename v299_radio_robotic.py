"""Radio Robotic dated RadioBox history: title - artist - album."""
import re
from bs4 import BeautifulSoup
from vuurland_music_policy import global_music_reject_reason

URL="https://onlineradiobox.com/nz/robotic/playlist/?lang=en"
NAME="Radio Robotic"

def parse_history(html):
    result=[]
    seen=set()
    for row in BeautifulSoup(html,"html.parser").find_all("tr"):
        cells=row.find_all("td")
        if len(cells)<2 or not re.fullmatch(r"\d{1,2}:\d{2}",cells[0].get_text(" ",strip=True)):
            continue
        entry=cells[1].get_text(" ",strip=True)
        # Preserve the empty trailing album marker; do not guess ambiguous
        # multi-delimiter tracks or undocumented two-field orientation.
        parts=re.split(r"\s+-\s+",entry)
        if entry.endswith(" -"):
            parts=re.split(r"\s+-\s+",entry[:-2])+[""]
        if len(parts)!=3:
            continue
        title,artist,_album=(x.strip() for x in parts)
        if not title or not artist or title.casefold()==artist.casefold():
            continue
        if global_music_reject_reason(artist,title):
            continue
        if re.fullmatch(r"(?:radio robotic|station\s*id|jingle|sweeper|commercial|radio spot|promo)",artist,re.I):
            continue
        if len(artist)>150 or len(title)>300:
            continue
        key=(artist.casefold(),title.casefold())
        if key not in seen:
            seen.add(key)
            result.append((artist,title))
    return result

def fetch_tracks(fetch):
    response=fetch(URL,NAME)
    return parse_history(response.text) if response is not None else []
