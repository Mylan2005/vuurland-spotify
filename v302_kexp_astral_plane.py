"""KEXP Astral Plane only, using the broadcaster's public as-played API."""
import json
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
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

def read_episode(now, fetch=fetch_json, *, program=PROGRAM, program_name="Astral Plane", weekday=2, hour=19, duration=3):
    # KEXP's verified time-range filters, with exact programme identity.
    # Wednesdays 19:00 Seattle time; timezone-aware across DST.
    local=now.astimezone(ZoneInfo("America/Los_Angeles"))
    date=local.date()-timedelta(days=(local.weekday()-weekday)%7)
    scheduled=datetime.combine(date,datetime.min.time(),tzinfo=local.tzinfo)+timedelta(hours=hour)
    if scheduled>local:
        scheduled-=timedelta(days=7)
    def utc(dt):
        return dt.astimezone(timezone.utc).isoformat().replace("+00:00","Z")
    eligible=[]
    for slot in (scheduled,scheduled-timedelta(days=7)):
        shows=fetch("shows/",{"limit":25,
            "start_time_after":utc(slot-timedelta(minutes=10)),
            "start_time_before":utc(slot+timedelta(minutes=10))})
        for row in shows["results"]:
            if (type(row.get("program")) is not int or row.get("program_name")!=program_name
                    or (program is not None and row.get("program")!=program)):
                continue
            if type(row.get("id")) is not int:
                continue
            start=stamp(row["start_time"])
            if slot-timedelta(minutes=10)<=start<=min(now,slot+timedelta(minutes=10)) and type(row.get("id")) is int:
                eligible.append((start,row["id"],slot))
        if eligible:
            break
    if not eligible:
        return []
    start,sid,slot=max(eligible)
    params={"limit":100,"airdate_after":utc(slot),
            "airdate_before":utc(min(now,slot+timedelta(hours=duration)))}
    # A three-hour show normally has fewer than 100 records; support pagination
    # without following arbitrary server-provided URLs.
    records=[]
    for offset in range(0,400,100):
        page=fetch("plays/",dict(params,offset=offset))
        rows=page["results"]
        if not isinstance(rows,list):
            return []
        records.extend(row for row in rows if row.get("show")==sid)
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
        if not max(start,slot)<=at<=min(now,slot+timedelta(hours=duration)):
            continue
        ns=round(at.timestamp()*1e9)
        key=(ns,a,t)
        if key not in seen:
            seen.add(key)
            result.append(key)
    return result

def _fetch_cached(reader, filename, name):
    tmp=os.environ.get("RUNNER_TEMP")
    path=Path(tmp)/filename if tmp else None
    try:
        if path and path.is_file() and 0<=time.time()-path.stat().st_mtime<TTL:
            rows=json.loads(path.read_text(encoding="utf-8"))
        else:
            rows=reader(datetime.now(timezone.utc))
            if path and rows:
                p=path.with_suffix(".tmp")
                p.write_text(json.dumps(rows,ensure_ascii=False),encoding="utf-8")
                p.replace(path)
        return Plays([tuple(x) for x in rows])
    except (requests.RequestException,OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
        print(f"{name}: metadata unavailable ({type(exc).__name__})")
        return Plays()

def new_arrivals(tracks,current,cache):
    return cursor_arrivals(tracks,current,cache,state=STATE)

def fetch_tracks():
    return _fetch_cached(read_episode, "vuurland_kexp_astral_plane.json", NAME)

MECHANICAL_STATE="__v312_kexp_mechanical_breakdown_cursor_ns"

def read_mechanical(now, fetch=fetch_json):
    # Official KEXP schedule: late Friday / early Saturday, 01:00–03:00
    # Pacific. Resolve the numeric program from an exact named show record
    # rather than guessing an unverified program ID.
    return read_episode(now, fetch, program=None, program_name="Mechanical Breakdown",
                        weekday=5, hour=1, duration=2)

def fetch_mechanical_tracks():
    return _fetch_cached(read_mechanical, "vuurland_kexp_mechanical_breakdown.json",
                         "KEXP Mechanical Breakdown")

def mechanical_arrivals(tracks,current,cache):
    # First successful poll establishes a live baseline, not a backfill.
    rows=getattr(tracks,"rows",[])
    if not rows or len(rows)!=len(current):
        return []
    if MECHANICAL_STATE not in cache:
        cache[MECHANICAL_STATE]=max(row[0] for row in rows)
        return []
    return cursor_arrivals(tracks,current,cache,state=MECHANICAL_STATE)

PACIFIC_STATE="__v320_kexp_pacific_notions_cursor_ns"

def read_pacific(now, fetch=fetch_json):
    # Official programme 24, Sunday 06:00–09:00 Seattle time.
    return read_episode(now, fetch, program=24, program_name="Pacific Notions",
                        weekday=6, hour=6, duration=3)

def fetch_pacific_tracks():
    return _fetch_cached(read_pacific, "vuurland_kexp_pacific_notions.json",
                         "KEXP Pacific Notions")

def pacific_arrivals(tracks,current,cache):
    # Establish a live baseline, without importing an earlier episode.
    rows=getattr(tracks,"rows",[])
    if not rows or len(rows)!=len(current):
        return []
    if PACIFIC_STATE not in cache:
        cache[PACIFIC_STATE]=max(row[0] for row in rows)
        return []
    return cursor_arrivals(tracks,current,cache,state=PACIFIC_STATE)
