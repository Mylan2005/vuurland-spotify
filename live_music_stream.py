#!/usr/bin/env python3
"""Toon uitsluitend bevestigde toevoegingen en gemiste matches live.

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
    'laut_fm_diiv': 'laut.fm DIIV Radio',
    'laut_fm_the_cure_radio': 'laut.fm The Cure Radio',
    'laut_fm_radiohead_radio': 'laut.fm Radiohead Radio',
    'laut_fm_my_bloody_valentine_radio': 'laut.fm My Bloody Valentine Radio',
    'laut_fm_the_smiths_radio': 'laut.fm The Smiths Radio',
    'laut_fm_death_cab_for_cutie_radio': 'laut.fm Death Cab For Cutie Radio',
    'laut_fm_tame_impala_radio': 'laut.fm Tame Impala Radio',
    'laut_fm_indie_experience': 'laut.fm Indie Experience',
    'laut_fm_a_motionradio': 'laut.fm A Motion Radio',
    'laut_fm_the_clash_of_music': 'laut.fm The Clash of Music',
    'laut_fm_schneeweissfm': 'laut.fm Schneeweiss FM',
    'rosa_scotia_radio': 'Rosa Scotia Radio',
    'laut_fm_rockthefolk': 'laut.fm Rock The Folk',
    'oui_fm_acoustic': 'OUI FM Acoustic',
    'flux_elektro': 'FluxFM ElektroFlux',
    'flux_finest': 'FluxFM Finest',
    'onefm_underground': '1.FM Underground',
    'laut_fm_royalfm': 'laut.fm Royal FM',
    'laut_fm_1000_e': 'laut.fm 1000 E',
    'laut_fm_zoo': 'laut.fm Zoo',
    'laut_fm_alternative_radio': 'laut.fm Alternative Radio',
    'laut_fm_boombarradio': 'laut.fm Boombar Radio',
    'fip_electro': 'FIP Electro',
    'dirty_radio': 'Dirty Radio',
    'soma_beatblender': 'SomaFM Beat Blender',
    'george_chillsville': 'George FM Chillsville',
    'radio_nova_porto': 'Radio Nova Porto',
    'loudrift': 'Loudrift',
    'rb_modern': 'R&B Modern',
    'laut_fm_sza_radio': 'laut.fm SZA Radio',
    'laut_fm_mac_miller_radio': 'laut.fm Mac Miller Radio',
    'laut_fm_daniel_caesar_radio': 'laut.fm Daniel Caesar Radio',
    'laut_fm_pink_floyd_radio': 'laut.fm Pink Floyd Radio',
    'laut_fm_led_zeppelin_radio': 'laut.fm Led Zeppelin Radio',
    'urban_hit_love': 'Urban Hit Love (selectie)',
    'laut_fm_don_toliver_radio': 'laut.fm Don Toliver Radio',
    'laut_fm_phantogram_radio': 'laut.fm Phantogram Radio',
    'laut_fm_trentemoller_radio': 'laut.fm Trentemøller Radio',
    'soma_groove_salad': 'SomaFM Groove Salad',
    'dreamscape_radio': 'Dreamscape Radio',
    'soma_cliqhop': 'SomaFM cliqhop idm',
    'soma_poptron': 'SomaFM PopTron',
    'laut_fm_planet80s': 'laut.fm Planet 80s',
    'laut_fm_077radio': 'laut.fm 077 Radio',
    'soma_underground80s': 'SomaFM Underground 80s',
    'soma_groove_salad_classic': 'SomaFM Groove Salad Classic',
    'soma_space_station': 'SomaFM Space Station Soma',
    'soma_deep_space_one': 'SomaFM Deep Space One',
    'caprice_britpop': 'Radio Caprice - Britpop',
    'caprice_new_wave': 'Radio Caprice - New Wave / Cold Wave',
    'caprice_chamber_pop': 'Radio Caprice - Chamber Pop',
    'caprice_idm_ambient': 'Radio Caprice - IDM Ambient',
    'caprice_downtempo': 'Radio Caprice - Downtempo',
    'caprice_art_rock': 'Radio Caprice - Art Rock',
    'caprice_gothic_rock': 'Radio Caprice - Gothic Rock',
    'caprice_synthpop': 'Radio Caprice - Synthpop',
    'egofm_flash': 'egoFM FLASH',
    'sunshine_peaceful_beats': 'Sunshine Live - Peaceful Beats',
    'neo_soul_cafe': 'Neo Soul Cafe',
    'ella_jazz_hop': 'Ella Radio - Jazz Hop',
    'laut_fm_bristol_sound': 'laut.fm The Bristol Sound Webradio',
    'laut_fm_trip_hop': 'laut.fm Trip Hop',
    'laut_fm_downtempo': 'laut.fm Downtempo',
    'laut_fm_tallest_man_on_earth': 'laut.fm Tallest Man On Earth Radio',
    'laut_fm_tool_radio': 'laut.fm Tool Radio',
    'laut_fm_a_perfect_circle_radio': 'laut.fm A Perfect Circle Radio',
    'laut_fm_puscifer_radio': 'laut.fm Puscifer Radio',
    'laut_fm_stone_prog': 'laut.fm Stone Prog',
    'soma_dronezone': 'SomaFM Drone Zone',
    'soma_synphaera': 'SomaFM Synphaera Radio',
    'soma_groove_salad_2': 'SomaFM Groove Salad 2',
    'radio_art_ambient': 'Radio Art - Ambient',
    'radio_art_ambient_piano': 'Radio Art - Ambient Piano',
    'nicecream_green': 'Nicecream.fm Green',
    'caprice_slowcore': 'Radio Caprice - Slowcore / Sadcore',
    'caprice_indie_twee': 'Radio Caprice - Indie / Twee Pop',
    'caprice_abstract_hiphop': 'Radio Caprice - Abstract Hip-Hop',
    'radio_80s80s_darkwave': '80s80s Dark Wave',
    'laut_fm_feist_radio': 'laut.fm Feist Radio',
    'laut_fm_faye_webster_radio': 'laut.fm Faye Webster Radio',
    'laut_fm_neutral_milk_hotel_radio': 'laut.fm Neutral Milk Hotel Radio',
    'laut_fm_moby_radio': 'laut.fm Moby Radio',
    'laut_fm_brent_faiyaz_radio': 'laut.fm Brent Faiyaz Radio',
    'laut_fm_partynextdoor_radio': 'laut.fm PARTYNEXTDOOR Radio',
    'laut_fm_beach_house_radio': 'laut.fm Beach House Radio',
    'laut_fm_slowdive_radio': 'laut.fm Slowdive Radio',
    'laut_fm_cocteau_twins_radio': 'laut.fm Cocteau Twins Radio',
    'laut_fm_current_joys_radio': 'laut.fm Current Joys Radio',
    'laut_fm_mazzy_star_radio': 'laut.fm Mazzy Star Radio',
    'laut_fm_cigarettes_after_sex_radio': 'laut.fm Cigarettes After Sex Radio',
    'laut_fm_m83_radio': 'laut.fm M83 Radio',
    'laut_fm_beabadoobee_radio': 'laut.fm Beabadoobee Radio',
    'laut_fm_alex_g_radio': 'laut.fm Alex G Radio',
    'laut_fm_mac_demarco_radio': 'laut.fm Mac Demarco Radio',
    'laut_fm_editors_radio': 'laut.fm Editors Radio',
    'laut_fm_interpol_radio': 'laut.fm Interpol Radio',
    'laut_fm_fontaines_d_c_radio': 'laut.fm Fontaines D C Radio',
    'laut_fm_placebo_radio': 'laut.fm Placebo Radio',
    'laut_fm_joy_division_radio': 'laut.fm Joy Division Radio',
    'laut_fm_new_order_radio': 'laut.fm New Order Radio',
    'laut_fm_nothing_but_thieves_radio': 'laut.fm Nothing But Thieves Radio',
    'laut_fm_depeche_mode_radio': 'laut.fm Depeche Mode Radio',
    'laut_fm_black_country_new_road_radio': 'laut.fm Black Country New Road Radio',
    'laut_fm_bon_iver_radio': 'laut.fm Bon Iver Radio',
    'laut_fm_big_thief_radio': 'laut.fm Big Thief Radio',
    'laut_fm_phoebe_bridgers_radio': 'laut.fm Phoebe Bridgers Radio',
    'laut_fm_boygenius_radio': 'laut.fm Boygenius Radio',
    'laut_fm_sufjan_stevens_radio': 'laut.fm Sufjan Stevens Radio',
    'laut_fm_elliott_smith_radio': 'laut.fm Elliott Smith Radio',
    'laut_fm_jeff_buckley_radio': 'laut.fm Jeff Buckley Radio',
    'laut_fm_mitski_radio': 'laut.fm Mitski Radio',
    'laut_fm_hozier_radio': 'laut.fm Hozier Radio',
    'laut_fm_michael_kiwanuka_radio': 'laut.fm Michael Kiwanuka Radio',
    'laut_fm_massive_attack_radio': 'laut.fm Massive Attack Radio',
    'laut_fm_portishead_radio': 'laut.fm Portishead Radio',
    'laut_fm_blood_orange_radio': 'laut.fm Blood Orange Radio',
    'laut_fm_boards_of_canada_radio': 'laut.fm Boards Of Canada Radio',
    'laut_fm_alt_j_radio': 'laut.fm Alt J Radio',
    'laut_fm_clairo_radio': 'laut.fm Clairo Radio',
    'laut_fm_mgmt_radio': 'laut.fm Mgmt Radio',
    'laut_fm_popklub': 'laut.fm Popklub',
    'laut_fm_a_passing_feeling': 'laut.fm A Passing Feeling',
    'laut_fm_indieandmore': 'laut.fm Indieandmore',
    'laut_fm_schallgrenzen': 'laut.fm Schallgrenzen',
    'laut_fm_radioaktiv': 'laut.fm Radioaktiv',
    'laut_fm_herzrasenfm': 'laut.fm Herzrasenfm',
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
TOEVOEGBEURT = re.compile(r'v224 Spotify-toevoegbeurt:\s*([a-z0-9_]+)')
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
    source = search_source = add_source = None
    with open(logfile, 'a', encoding='utf-8', buffering=1) as handle:
        for text in instream:
            handle.write(text)
            line = text.strip()
            if line == "VUURLAND → SPOTIFY" or line.startswith("📊 v146: Spotify-slot gestart"):
                source = search_source = add_source = None
            selected = SELECTIE.search(line)
            if selected:
                source = selected.group(1)
            turn = ZOEKBEURT.search(line)
            if turn:
                search_source = turn.group(1)
            turn = TOEVOEGBEURT.search(line)
            if turn:
                add_source = turn.group(1)
            if line.startswith(('⚠️ ' + GEEN_MATCH, GEEN_MATCH)):
                failed_source = search_source or source
                stamp = datetime.now(ZoneInfo('Europe/Brussels')).strftime('%H:%M')
                label = BRONNEN.get(failed_source, failed_source or 'Bron onbekend')
                song = line.split(GEEN_MATCH, 1)[1].strip()
                if song:
                    emit(f'⚠️ {stamp} | {label} | Geen betrouwbare Spotify-match: {song}', flush=True)
                search_source = None
            music = format_music(line, add_source or source or search_source)
            if music:
                emit(music, flush=True)
                source = search_source = add_source = None
            # All other diagnostics (including errors, capacity, budget, and
            # timing) remain in the existing technical log, not the live list.


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--log', default='vuurland_technische_live.log')
    args = parser.parse_args()
    stream(sys.stdin, Path(args.log))


if __name__ == '__main__':
    main()
