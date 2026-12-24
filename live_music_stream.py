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
    'caprice_dream_pop': 'Radio Caprice - Dream Pop',
    'caprice_shoegaze': 'Radio Caprice - Shoegazing',
    'caprice_post_rock': 'Radio Caprice - Post Rock',
    'caprice_post_punk': 'Radio Caprice - Post Punk',
    'caprice_trip_hop': 'Radio Caprice - Trip-Hop',
    'caprice_chillwave': 'Radio Caprice - Chillwave / Vaporwave',
    'caprice_indie_rock': 'Radio Caprice - Indie Rock',
    'caprice_indie_electronic': 'Radio Caprice - Indie Electronic',
    'caprice_darkwave': 'Radio Caprice - Dark Wave',
    'caprice_math_rock': 'Radio Caprice - Math Rock',
    'caprice_psychedelic_rock': 'Radio Caprice - Psychedelic Rock',
    'caprice_space_rock': 'Radio Caprice - Space Rock',
    'black_corvette': 'Black Corvette',
    'soma_digitalis': 'SomaFM Digitalis',
    'kexp_pacific_notions': 'KEXP Pacific Notions',
    'soma_lush': 'SomaFM Lush',
    'soma_indiepop': 'SomaFM Indie Pop Rocks!',
}
SELECTIE = re.compile(r'(?:gezamenlijke FIFO:|bronrotatie:).*?\(bron:\s*([a-z0-9_]+)\)')
ZOEKBEURT = re.compile(r'v224 Spotify-zoekbeurt:\s*([a-z0-9_]+)')
GEEN_MATCH = 'Geen betrouwbare Spotify-match gevonden:'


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
    source = None
    search_source = None
    show_error_detail = False
    with open(logfile, 'a', encoding='utf-8', buffering=1) as handle:
        for text in instream:
            handle.write(text)
            line = text.strip()
            if show_error_detail:
                # De sync print de echte uitzondering op de regel na deze kop.
                # Toon uitsluitend die regel, zonder alle diagnose-uitvoer te tonen.
                if line:
                    emit(f"❌ Oorzaak: {line}", flush=True)
                    show_error_detail = False
                    continue
            if line == '❌ Er ging iets mis:':
                show_error_detail = True
            selected = SELECTIE.search(line)
            if selected:
                source = selected.group(1)
            # Houd zoekbeurten uitsluitend in het volledige technische log.
            # Bewaar wel de bron voor een eventuele zichtbare ⚠️-melding.
            turn = ZOEKBEURT.search(line)
            if turn:
                search_source = turn.group(1)
            if GEEN_MATCH in line:
                failed_source = search_source or source
                stamp = datetime.now(ZoneInfo('Europe/Brussels')).strftime('%H:%M')
                label = BRONNEN.get(failed_source, failed_source or 'Bron onbekend')
                song = line.split(GEEN_MATCH, 1)[1].strip()
                emit(f'⚠️ {stamp} | {label} | Geen betrouwbare Spotify-match: {song}', flush=True)
                search_source = None
            music = format_music(line, source)
            if music:
                emit(music, flush=True)
                source = None
                search_source = None
            elif re.fullmatch(r'v321: (?:Volume [1-9][0-9]* capaciteit gecontroleerd: [0-9]+/10000|Schrijfbestemming Volume [1-9][0-9]*)\.', line):
                # Owner-visible aggregate capacity diagnostics only.
                emit(line, flush=True)
            elif line.startswith(('🛑', '❌', '⏱️ v311:')):
                # Belangrijke foutmeldingen toch live zichtbaar maken.
                emit(line, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--log', default='vuurland_technische_live.log')
    args = parser.parse_args()
    stream(sys.stdin, Path(args.log))


if __name__ == '__main__':
    main()
