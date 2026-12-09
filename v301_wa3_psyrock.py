"""Wa3 Psyrock: elapsed slots from the broadcaster's public weekly playout plan.

Scheduled music, not an independent as-played log. Never ingest the whole
Random station, on-demand catalogue, future tracks, or audio files.
"""
import json
import math
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from v282_caprice_post_metal import Plays, new_arrivals as cursor_arrivals

URL = "https://wa3.live/api/program-fresh?ch=Random"
NAME = "Wa3 Psyrock"
STATE = "__v301_wa3_psyrock_cursor_ns"
TZ = ZoneInfo("Europe/Paris")
TTL = 1800

def parse_program(data, now=None):
    """Only the most recent completed 03:00–06:00 Psyrock slot.
    Station's JS defines the programme day as 06:00 to 06:00,
    and week position as Sunday=0 plus local seconds of day.
    """
    now = (now or datetime.now(timezone.utc)).astimezone(TZ)
    if not isinstance(data, dict):
        return Plays()
    try:
        updated = float(data["updated"])
        age = now.timestamp()-updated
        if not (math.isfinite(updated) and 0 <= age <= 7*86400
                and data.get("week") is True and data.get("period")==604800
                and data.get("tz")=="Europe/Paris" and data.get("skipOffset")==0):
            return Plays()
        date=now.date() if now.hour>=6 else now.date()-timedelta(days=1)
        day=(date.weekday()+1)%7
        showday=(day-1)%7
        randomdays=data["randomDays"]
        if len(randomdays)!=7 or randomdays[showday] is not False:
            return Plays()
        shows=[x for x in data["weekShows"] if x.get("day")==showday
               and x.get("t")=="03:00"]
        if len(shows)!=1 or shows[0].get("name")!="Psyrock" or shows[0].get("end")!="06:00" or shows[0].get("playlists")!=["Psyrock"]:
            return Plays()
        order,starts=data["order"],data["starts"]
        if not isinstance(order,list) or not isinstance(starts,list) or len(order)!=len(starts) or not order:
            return Plays()
        if any(not isinstance(s,(int,float)) or not math.isfinite(s) or not 0<=s<604800 for s in starts):
            return Plays()
        if any(a>=b for a,b in zip(starts,starts[1:])):
            return Plays()
        music={m["src"]:m for m in data["library"]["music"] if isinstance(m,dict) and isinstance(m.get("src"),str)}
        lo,hi=day*86400+10800,day*86400+21600
        midnight=datetime.combine(date,datetime.min.time(),tzinfo=TZ)
        rows=[]
        for start,src in zip(starts,order):
            if not lo<=start<hi or not isinstance(src,str) or not src.startswith("audio/Psyrock/"):
                continue
            m=music.get(src)
            if not m:
                continue
            # Metadata from exact music record, never filename guessing.
            artist,title=m.get("artist"),m.get("title")
            if not isinstance(artist,str) or not isinstance(title,str):
                continue
            artist,title=artist.strip(),title.strip()
            if title.startswith("Psyrock/"):
                title=title[len("Psyrock/"):].strip()
            if not artist or not title or artist.casefold()=="unknown artist" or artist.casefold()==title.casefold() or len(artist)>150 or len(title)>300:
                continue
            at=(midnight+timedelta(seconds=start-day*86400)).timestamp()
            # A later publication cannot establish the previous schedule.
            if updated<=at<now.timestamp():
                rows.append((round(at*1e9),artist,title))
        return Plays(rows)
    except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
        return Plays()

def fetch_tracks():
    """Cache the public JSON on the runner for 30 minutes, no Spotify calls."""
    tmp=os.environ.get("RUNNER_TEMP")
    path=Path(tmp)/"vuurland_wa3_psyrock_program.json" if tmp else None
    try:
        if path and path.is_file() and 0<=time.time()-path.stat().st_mtime<TTL:
            data=json.loads(path.read_text(encoding="utf-8"))
        else:
            req=Request(URL,headers={"User-Agent":"Mozilla/5.0","Referer":"https://wa3.live/","Accept":"application/json"})
            with urlopen(req,timeout=12) as response:
                raw=response.read(12_000_001)
            if len(raw)>12_000_000:
                return Plays()
            data=json.loads(raw)
            if path:
                p=path.with_suffix(".tmp")
                p.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                p.replace(path)
        return parse_program(data)
    except (OSError,ValueError,TypeError) as exc:
        print(f"Wa3 Psyrock: metadata niet beschikbaar ({type(exc).__name__})")
        return Plays()

def new_arrivals(tracks,current,cache):
    return cursor_arrivals(tracks,current,cache,state=STATE)
