"""One-time, fail-closed recovery of the original run #946 state.
Runs exclusively inside the repository's existing sync job. Never emits
contents, never requests Spotify, never changes any playlist directly.
"""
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

def recover(base, recovered, expected=EXPECTED_BASE):
    if (base/MARKER).exists():
        return
    validate(base,recovered,expected)
    # Stage exact snapshots only after ALL checks. There is no merge of an
    # uncertain queue and no unverified rollback. If copying fails, no push
    # takes place; the original artifact remains available.
    for name in FILES:
        with tempfile.NamedTemporaryFile(dir=base,delete=False) as handle:
            temporary=Path(handle.name)
            with (recovered/name).open("rb") as source:
                shutil.copyfileobj(source,handle)
        os.replace(temporary,base/name)
    # scan_status is a derived report, not a fourth recovered snapshot;
    # normal save_cache rewrites it after the first successful future round.
    (base/MARKER).write_text("Run #946 recovery applied.\n",encoding="utf-8")

def main():
    try:
        if len(sys.argv)!=2:
            raise ValueError("missing recovery directory")
        recover(Path.cwd(),Path(sys.argv[1]))
    except Exception:
        print("Recovery #946 validation failed; no Spotify round or state push.")
        return 1
    print("Recovery #946: exact base and one confirmed addition validated.")
    return 0

if __name__=="__main__":
    sys.exit(main())
