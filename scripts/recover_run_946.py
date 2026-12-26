"""One-time, fail-closed recovery of the original run #946 state.
Runs exclusively inside the repository's existing sync job. Never emits
contents, never requests Spotify, never changes any playlist directly.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

FILES = {"vuurland_seen.json": list, "vuurland_live_queue.json": list,
         ".vuurland_spotify_cache.json": dict}
EXPECTED_BASE = {
    ".vuurland_spotify_cache.json": "d083952d87323bb358faefb645edbffa12e89ebd",
    "spotify_scan_status.json": "cfe3c2ffb10ab69dc32d760c7ca5b0d17f776045",
    "vuurland_live_queue.json": "765613ccee4be8d5344ae60846ba90d0f0ddf910",
    "vuurland_seen.json": "fe51488c7066f6687ef680d6bfaa4f7768ef205c",
}
MARKER = "scripts/.recovered-run-946"

def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def validate(base, recovered, expected):
    if any(not (base/name).is_file() or blob(base/name) != sha
           for name, sha in expected.items()):
        raise ValueError("base changed")
    if set(p.name for p in recovered.iterdir()) != set(FILES):
        raise ValueError("unexpected recovery files")
    for name, kind in FILES.items():
        p = recovered/name
        if p.is_symlink() or not p.is_file():
            raise ValueError("unexpected recovery file type")
        with p.open(encoding="utf-8") as handle:
            if not isinstance(json.load(handle), kind):
                raise ValueError("unexpected JSON structure")
    old=json.loads((base/".vuurland_spotify_cache.json").read_text(encoding="utf-8"))
    new=json.loads((recovered/".vuurland_spotify_cache.json").read_text(encoding="utf-8"))
    for name in ("__vuurland_active_playlist_id", "__vuurland_active_volume"):
        if not old.get(name) or new.get(name) != old.get(name):
            raise ValueError("playlist destination changed")
    old_count=old.get("__vuurland_active_playlist_count")
    new_count=new.get("__vuurland_active_playlist_count")
    if not isinstance(old_count,int) or not isinstance(new_count,int) or new_count != old_count+1:
        raise ValueError("addition count not consistent")
    if float(new.get("__v150_next_spotify_round_at",0) or 0) < float(old.get("__v150_next_spotify_round_at",0) or 0):
        raise ValueError("Spotify slot regressed")

def _radio_helpers(base):
    # Reuse the exact pure identity functions from the same sync source
    # without importing its runtime, reading credentials or calling Spotify.
    tree=ast.parse((base/"vuurland_sync.py").read_text(encoding="utf-8"))
    names={"normalize_match","normalize_radio_artists","v71_core_song_title"}
    selected=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    if {n.name for n in selected}!=names:
        raise ValueError("identity helpers missing")
    scope={}
    exec(compile(ast.Module(body=selected,type_ignores=[]),"<radio helpers>","exec"),scope)
    return scope

def partial_snapshot(base,recovered,technical,expected):
    # The actual recovery artifact can lack the hidden cache. In that case
    # retain EVERY existing cached identity, recover the original queue, and
    # only mark the exact radio identity of the confirmed unsaved addition.
    # Do not invent a Spotify URI or ISRC.
    if any(not (base/name).is_file() or blob(base/name)!=sha for name,sha in expected.items()):
        raise ValueError("base changed")
    if set(p.name for p in recovered.iterdir())!={"vuurland_seen.json","vuurland_live_queue.json"}:
        raise ValueError("unexpected partial recovery files")
    for name in ("vuurland_seen.json","vuurland_live_queue.json"):
        p=recovered/name
        if p.is_symlink() or not p.is_file() or not isinstance(json.loads(p.read_text(encoding="utf-8")),list):
            raise ValueError("invalid partial recovery structure")
    if technical is None or technical.is_symlink() or not technical.is_file():
        raise ValueError("missing diagnostic")
    lines=technical.read_text(encoding="utf-8",errors="strict").splitlines()
    pushed=[i for i,line in enumerate(lines) if "Sync-state opgeslagen op GitHub" in line]
    if not pushed:
        raise ValueError("missing successful baseline push")
    suffix=[line.strip() for line in lines[pushed[-1]+1:]]
    adds=[line[len("✅ Toegevoegd: "):] for line in suffix if line.startswith("✅ Toegevoegd: ")]
    if (len(adds)!=1 or not any("State kon niet veilig naar GitHub worden gepusht" in line for line in suffix)
            or not any("Lokale state als herstelartifact bewaard" in line for line in suffix)
            or any("Spotify-pauze (429, 403 of tijdelijke 5xx)" in line or "QUOTA_EXCEEDED" in line for line in suffix)):
        raise ValueError("unexpected final round")
    observed=adds[0]
    prior_queue=json.loads((base/"vuurland_live_queue.json").read_text(encoding="utf-8"))
    matches={(row.get("artist"),row.get("title")) for row in prior_queue if isinstance(row,dict)
             and isinstance(row.get("artist"),str) and isinstance(row.get("title"),str)
             and row["artist"]+" - "+row["title"]==observed}
    if len(matches)==1:
        artist,title=next(iter(matches))
    elif not matches and observed.count(" - ")==1:
        artist,title=observed.split(" - ",1)
    else:
        raise ValueError("ambiguous radio identity")
    f=_radio_helpers(base)
    na,nt=f["normalize_match"](artist),f["normalize_match"](title)
    if not na or not nt:
        raise ValueError("empty radio identity")
    cache=json.loads((base/".vuurland_spotify_cache.json").read_text(encoding="utf-8"))
    keys=cache.get("__playlist_keys")
    if not isinstance(keys,list) or not all(isinstance(k,str) for k in keys):
        raise ValueError("invalid dedupe index")
    keys=set(keys)
    keys.add(na+"|||"+nt)
    core=f["v71_core_song_title"](title)
    if core:
        for part in f["normalize_radio_artists"](artist):
            keys.add(part+"|||"+core)
    cache["__playlist_keys"]=sorted(keys)
    # Only update the cached count if the logged destination confirms that
    # this was the same volume; otherwise leave selection to normal routing.
    import re
    volumes=[int(m[1]) for line in suffix if (m:=re.fullmatch(r".*v321: Schrijfbestemming Volume ([0-9]+)\.",line))]
    if volumes and int(cache.get("__vuurland_active_volume",0) or 0)==volumes[-1]:
        count=cache.get("__vuurland_active_playlist_count")
        if type(count) is int:
            cache["__vuurland_active_playlist_count"]=count+1
    return json.dumps(cache,indent=2,ensure_ascii=False)

def recover(base, recovered, expected=EXPECTED_BASE, technical=None):
    if (base/MARKER).exists():
        return
    partial=not (recovered/".vuurland_spotify_cache.json").exists()
    repaired_cache=partial_snapshot(base,recovered,technical,expected) if partial else None
    if not partial:
        validate(base,recovered,expected)
    # Stage exact snapshots only after ALL checks. There is no merge of an
    # uncertain queue and no unverified rollback. If copying fails, no push
    # takes place; the original artifact remains available.
    for name in FILES:
        with tempfile.NamedTemporaryFile(dir=base,delete=False) as handle:
            temporary=Path(handle.name)
            if partial and name==".vuurland_spotify_cache.json":
                handle.write(repaired_cache.encode("utf-8"))
            else:
                with (recovered/name).open("rb") as source:
                    shutil.copyfileobj(source,handle)
        os.replace(temporary,base/name)
    # scan_status is a derived report, not a fourth recovered snapshot;
    # normal save_cache rewrites it after the first successful future round.
    (base/MARKER).write_text("Run #946 recovery applied: radio identity restored; URI not verified.\n" if partial else "Run #946 full recovery applied.\n",encoding="utf-8")

def main():
    try:
        if len(sys.argv) not in (2,3):
            raise ValueError("missing recovery directory")
        recover(Path.cwd(),Path(sys.argv[1]),technical=Path(sys.argv[2]) if len(sys.argv)==3 else None)
    except Exception:
        print("Recovery #946 validation failed; no Spotify round or state push.")
        return 1
    print("Recovery #946: saved queue and confirmed radio identity validated.")
    return 0

if __name__=="__main__":
    sys.exit(main())
