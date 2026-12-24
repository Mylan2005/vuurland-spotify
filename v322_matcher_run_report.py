#!/usr/bin/env python3
"""Per-run matcher counters. No Spotify requests, IDs, exports or new raw logs.

Consume explicit fixed-vocabulary markers and existing radio title lines
locally in memory. Emit only aggregate counts, never titles or candidates.
"""
import argparse
import collections
import pathlib
import re
import unicodedata

MARKER = re.compile(r"📊 v322-search (fresh|retry|audit) (matched|unresolved|empty|error) ([0-9]+)$")
START = "🔎 Spotify zoeken: "
# Event counts, not distinct tracks or an exclusive outcome partition.
EVENTS = (
    (("Bewust overgeslagen (niet op Spotify)", "definitief overgeslagen (niet op Spotify)"), "previous_unavailable"),
    (("expliciet uitgesloten", "Muziekvoorkeur:", "Dark Edge-filter:", "Duitstalige zang geblokkeerd",
      "ongewenste taal geblokkeerd", "Stationjingle geblokkeerd:", "Bronregel verwijderd:",
      "Bewust overgeslagen:", "Duitstalige Spotify-opname geblokkeerd", "Indie Select Duitstalig:",
      "Bevestigde Duitse zang overgeslagen"), "excluded"),
    (("Zelfde Spotify-opname staat al in", "Spotify-track staat al in de playlist:",
      "Al in Spotify:", "geaccepteerde opname heeft bestaande songkey"), "duplicate"),
    (("Alternatieve Spotify-zoekpoging wacht", "Tijdelijk overgeslagen en achteraan",
      "geen van de 11 bronnen heeft nu zoekklare nummers"), "wait"),
    (("SPOTIFY-BUDGET:", "RADIO-ONLY:"), "budget_notice"),
    (("Spotify POST 5xx:", "502-controle uitgesteld:", "onzekere toevoeging in ander volume"), "post_uncertain"),
)

def radio_key(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())

def analyze(lines):
    counts = collections.Counter()
    events = collections.Counter()
    initial = set()
    retries = set()
    current = None
    for line in lines:
        line = line.strip()
        if line == "VUURLAND → SPOTIFY" or line.startswith("📊 v146: Spotify-slot gestart"):
            current = None
        if line.startswith(START):
            current = radio_key(line[len(START):]) or None
            continue
        marker = MARKER.fullmatch(line)
        if marker:
            cohort, outcome, used = marker.groups()
            counts["markers"] += 1
            if int(used) == 0:
                counts[(cohort, "no_search")] += 1
                if outcome == "error":
                    counts[(cohort, "error_before_search")] += 1
            else:
                counts[(cohort, "attempt")] += 1
                counts[(cohort, "http_requests")] += int(used)
                counts[(cohort, outcome)] += 1
                if cohort == "fresh":
                    if current:
                        initial.add(current)
                    else:
                        counts["missing_identity"] += 1
                elif cohort == "retry":
                    if current:
                        retries.add(current)
                    else:
                        counts["missing_identity"] += 1
            current = None
            continue
        clean = re.sub(r"^[^\w]+", "", line)
        clean = re.sub(r"^v\d+(?::\s*|\s+)", "", clean)
        for prefixes, name in EVENTS:
            if clean.startswith(prefixes):
                events[name] += 1
                break
    return counts, events, len(initial), len(retries - initial), len(retries & initial)

def markdown(lines):
    c, e, distinct_fresh, old, same_run = analyze(lines)
    if not c["markers"]:
        return "## Matcher: deze run\n\nGeen nieuwe meetmarkeringen beschikbaar; niets af te leiden uit oude logs.\n"
    rows = ["## Matcher: alleen deze Actions-run", "",
            "| Zoekgroep | Pogingen met Search | HTTP Searches | Veilige kandidaat | Onopgelost: geen resultaten | Onopgelost: afwijzing/onbekend | Zoekfouten | Geen Search (bv. locator/wacht) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for key, label in (("fresh","Niet eerder als misser bekend"),("retry","Bekende missers / herpogingen"),("audit","Historische audit")):
        rows.append(f"| {label} | {c[key,'attempt']} | {c[key,'http_requests']} | {c[key,'matched']} | {c[key,'empty']} | {c[key,'unresolved']} | {c[key,'error']} | {c[key,'no_search']} |")
    rows += ["", f"- Unieke radio-tekstidentiteiten in groep zonder bekende eerdere misser: **{distinct_fresh}**.",
             f"- Unieke retry-identiteiten niet in die groep deze run: **{old}**; in beide groepen: **{same_run}**.",
             f"- Met Search maar zonder toewijsbare radiotekst: **{c['missing_identity']}**.",
             f"- Fouten vóór Search: **{sum(c[g,'error_before_search'] for g in ('fresh','retry','audit'))}**.", "",
             "Losse operationele meldingen (geen unieke nummers; kunnen dezelfde ronde raken):",
             f"- Bewuste uitsluitingen: {e['excluded']}; eerder als niet beschikbaar geregistreerd: {e['previous_unavailable']}.",
             f"- Duplicaatmeldingen: {e['duplicate']}; expliciete wachttijdmeldingen: {e['wait']}; budget/radio-only meldingen: {e['budget_notice']}; onzekere toevoegstatusmeldingen: {e['post_uncertain']}.",
             "", "Een veilige kandidaat is geen bevestigde toevoeging. Unieke tekstidentiteiten zijn geen unieke opnames. "
             "De groep zonder bekende eerdere misser is geen bewijs van een allereerste zoekpoging: oudere registraties kunnen ontbreken, of een eerdere fout liet geen missersymbool achter. Bekende retries worden apart geteld. "
             "Een onopgeloste zoekpoging is geen bevestigd gemist beschikbaar nummer. "
             "**Bevestigde echte missers: niet gemeten** (onafhankelijke beschikbaarheidscontrole vereist). "
             "Alleen waargenomen meetmarkeringen; onderbroken of oudere rondes kunnen ontbreken.", ""]
    return "\n".join(rows)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("log", type=pathlib.Path)
    args = p.parse_args()
    if args.log.is_file():
        with args.log.open(encoding="utf-8", errors="replace") as stream:
            print(markdown(stream))
    else:
        print(markdown(()))
