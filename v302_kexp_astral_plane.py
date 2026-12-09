"""KEXP Astral Plane only, using the broadcaster's public as-played API."""
import json
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from v282_caprice_post_metal import Plays, new_arrivals as cursor_arrivals

NAME="KEXP Astral Plane"
STATE="__v302_kexp_astral_plane_cursor_ns"
ROOT="https://api.kexp.org/v2/"
PROGRAM=38
TTL=900

def stamp(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Missing timezone")
    return dt

def fetch_json(path,params):
    r=requests.get(ROOT+path,params=params,timeout=(4,10),
        headers={"User-Agent":"Vuurland radio metadata","Accept":"application/json"})
    r.raise_for_status()
    return r.json()

def read_episode(now, fetch=fetch_json):
    # No other programme, even if an upstream filter stops working.
    shows=fetch("shows/",{"program":PROGRAM,"limit":5,
        "start_time_after":(now-timedelta(days=14)).isoformat()})
    eligible=[]
    for row in shows["results"]:
        if row.get("program")!=PROGRAM or row.get("program_name")!="Astral Plane":
            continue
        start=stamp(row["start_time"])
        if now-timedelta(days=14)<=start<=now and type(row.get("id")) is int:
            eligible.append((start,row["id"]))
    if not eligible:
        return []
    start,sid=max(eligible)
    params={"show":sid,"limit":100,
            "airdate_after":start.isoformat(),
            "airdate_before":min(now,start+timedelta(hours=4)).isoformat()}
    # A three-hour show normally has fewer than 100 records; support pagination
    # without following arbitrary server-provided URLs.
    records=[]
    for offset in range(0,400,100):
        page=fetch("plays/",dict(params,offset=offset))
        rows=page["results"]
        if not isinstance(rows,list) or any(row.get("show")!=sid for row in rows):
            return []
        records.extend(rows)
        if len(rows)<100:
            break
    else:
        return []
    result=[]
    seen=set()
    for row in records:
        if row.get("play_type")!="trackplay":
            continue
        a,t=row.get("artist"),row.get("song")
        if not isinstance(a,str) or not isinstance(t,str):
            continue
        a,t=a.strip(),t.strip()
        if not a or not t or len(a)>150 or len(t)>300 or a.casefold()=="unknown artist":
            continue
        at=stamp(row["airdate"])
        if not start<=at<=min(now,start+timedelta(hours=4)):
            continue
        ns=round(at.timestamp()*1e9)
        key=(ns,a,t)
        if key not in seen:
            seen.add(key)
            result.append(key)
    return result

def fetch_tracks():
    tmp=os.environ.get("RUNNER_TEMP")
    path=Path(tmp)/"vuurland_kexp_astral_plane.json" if tmp else None
    try:
        if path and path.is_file() and 0<=time.time()-path.stat().st_mtime<TTL:
            rows=json.loads(path.read_text(encoding="utf-8"))
        else:
            rows=read_episode(datetime.now(timezone.utc))
            if path and rows:
                p=path.with_suffix(".tmp")
                p.write_text(json.dumps(rows,ensure_ascii=False),encoding="utf-8")
                p.replace(path)
        return Plays([tuple(x) for x in rows])
    except (requests.RequestException,OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
        print(f"{NAME}: metadata unavailable ({type(exc).__name__})")
        return Plays()

def new_arrivals(tracks,current,cache):
    return cursor_arrivals(tracks,current,cache,state=STATE)
