#!/usr/bin/env python3
"""Toon alleen Spotify-toevoegingen, gemiste matches en belangrijke fouten live.

Alle originele uitvoer wordt gelijktijdig opgeslagen voor diagnose.
Deze code verandert nooit Spotify, de FIFO of JSON-state.
"""
import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BRONNEN = {
    'duyster': 'Duyster archief',
    'vuurland': 'Studio Brussel Vuurland',
    'mellow_mix': 'Radio Paradise Mellow Mix',
    'big_sonic_heaven': 'Big Sonic Heaven Radio',
    'radio_x_chilled': 'Radio X Chilled',
    'indie_select': 'Indie Select',
    'championship_vinyl': 'Championship Vinyl',
    'dark_edge': 'Dark Edge Radio',
    'dreampop_radio': 'Dreampop Radio',
    'radio_indie_alternative': 'Radio Indie Alternative',
    'dkfm_edge': 'DKFM Edge',
    'dkfm_shoegaze': 'DKFM Shoegaze Radio',
    'dkfm_classic': 'DKFM Classic',
    'indie_x_fm': 'INDIE X FM',
    'post_rock_nation': 'Post-Rock Nation Radio',
    'laut_fm_post_rock': 'laut.fm Post Rock',
    'caprice_post_metal': 'Radio Caprice - Post Metal',
    'pinguin_indie': 'Pinguin Indie',
    'radio_phenix': 'Radio Phenix',
    'flux_lounge': 'FluxLounge',
    'soma_folkfwd': 'SomaFM Folk Forward',
    'caprice_indie_folk': 'Radio Caprice - Indie Folk',
    'soma_n5md': 'SomaFM n5MD',
    'rtbf_jam': 'RTBF JAM',
    'radio_robotic': 'Radio Robotic',
    'eight_radio': '8Radio',
    'wa3_psyrock': 'Wa3 Psyrock',
    'kexp_astral_plane': 'KEXP Astral Plane',
    'morow_fm': 'Morow FM',
    'laut_fm_prog_fm': 'laut.fm Prog FM',
    'soma_fluid': 'SomaFM Fluid',
    'kexp_mechanical_breakdown': 'KEXP Mechanical Breakdown',
}
SELECTIE = re.compile(r'(?:gezamenlijke FIFO:|bronrotatie:).*?\(bron:\s*([a-z0-9_]+)\)')
ZOEKBEURT = re.compile(r'v224 Spotify-zoekbeurt:\s*([a-z0-9_]+)')
GEEN_MATCH = 'Geen betrouwbare Spotify-match gevonden:'


ADD_BEURT = re.compile(r'v224 Spotify-toevoegbeurt:\s*([a-z0-9_]+)')
BRONBEURT = re.compile(r'v227 bronbeurt:\s*([a-z0-9_]+)')
# Fixed diagnostic labels only, never raw candidate previews or error payloads.
ROUND_REASONS = (
    (("Spotify Search 5xx:",), "tijdelijke Spotify-zoekfout; zoekpoging uitgesteld", 5),
    (("Spotify POST 5xx:", "502-controle uitgesteld:", "onzekere toevoeging in ander volume"), "toevoegstatus onzeker; geen dubbele POST", 5),
    (("Matcher-programmeerfout:",), "matcher-programmeerfout; zoekpoging uitgesteld", 5),
    (("Al aanwezig na eerdere HTTP 502:",), "eerdere toevoeging bevestigd; geen tweede toevoeging", 4),
    (("Zelfde Spotify-opname staat al in", "Spotify-track staat al in de playlist:", "Al in Spotify:", "geaccepteerde opname heeft bestaande songkey"), "duplicaat of eerder verwerkt nummer", 3),
    (("expliciet uitgesloten", "Muziekvoorkeur:", "Dark Edge-filter:", "Duitstalige zang geblokkeerd", "ongewenste taal geblokkeerd", "Stationjingle geblokkeerd", "Bronregel verwijderd:", "Bewust overgeslagen:", "Duitstalige Spotify-opname geblokkeerd", "Indie Select Duitstalig:", "Bevestigde Duitse zang overgeslagen"), "nummer door bestaande uitsluitingsfilter geweerd", 3),
    (("Bewust overgeslagen (niet op Spotify)", "definitief overgeslagen (niet op Spotify)"), "opname eerder als niet beschikbaar geregistreerd", 3),
    (("Geen betrouwbare Spotify-match gevonden:", "Geen match; zoekstrategie", "twee volledige zoekreeksen zonder match", "na vijf mislukte Spotify-zoekacties geparkeerd"), "geen betrouwbare match; volgende poging volgens bestaande regels", 4),
    (("Alternatieve Spotify-zoekpoging wacht tot later", "Tijdelijk overgeslagen en achteraan"), "zoekpoging wacht op bestaand tijdslot", 2),
)

def round_reason(line):
    # Only match trusted diagnostic prefixes, not titles that happen to
    # contain these words. Strip the program's known icon and version prefix.
    clean = re.sub(r'^[^\w]+', '', line)
    clean = re.sub(r'^v\d+:\s*', '', clean)
    for prefixes, reason, priority in ROUND_REASONS:
        if clean.startswith(prefixes):
            return reason, priority
    return None


def format_music(raw, source, clock=None):
    if not raw.startswith('✅ Toegevoegd: '):
        return None
    song = raw.split('✅ Toegevoegd: ', 1)[1].strip()
    if not song:
        return None
    if ' - ' in song:
        artist, title = song.split(' - ', 1)
        song = f'{artist} — {title}'
    stamp = clock or datetime.now(ZoneInfo('Europe/Brussels')).strftime('%H:%M')
    return f'✅ {stamp} | {BRONNEN.get(source, source or "Bron onbekend")} | {song}'


def stream(instream, logfile, emit=print):
    source = search_source = turn_source = add_source = None
    outcome = None
    show_error_detail = False
    with open(logfile, 'a', encoding='utf-8', buffering=1) as handle:
        for text in instream:
            handle.write(text)
            line = text.strip()
            if line == "VUURLAND → SPOTIFY" or line.startswith("📊 v146: Spotify-slot gestart"):
                source = search_source = turn_source = add_source = None
                outcome = None
                show_error_detail = False
            if show_error_detail:
                if line:
                    emit(f"❌ Oorzaak: {line}", flush=True)
                    show_error_detail = False
                    continue
            if line == '❌ Er ging iets mis:':
                show_error_detail = True
            selected = SELECTIE.search(line)
            if selected:
                source = selected.group(1)
            turn = BRONBEURT.search(line)
            if turn:
                turn_source = turn.group(1)
            turn = ZOEKBEURT.search(line)
            if turn:
                search_source = turn.group(1)
                outcome = None
            turn = ADD_BEURT.search(line)
            if turn:
                add_source = turn.group(1)
                outcome = None
            reason = round_reason(line)
            if reason:
                label, priority = reason
                if outcome is None or priority >= outcome[1]:
                    outcome = (label, priority, add_source or search_source or source or turn_source)
            if GEEN_MATCH in line:
                failed_source = search_source or source or turn_source
                stamp = datetime.now(ZoneInfo('Europe/Brussels')).strftime('%H:%M')
                label = BRONNEN.get(failed_source, failed_source or 'Bron onbekend')
                song = line.split(GEEN_MATCH, 1)[1].strip()
                emit(f'⚠️ {stamp} | {label} | Geen betrouwbare Spotify-match: {song}', flush=True)
            music = format_music(line, add_source or source or search_source or turn_source)
            if music:
                emit(music, flush=True)
                source = search_source = turn_source = add_source = None
                outcome = None
            elif line.startswith('⏱️ v311: geen toevoeging in dit slot'):
                why, _, sid = outcome or ("geen specifieke oorzaak gemeld; technische diagnose nodig", 0, add_source or search_source or source or turn_source)
                label = BRONNEN.get(sid, sid or 'Bron onbekend')
                stamp = datetime.now(ZoneInfo('Europe/Brussels')).strftime('%H:%M')
                emit(f"ℹ️ {stamp} | {label} | Geen toevoeging: {why}.", flush=True)
                emit(line, flush=True)
                source = search_source = turn_source = add_source = None
                outcome = None
            elif line.startswith(('🛑', '❌', '⏱️ v311:')):
                emit(line, flush=True)
            elif line.startswith('⏳ v227: geen van de') and 'zoekklare nummers' in line:
                emit("ℹ️ Geen toevoeging: geen zoekklare nummers; wachtrij blijft bewaard.", flush=True)
            elif line.startswith(('⏳ v150 SPOTIFY-BUDGET:', '🌱 v146 RADIO-ONLY:')):
                # These are normal throttling events; no error is inferred.
                emit("⏳ Radio actief; wacht op volgend toegestaan Spotify-slot.", flush=True)
            elif line.startswith('⏸️ Spotify pauzeert:'):
                emit("⏸️ Spotify tijdelijk gepauzeerd; zie eventuele foutmelding.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--log', default='vuurland_technische_live.log')
    args = parser.parse_args()
    stream(sys.stdin, Path(args.log))


if __name__ == '__main__':
    main()
