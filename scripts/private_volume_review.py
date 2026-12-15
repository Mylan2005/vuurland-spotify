#!/usr/bin/env python3
"""Private offline review of four owner-provided CSVs; no network or writes to playlists.

Run locally in this checkout, using four local CSV files with artist and title
columns. The files and the output must remain outside the checkout.
The report only identifies existing policy hits, not artistic quality.
Unknown songs are NOT certified suitable. No automatic deletion or AI calls.
"""
import argparse
import csv
import json
import sys
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vuurland_music_policy import global_music_reject_reason

ARTIST_COLUMNS = ("artist", "artist name", "artist name(s)", "artists", "artiest")
TITLE_COLUMNS = ("title", "track", "track name", "song", "titel", "name")

def outside_repo(path):
    path = Path(path).expanduser().resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError("Keep all private playlist data outside the repository.")
    return path

def col(fieldnames, candidates):
    fields = {str(f).strip().casefold(): f for f in (fieldnames or [])}
    return next((fields[c] for c in candidates if c in fields), None)

def review(path):
    rows = []
    all_rows = []
    counts = Counter({"total": 0, "policy_candidate": 0, "not_flagged": 0, "incomplete": 0})
    with outside_repo(path).open(encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(8192)
        stream.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(stream, dialect=dialect)
        artist_col = col(reader.fieldnames, ARTIST_COLUMNS)
        title_col = col(reader.fieldnames, TITLE_COLUMNS)
        if artist_col is None or title_col is None:
            raise ValueError("CSV needs artist and title columns.")
        for index, row in enumerate(reader, 1):
            counts["total"] += 1
            artist = (row.get(artist_col) or "").strip()
            title = (row.get(title_col) or "").strip()
            if not artist or not title:
                counts["incomplete"] += 1
                all_rows.append((index, artist, title, "onvolledig", "artiest of titel ontbreekt"))
                continue
            reason = global_music_reject_reason(artist, title)
            if reason:
                counts["policy_candidate"] += 1
                rows.append((artist, title, reason))
                all_rows.append((index, artist, title, "verwijderkandidaat", reason))
            else:
                counts["not_flagged"] += 1
                all_rows.append((index, artist, title, "niet gemarkeerd", "geen bestaande uitsluiting; nog niet subjectief beoordeeld"))
    return counts, rows, all_rows

def safe(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value

def write_csv(path, headers, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(tuple(map(safe, row)) for row in rows)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volumes", nargs=4)
    parser.add_argument("--out", required=True, help="New private output directory outside repository")
    args = parser.parse_args()
    paths = [outside_repo(p) for p in args.volumes]
    if len(set(paths)) != 4:
        parser.error("Provide four distinct files in volume order.")
    dest = outside_repo(args.out)
    results = [review(p) for p in paths]
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    summary = {}
    for i, (counts, rows, all_rows) in enumerate(results, 1):
        summary[str(i)] = dict(counts)
        write_csv(dest / f"vol{i}_review.csv", ("artist", "title", "reason"), rows)
        write_csv(dest / f"vol{i}_all.csv", ("positie", "artist", "title", "status", "reason"), all_rows)
    summary["total"] = {key: sum(c[key] for c, _, _ in results)
                        for key in ("total", "policy_candidate", "not_flagged", "incomplete")}
    (dest / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("Private local review only. No playlist changes. Non-flagged tracks still need subjective review.")

if __name__ == "__main__":
    main()
