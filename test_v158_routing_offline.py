"""Regression: seventeen live radio sources, disabled queues cleaned, German-vocal exclusion retained."""
import ast
from pathlib import Path

source = Path("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(source)
sync = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "sync")
body = ast.get_source_segment(source, sync)
assert 'if str(item.get("source") or "").strip() != "vuurland":' not in body
assert 'was_added = add_tracks(\n                playlist_id,\n                [uri]\n            )' in body
assert '_attempt_library_like(cache, uri)' in body
assert body.index('was_added = add_tracks(\n                playlist_id,') < body.rindex('_attempt_library_like(cache, uri)')
assert 'if uri in playlist_uris:' in body
assert 'candidate_isrc in playlist_isrcs' in body
assert '"vuurland": ("Studio Brussel Vuurland", get_vuurland_tracks,' in body
assert '"mellow_mix": ("Radio Paradise Mellow Mix", get_mellow_mix_tracks,' in body
# The parallel collector must use the configured source order and each source's own getter.
assert 'radio_sources = v277_fetch_sources(source_catalog, RADIO_SOURCE_ORDER)' in body
collector = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "v277_fetch_sources")
collector_body = ast.get_source_segment(source, collector)
assert 'name, getter, cache_key = source_catalog[sid]' in collector_body
assert 'tracks = getter()' in collector_body
assert '"tracks": tracks' in collector_body
assert 'pool.map(fetch, source_order)' in collector_body
# Runtime order and failure isolation are additionally covered by test_v277_parallel_sources_offline.py.
assert '"tracks": get_radio_x_chilled_tracks()' not in body
assert '"tracks": get_dreampop_radio_tracks()' not in body
assert '"big_sonic_heaven": ("Big Sonic Heaven Radio", get_big_sonic_heaven_tracks,' in body
assert '"radio_britannia": ("Radio Britannia", get_radio_britannia_tracks,' in body
assert '"duyster": ("Duyster archief", lambda: [],' in body
assert "duyster_archive.run(cache, live_queue, duyster_known, _v47_key)" not in body
# Preserve all previously active stations and their order except explicitly owner-disabled sources; new stations append.
previous_order = ("vuurland", "mellow_mix", "big_sonic_heaven", "radio_x_chilled", "dreampop_radio", "indie_select", "dkfm_edge", "dark_edge", "dkfm_shoegaze", "dkfm_classic", "egofm_rnb", "egofm_chillout", "dj_neihtul", "gri_balkon", "ignoreradio_shoegaze", "radio_britannia", "wbru", "indie_x_fm", "post_rock_nation", "laut_fm_post_rock", "caprice_post_metal", "pinguin_indie", "radio_phenix", "flux_lounge", "soma_folkfwd", "caprice_indie_folk", "soma_n5md", "rtbf_jam", "radio_robotic", "eight_radio", "wa3_psyrock", "kexp_astral_plane", "morow_fm", "laut_fm_prog_fm", "kexp_mechanical_breakdown", "caprice_dream_pop", "caprice_shoegaze", "caprice_post_rock", "caprice_post_punk", "caprice_trip_hop", "caprice_chillwave", "caprice_indie_rock", "caprice_indie_electronic", "caprice_darkwave", "caprice_math_rock", "caprice_psychedelic_rock", "caprice_space_rock", "black_corvette", "soma_digitalis", "kexp_pacific_notions", "soma_lush", "soma_indiepop", "laut_fm_diiv", "laut_fm_beach_house_radio", "laut_fm_slowdive_radio", "laut_fm_cocteau_twins_radio", "laut_fm_current_joys_radio", "laut_fm_mazzy_star_radio", "laut_fm_cigarettes_after_sex_radio", "laut_fm_m83_radio", "laut_fm_beabadoobee_radio", "laut_fm_alex_g_radio", "laut_fm_mac_demarco_radio", "laut_fm_editors_radio", "laut_fm_interpol_radio", "laut_fm_fontaines_d_c_radio", "laut_fm_placebo_radio", "laut_fm_joy_division_radio", "laut_fm_new_order_radio", "laut_fm_nothing_but_thieves_radio", "laut_fm_depeche_mode_radio", "laut_fm_black_country_new_road_radio", "laut_fm_bon_iver_radio", "laut_fm_big_thief_radio", "laut_fm_phoebe_bridgers_radio", "laut_fm_boygenius_radio", "laut_fm_sufjan_stevens_radio", "laut_fm_elliott_smith_radio", "laut_fm_jeff_buckley_radio", "laut_fm_mitski_radio", "laut_fm_hozier_radio", "laut_fm_michael_kiwanuka_radio", "laut_fm_massive_attack_radio", "laut_fm_portishead_radio", "laut_fm_blood_orange_radio", "laut_fm_boards_of_canada_radio", "laut_fm_alt_j_radio", "laut_fm_clairo_radio", "laut_fm_mgmt_radio", "laut_fm_popklub", "laut_fm_a_passing_feeling", "laut_fm_indieandmore", "laut_fm_schallgrenzen", "laut_fm_radioaktiv", "laut_fm_herzrasenfm", "laut_fm_the_cure_radio", "laut_fm_radiohead_radio", "laut_fm_my_bloody_valentine_radio", "laut_fm_the_smiths_radio", "laut_fm_death_cab_for_cutie_radio", "laut_fm_tame_impala_radio", "laut_fm_a_motionradio", "laut_fm_the_clash_of_music", "laut_fm_schneeweissfm", "rosa_scotia_radio", "laut_fm_rockthefolk", "oui_fm_acoustic")
order = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "RADIO_SOURCE_ORDER" for t in n.targets))
assert order[:len(previous_order)] == previous_order
assert not ({"laut_fm_indie_experience", "radio_nova_porto", "soma_fluid", "laut_fm_boombarradio", "laut_fm_zoo"} & set(order))
assert '"laut_fm_indie_experience": (' not in body and '"radio_nova_porto": (' not in body
assert len(order) == len(set(order))
assert '"dreampop_radio": ("Dreampop Radio", get_dreampop_radio_tracks,' in body
assert '"indie_select": ("Indie Select", get_indie_select_tracks,' in body
assert 'if item.get("source") == "indie_select" and indie_select_blocks_german(artist, title):' in body
assert '"soma_digitalis": ("SomaFM Digitalis", get_soma_digitalis_tracks,' in body
assert '"soma_folkfwd": ("SomaFM Folk Forward", get_soma_folkfwd_tracks,' in body
assert '"soma_lush": ("SomaFM Lush", get_soma_lush_tracks,' in body
assert '"dkfm_edge": ("DKFM Edge", get_dkfm_edge_tracks,' in body
assert '"dkfm_shoegaze": ("DKFM Shoegaze Radio", get_dkfm_shoegaze_tracks,' in body
assert '"dkfm_classic": ("DKFM Classic", get_dkfm_classic_tracks,' in body
assert '"egofm_rnb": ("egoFM R&B", get_egofm_rnb_tracks,' in body
assert '"egofm_chillout": ("egoFM Chillout", get_egofm_chillout_tracks,' in body
assert '"dj_neihtul": ("DJ Neihtul", get_dj_neihtul_tracks,' in body
assert '"gri_balkon": ("Gri Balkon", get_gri_balkon_tracks,' in body
assert '"ignoreradio_shoegaze": ("Ignoreradio Shoegaze", get_ignoreradio_shoegaze_tracks,' in body
assert 'EGOFM_RNB_SOURCE_URL = "https://onlineradiobox.com/de/egofmrb/playlist/?lang=nl"' in source
assert 'EGOFM_CHILLOUT_SOURCE_URL = "https://onlineradiobox.com/de/egofmchillout/playlist/?lang=nl"' in source
assert '__v187_dkfm_three_reactivated_20261105' in body
assert '__v186_dkfm_edge_four_source_baseline' in body
assert '"tracks": dkfm_vuurland_filter(get_dkfm_edge_tracks(), "DKFM Edge")' not in body
assert '"tracks": dkfm_vuurland_filter(get_dkfm_shoegaze_tracks(), "DKFM Shoegaze")' not in body
assert 'before_source_filter = len(live_queue)' in body
assert 'x.get("source") == "big_sonic_heaven"' not in body
assert 'is_confirmed_german_vocal(artist, title)' in body
assert 'v140_is_unwanted_language_title(title, artist)' in body
assert 'add_tracks(BIG_SONIC_REVIEW_PLAYLIST_ID, [uri])' not in body
assert 'big_sonic_destination(artist) == "review"' not in body
assert '__big_sonic_review_scan_complete' not in body
assert '"radio_x_chilled": ("Radio X Chilled", get_radio_x_chilled_tracks,' in body
assert '"radio_x_main": ("Radio X", get_radio_x_main_tracks,' in body
assert '__v188_radio_x_main_baseline_20261105' in body
assert 'RADIO_X_MAIN_ALLOWED_ARTISTS' in source
assert 'RADIO_X_MAIN_SOURCE_URL' in source
print("✅ 53 livebronnen actief: Radio Britannia en WBRU erbij; Radio X main uit; Duyster als archief.")

assert 'return "main"' in ast.get_source_segment(source, next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "big_sonic_destination"))

radio = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "get_radio_britannia_tracks")
radio_body = ast.get_source_segment(source, radio)
assert "RADIO_BRITANNIA_SOURCE_URL" in radio_body
assert 'v256_non_music_fragment("radio_britannia", artist, title)' in radio_body
wbru = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "get_wbru_tracks")
assert 'v256_non_music_fragment("wbru", artist, title)' in ast.get_source_segment(source, wbru)
