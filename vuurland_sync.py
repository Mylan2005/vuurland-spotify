import base64
import csv
import hashlib
import http.server
import json
import os
import re
import secrets
import tempfile
import threading
import time
import urllib.parse
import webbrowser

import requests
from bs4 import BeautifulSoup
from dark_edge_filter import dark_edge_reject_reason, drake_primary_credit, drake_rnb_track_allowed, melodic_primary_credit, melodic_track_allowed
from vuurland_music_policy import global_music_reject_reason
from v256_station_hygiene import non_music_fragment as v256_non_music_fragment, britannia_heavy_caution as v256_britannia_heavy_caution
from v214_processed_history import preserve_processed_playlist_history
from v215_multi_version_guard import has_unrequested_performance_modifiers
from v243_remix_fallback import safe_remix_original_fallback, mix_parts as v243_mix_parts, canonical_mix as v243_canonical_mix, exact_mix_label as v243_exact_mix_label, original_mix_query as v243_original_mix_query
from v243_remix_fallback import ordinary_version_parts as v327_version_parts, ordinary_version_query as v327_version_query, safe_version_original_fallback as v327_original_allowed, exact_ordinary_core as v328_exact_ordinary_core
from v260_named_remix_search import original_search_hint
import v263_matcher_core as v263
import v264_adaptive_matcher as v264
import v265_credit_search as v265
import v268_matcher_observability as v268
import v269_candidate_pipeline as v269
import v270_retry_isolation as v270
import v271_general_metadata as v271
import v272_general_recovery as v272
import v293_matcher_recovery as v293
import v315_radio_spelling as v315
import v316_remaster as v316
import v295_catalog_audit as v295
import v296_owner_volume4 as v296
import v298_full_inventory as v298
import v299_radio_robotic as v299
import v301_wa3_psyrock as v301
import v302_kexp_astral_plane as v302
import v297_miss_recovery as v297
import v317_amenra_reverse_fallback as v317
import v305_spotify_quota as v305
import v273_evidence_learning as v273
import v274_playlist_source as v274
import v275_post_rock_nation as v275
import v282_caprice_post_metal as v282
import v318_caprice_rock_history as v318
import v287_pinguin_indie as v287
from v258_matcher_triage import (classify_candidates as v258_classify, early_park_after_weak_results as v258_early_park, record_miss as v258_record_miss)
from v250_cure_album_version import owner_approved_album_version
from v252_unavailable_radio_x import skip_unavailable_radio_x_recording
from v253_unavailable_dkfm_edge import skip_unavailable_dkfm_edge_recording
from v245_multi_guest_credits import split_explicit_multiword_guests
from v216_report_metadata import report_metadata_correction as v216_report_correction
from v254_verified_report_metadata import report_correction as v254_report_correction
from v255_catalog_rescue import catalog_metadata as v255_catalog_metadata, safe_catalog_album_query as v255_catalog_album_query
from v255_catalog_rescue import final_search_hint as v278_final_search_hint
from v217_report_search import report_third_search_query as v217_report_query
from v223_report_search_hints import report_third_search_hint as v223_report_query
from v194_matcher_metadata import (
    canonical_artist as v194_canonical_artist,
    artist_join_key as v194_artist_join_key,
    canonical_title as v194_canonical_title,
    normalize_explicit_version as v194_explicit_version,
    clearly_truncated_final_word as v194_truncated_final_word,
)
from duyster_archive_fifo import enqueue_one as enqueue_duyster_archive_one
from v221_source_round_robin import fair_source_candidates
from v232_verified_radio_metadata import verified_radio_metadata as v232_radio_metadata
from v233_general_radio_metadata import normalize_radio_metadata as v233_radio_metadata
from v235_general_search_rescue import catalog_search_artist as v235_search_artist, rescue_search_query as v235_rescue_query
from v236_spotify_403_diagnostics import safe_403_detail
from v239_structural_title_rescue import structural_recording_equivalent as v239_title_equivalent
from v239_structural_title_rescue import explicit_dual_feature_names as v240_dual_feature
from v241_final_plural_rescue import safe_final_plural_equivalent as v241_plural_equivalent
from v227_strict_source_turns import next_source_turn, may_advance, HOUSEKEEPING_PER_SOURCE
from v194_report_requeue import release_report_retries as v194_release_reports
from v195_radio_replay import release_parked_replay as v195_release_parked_replay
from v203_matcher_upgrade_requeue import release_for_matcher_upgrades as v203_release_matcher_upgrade
from v200_verified_catalog_titles import verified_catalog_title as v200_verified_catalog_title
from v211_report_search_rescue import (
    safer_album_query as v211_album_query,
    unconfirmed_song_search as v211_unconfirmed_search,
    special_requested_version_is_safe as v211_version_guard,
    confirmed_guest_credit as v211_guest_credit,
    mint_julep_catalog_search_title as v211_mint_search_title,
    mint_julep_same_single as v211_mint_same_single,
)
from v209_verified_source_title import verified_emily_live_source_title as v209_emily_title
from v208_explicit_artist_feature import (
    canonical_explicit_artist_feature as v208_artist_feature,
    verified_symbolic_plusminus as v208_plusminus_identity,
    verified_report_search_query as v208_report_query,
)
from v207_verified_matcher_metadata import (
    verified_artist_search_name as v207_artist_search_name,
    verified_artist_identity as v207_artist_identity,
    verified_balthazar_castle_version as v207_castle_version,
)

# =========================
# INSTELLINGEN
# =========================

CLIENT_ID = os.environ.get("SPOTIFY_CLIENT_ID")

REDIRECT_URI = "http://127.0.0.1:8888/callback"

PLAYLIST_NAME = "Studio Brussel Vuurland"
PLAYLIST_ID = os.environ.get("VUURLAND_PLAYLIST_ID", "555lFTvdRswe9ukybmOM8T")

# Bekende artiest-naamswijzigingen.
#
# BELANGRIJK:
# Dit is GEEN vrije fuzzy artiestenmatch.
# Een alias wordt alleen gebruikt wanneer we expliciet weten
# dat het om dezelfde artiest gaat.
#
# De normale titelcontrole blijft volledig actief.
ARTIST_ALIASES = {
    "the twerps": ["Twerps"],  # Verified Spotify catalog name for Dreamin
    # v101: officiële artiestcredits die RadioBox onder een andere naam toont.
    "hybris": ["Postiljonen"],
    "xymox": ["Clan of Xymox"],
    # Historische artiestennaam: één artiest, twee officiële catalogusnamen.
    "manitoba": ["Caribou"],
    "the indien": [
        "rianne",
    ],

    # RadioBox schrijft deze artiest als DELVIS.
    # Spotify gebruikt de officiële schrijfwijze Delv!s.
    # Dit geldt voor alle nummers van deze artiest.
    "delvis": [
        "delv!s",
    ],
    "cat stevens": [
        "Yusuf / Cat Stevens",
    ],
    # v231: Chappaqua Wrestling wijzigde in maart 2025 officieel de naam
    # naar CQ Wrestling. De gewone titel- en versievalidatie blijft verplicht.
    "chappaqua wrestling": ["CQ Wrestling"],
    # v244: Oliver Beardmore now fronts silt. (publicly confirmed 2026).
    # Spotify also catalogs the 2023 track The Smiles Don't Reach Their Eyes
    # under silt.; use the artist rename for ALL future Oliver source tracks.
    # Track title, version, market and all other matcher guards still apply.
    "oliver beardmore": ["silt."],
    # Owner explicitly confirms the source credit Lorelei now uses Lorelei Salone.
    "lorelei": ["Lorelei Salone"],
    # v229: door gebruiker bevestigde DKFM Edge-credit; artiest noemt zich
    # op Spotify WIRES//TMPLS (zelfde project als Wires to the Temples).
    "wires to the temples": ["WIRES//TMPLS"],

    "bob marley": [
        "Bob Marley & The Wailers",
    ],

    "the rascals": [
        "The Young Rascals",
    ],

    "charlie hunter quartet": [
        "Charlie Hunter",
    ],

    "the pretenders": [
        "Pretenders",
    ],
    # Echte, publiek bevestigde naamswijzigingen. Geen algemene fuzzy alias.
    "santogold": ["Santigold"],
    "dog is dead": ["D.I.D"],
    "eob": ["Ed O'Brien"],

    "novastar piet goddaer": [
        "Novastar",
    ],
    "novastar and piet goddaer": ["Novastar"],
    "the gabby pahinui hawaiian band": ["Gabby Pahinui"],

    # Bewezen solo/band catalogusnaam: exacte naam, geen vrije substring.
    "sam roberts": [
        "Sam Roberts Band",
    ],
    # v38: gecontroleerde solo/bandcatalogus van Elvis Costello.
    "elvis costello": ["Elvis Costello & The Attractions"],
    "elvis costello and the attractions": ["Elvis Costello"],

}

SOURCE_URL = "https://onlineradiobox.com/be/vuurland/playlist/?lang=nl"
MELLOW_MIX_SOURCE_URL = "https://onlineradiobox.com/us/paradisemellowmix/playlist/?lang=nl"
EGOFM_RNB_SOURCE_URL = "https://onlineradiobox.com/de/egofmrb/playlist/?lang=nl"
EGOFM_CHILLOUT_SOURCE_URL = "https://onlineradiobox.com/de/egofmchillout/playlist/?lang=nl"
DJ_NEIHTUL_SOURCE_URL = "https://onlineradiobox.com/de/djneihtul/playlist/?lang=nl"
GRI_BALKON_SOURCE_URL = "https://onlineradiobox.com/tr/gribalcon/playlist/?lang=nl"
IGNORERADIO_SHOEGAZE_SOURCE_URL = "https://onlineradiobox.com/ie/ignoreland/playlist/?lang=nl"
BIG_SONIC_HEAVEN_SOURCE_URL = "https://onlineradiobox.com/us/bigsonicheaven/playlist/?lang=nl"
RADIO_BRITANNIA_SOURCE_URL = "https://onlineradiobox.com/ar/britannia/playlist/?lang=nl"
INDIE_X_FM_SOURCE_URL = "https://onlineradiobox.com/us/indiex/playlist/?lang=nl"
PINGUIN_RADIO_SOURCE_URL = "https://onlineradiobox.com/nl/pinguinr/playlist/?lang=nl"
WBRU_SOURCE_URL = "https://onlineradiobox.com/us/wbru/playlist/?lang=nl"
RADIO_X_CHILLED_SOURCE_URL = "https://onlineradiobox.com/uk/radioxchilled/playlist/?lang=nl"
RADIO_X_MAIN_SOURCE_URL = "https://onlineradiobox.com/uk/radiox/playlist/?lang=nl"
INDIE_SELECT_SOURCE_URL = "https://onlineradiobox.com/de/indieselect/playlist/?lang=nl"
CHAMPIONSHIP_VINYL_SOURCE_URL = "https://onlineradiobox.com/de/championshipvinyl/playlist/?lang=nl"
DARK_EDGE_SOURCE_URL = "https://onlineradiobox.com/ro/darkedge/playlist/?lang=nl"
DREAMPOP_SOURCE_URL = "https://onlineradiobox.com/de/dreampop/playlist/?lang=nl"
RADIO_INDIE_ALTERNATIVE_SOURCE_URL = "https://onlineradiobox.com/de/31alternative/playlist/?lang=nl"
DKFM_EDGE_SOURCE_URL = "https://onlineradiobox.com/ca/dkfmedge/playlist/?lang=nl"
DKFM_SHOEGAZE_SOURCE_URL = "https://onlineradiobox.com/ca/dkfmshoegazeradio/playlist/?lang=nl"
DKFM_CLASSIC_SOURCE_URL = "https://onlineradiobox.com/ca/dkfmclassic/playlist/?lang=nl"

# Zelfde volgorde voor live-queue, lege rondes en eerlijke v97-fallback.
RADIO_SOURCE_ORDER = ("vuurland", "mellow_mix", "big_sonic_heaven", "radio_x_chilled", "dreampop_radio", "indie_select", "dkfm_edge", "dark_edge", "dkfm_shoegaze", "dkfm_classic", "egofm_rnb", "egofm_chillout", "dj_neihtul", "gri_balkon", "ignoreradio_shoegaze", "radio_britannia", "wbru", "indie_x_fm", "post_rock_nation", "laut_fm_post_rock", "caprice_post_metal", "pinguin_indie", "radio_phenix", "flux_lounge", "soma_folkfwd", "caprice_indie_folk", "soma_n5md", "rtbf_jam", "radio_robotic", "eight_radio", "wa3_psyrock", "kexp_astral_plane", "morow_fm", "laut_fm_prog_fm", "soma_fluid", "kexp_mechanical_breakdown", "caprice_dream_pop", "caprice_shoegaze", "caprice_post_rock", "caprice_post_punk", "caprice_trip_hop", "caprice_chillwave", "caprice_indie_rock", "caprice_indie_electronic", "caprice_darkwave", "caprice_math_rock", "caprice_psychedelic_rock", "caprice_space_rock", "black_corvette", "soma_digitalis", "kexp_pacific_notions", "soma_lush", "soma_indiepop", "laut_fm_diiv", "laut_fm_beach_house_radio", "laut_fm_slowdive_radio", "laut_fm_cocteau_twins_radio", "laut_fm_current_joys_radio", "laut_fm_mazzy_star_radio", "laut_fm_cigarettes_after_sex_radio", "laut_fm_m83_radio", "laut_fm_beabadoobee_radio", "laut_fm_alex_g_radio", "laut_fm_mac_demarco_radio", "laut_fm_editors_radio", "laut_fm_interpol_radio", "laut_fm_fontaines_d_c_radio", "laut_fm_placebo_radio", "laut_fm_joy_division_radio", "laut_fm_new_order_radio", "laut_fm_nothing_but_thieves_radio", "laut_fm_depeche_mode_radio", "laut_fm_black_country_new_road_radio", "laut_fm_bon_iver_radio", "laut_fm_big_thief_radio", "laut_fm_phoebe_bridgers_radio", "laut_fm_boygenius_radio", "laut_fm_sufjan_stevens_radio", "laut_fm_elliott_smith_radio", "laut_fm_jeff_buckley_radio", "laut_fm_mitski_radio", "laut_fm_hozier_radio", "laut_fm_michael_kiwanuka_radio", "laut_fm_massive_attack_radio", "laut_fm_portishead_radio", "laut_fm_blood_orange_radio", "laut_fm_boards_of_canada_radio", "laut_fm_alt_j_radio", "laut_fm_clairo_radio", "laut_fm_mgmt_radio", "laut_fm_popklub", "laut_fm_a_passing_feeling", "laut_fm_indieandmore", "laut_fm_schallgrenzen", "laut_fm_radioaktiv", "laut_fm_herzrasenfm", "laut_fm_the_cure_radio", "laut_fm_radiohead_radio", "laut_fm_my_bloody_valentine_radio", "laut_fm_the_smiths_radio", "laut_fm_death_cab_for_cutie_radio", "laut_fm_tame_impala_radio", "laut_fm_a_motionradio", "laut_fm_the_clash_of_music", "laut_fm_schneeweissfm", "rosa_scotia_radio", "laut_fm_rockthefolk", "oui_fm_acoustic", "flux_elektro", "flux_finest", "onefm_underground", "laut_fm_royalfm", "laut_fm_1000_e", "laut_fm_alternative_radio", "dirty_radio", "george_chillsville", "loudrift", "rb_modern", "laut_fm_sza_radio", "laut_fm_mac_miller_radio", "laut_fm_daniel_caesar_radio", "laut_fm_pink_floyd_radio", "laut_fm_led_zeppelin_radio", "urban_hit_love", "laut_fm_don_toliver_radio", "laut_fm_phantogram_radio", "laut_fm_trentemoller_radio", "soma_groove_salad", "dreamscape_radio", "soma_poptron", "laut_fm_planet80s", "laut_fm_077radio", "soma_groove_salad_classic", "soma_space_station", "soma_deep_space_one", "caprice_britpop", "caprice_new_wave", "caprice_chamber_pop", "caprice_idm_ambient", "caprice_downtempo", "caprice_art_rock", "caprice_gothic_rock", "caprice_synthpop", "sunshine_peaceful_beats", "laut_fm_trip_hop", "laut_fm_downtempo", "laut_fm_tallest_man_on_earth", "laut_fm_tool_radio", "laut_fm_a_perfect_circle_radio", "laut_fm_puscifer_radio", "laut_fm_stone_prog", "soma_synphaera", "soma_groove_salad_2", "nicecream_green", "caprice_slowcore", "caprice_indie_twee", "radio_80s80s_darkwave", "laut_fm_feist_radio", "laut_fm_faye_webster_radio", "laut_fm_neutral_milk_hotel_radio", "laut_fm_moby_radio", "laut_fm_brent_faiyaz_radio", "laut_fm_partynextdoor_radio")  # 163 live bronnen; nieuwe bronnen achteraan, bestaande volgorde behouden.
# Duyster is een archief, geen negende live radiofeed.
FIFO_SOURCE_ORDER = RADIO_SOURCE_ORDER + ("duyster",)

CHECK_EVERY_SECONDS = 60  # 1 minuut; maximaal één Search en één toevoeging per ronde
SPOTIFY_SEARCH_BLOCKED_UNTIL = 0
# Actual HTTP attempts (including token retries), reset each sync round.
SPOTIFY_SEARCH_HTTP_USED = 0
SPOTIFY_SEARCH_HTTP_LIMIT = 1

# Metadata van de laatst gekozen Spotify Search-kandidaat.
# find_spotify_track() blijft gewoon een URI-string teruggeven,
# zodat bestaande code en regressietests niet veranderen.
LAST_SPOTIFY_MATCH_ISRC = None
LAST_SPOTIFY_MATCH_METADATA = None
LAST_SPOTIFY_TRIAGE = ("uncertain", [])

DATA_DIR = os.environ.get("VUURLAND_DATA_DIR", os.path.expanduser("~"))
TOKEN_FILE = os.path.join(DATA_DIR, ".vuurland_spotify_token.json")
CACHE_FILE = os.path.join(DATA_DIR, ".vuurland_spotify_cache.json")
SEEN_FILE = os.path.join(DATA_DIR, ".vuurland_seen.json")



def atomic_save_json(path, data, *, indent=2, ensure_ascii=False):
    """Never expose a partially written JSON state file."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory,
            prefix=".vuurland-", suffix=".tmp", delete=False
        ) as handle:
            temporary = handle.name
            json.dump(data, handle, indent=indent, ensure_ascii=ensure_ascii)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.unlink(temporary)


def load_cache():
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            value = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(value, dict):
        raise ValueError("Spotify-cache is geen JSON-object; state niet overschrijven")
    return value


def save_cache(cache):
    # spotify_request() writes the 429 cooldown independently of the caller's
    # in-memory cache. Never overwrite a newer, still-active disk cooldown.
    persisted = load_cache()
    v305.preserve(cache, persisted)
    now = time.time()
    for key in ("__spotify_api_blocked_until", "__spotify_search_blocked_until", "__spotify_server_error_until", "__v150_next_spotify_round_at"):
        disk_until = float(persisted.get(key, 0) or 0)
        caller_until = float(cache.get(key, 0) or 0)
        if disk_until > now and disk_until > caller_until:
            cache[key] = disk_until
    atomic_save_json(CACHE_FILE, cache, indent=2, ensure_ascii=False)
    # Klein, onafhankelijk voortgangsbestand; geen Spotify- of radiostate wijzigen.
    stage = cache.get("__v166_playlist_scan")
    complete = (cache.get("__v159_rebuild_scanned") == "vuurland-live-only-rescan-v172-2026-10-29"
                and cache.get("__v165_existing_playlist_imported") == "vuurland-live-only-import-v172-2026-10-29")
    total = int((stage or {}).get("expected_total", 0) or cache.get("__vuurland_active_playlist_count", 0) or 0)
    # v189: Bij uitgeschakelde automatische inventaris is een oude v166-stage
    # alleen een historisch overblijfsel. Toon nooit ten onrechte "bezig".
    # Niets aan cache, wachtrij, Spotify-playlist of likes wijzigen.
    if not AUTOMATIC_PLAYLIST_INVENTORY_ENABLED:
        status = "uitgeschakeld"
        scanned = 0
    else:
        scanned = int((stage or {}).get("offset", 0) or 0)
        status = "bezig" if isinstance(stage, dict) else ("voltooid" if complete else "wachten")
        if complete and not isinstance(stage, dict):
            scanned = total
    atomic_save_json(os.path.join(DATA_DIR, "spotify_scan_status.json"), {
        "status": status, "ingelezen": scanned, "totaal": total,
        "bijgewerkt_op": int(time.time()),
        "personal_playlist_audit": v274.audit_summary(cache),
        "volume3_inventory": {"status": "voltooid" if cache.get("__v274_vol3_complete") else "bezig",
                              **cache.get("__v274_vol3_scan", {})},
    }, indent=2, ensure_ascii=False)


def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            value = json.load(f)
    except FileNotFoundError:
        return set()
    if not isinstance(value, list):
        raise ValueError("Seen-state is geen JSON-lijst; niet overschrijven")
    return set(value)


def save_seen(seen):
    atomic_save_json(SEEN_FILE, sorted(seen), indent=2, ensure_ascii=False)


_startup_cache = load_cache()

# Een verlopen Spotify-rate-limit niet blijven bewaren.
SPOTIFY_SEARCH_BLOCKED_UNTIL = _startup_cache.get(
    "__spotify_search_blocked_until",
    0
)

if SPOTIFY_SEARCH_BLOCKED_UNTIL <= time.time():
    SPOTIFY_SEARCH_BLOCKED_UNTIL = 0
    if "__spotify_search_blocked_until" in _startup_cache:
        del _startup_cache["__spotify_search_blocked_until"]
        save_cache(_startup_cache)

SCOPES = (
    "playlist-read-private playlist-modify-private "
    "playlist-modify-public user-library-modify user-library-read "
    "user-read-private"  # Vereist door Spotify voor GET /search (2026).
)

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API_URL = "https://api.spotify.com/v1"


# =========================
# CONTROLE
# =========================

if not CLIENT_ID:
    print()
    print("❌ Spotify Client ID ontbreekt.")
    print()
    print("Voer eerst in:")
    print("export SPOTIFY_CLIENT_ID='JOUW_CLIENT_ID'")
    print()
    raise SystemExit


# =========================
# SPOTIFY LOGIN
# =========================

def create_pkce():
    verifier = secrets.token_urlsafe(64)

    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(
            verifier.encode()
        ).digest()
    ).decode().rstrip("=")

    return verifier, challenge


def save_token(token):
    with open(TOKEN_FILE, "w") as f:
        json.dump(token, f)

    try:
        os.chmod(TOKEN_FILE, 0o600)
    except Exception:
        pass


def load_token():
    if not os.path.exists(TOKEN_FILE):
        return None

    try:
        with open(TOKEN_FILE) as f:
            return json.load(f)
    except Exception:
        return None


def spotify_login():

    verifier, challenge = create_pkce()

    state = secrets.token_urlsafe(24)

    result = {}

    class CallbackHandler(
        http.server.BaseHTTPRequestHandler
    ):

        def do_GET(self):

            parsed = urllib.parse.urlparse(
                self.path
            )

            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return

            params = urllib.parse.parse_qs(
                parsed.query
            )

            result["code"] = params.get(
                "code",
                [None]
            )[0]

            result["state"] = params.get(
                "state",
                [None]
            )[0]

            self.send_response(200)

            self.send_header(
                "Content-Type",
                "text/html; charset=utf-8"
            )

            self.end_headers()

            self.wfile.write(
                b"""
                <html>
                <body>
                <h2>Spotify is gekoppeld!</h2>
                <p>Je kunt dit venster sluiten.</p>
                </body>
                </html>
                """
            )

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(
        ("127.0.0.1", 8888),
        CallbackHandler
    )

    thread = threading.Thread(
        target=server.handle_request
    )

    thread.daemon = True
    thread.start()

    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
    }

    url = (
        AUTH_URL
        + "?"
        + urllib.parse.urlencode(params)
    )

    print()
    print("🌐 Spotify wordt geopend...")
    print()

    webbrowser.open(url)

    thread.join(timeout=180)

    server.server_close()

    if result.get("state") != state:
        raise Exception(
            "Spotify login mislukt: verkeerde state."
        )

    if not result.get("code"):
        raise Exception(
            "Geen Spotify code ontvangen."
        )

    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type":
                "authorization_code",

            "code":
                result["code"],

            "redirect_uri":
                REDIRECT_URI,

            "client_id":
                CLIENT_ID,

            "code_verifier":
                verifier,
        },
        timeout=30
    )

    response.raise_for_status()

    token = response.json()

    token["created_at"] = int(time.time())

    save_token(token)

    return token


def get_token():

    token = load_token()

    if token:

        expires = (
            token.get("created_at", 0)
            + token.get("expires_in", 3600)
            - 60
        )

        if time.time() < expires:
            return token

        refresh_token = token.get(
            "refresh_token"
        )

        if refresh_token:

            response = requests.post(
                TOKEN_URL,
                data={
                    "grant_type":
                        "refresh_token",

                    "refresh_token":
                        refresh_token,

                    "client_id":
                        CLIENT_ID,
                },
                timeout=30
            )

            if response.status_code == 200:

                new_token = response.json()

                if (
                    "refresh_token"
                    not in new_token
                ):
                    new_token[
                        "refresh_token"
                    ] = refresh_token

                new_token[
                    "created_at"
                ] = int(time.time())

                save_token(new_token)

                return new_token

    env_refresh_token = os.environ.get("SPOTIFY_REFRESH_TOKEN")
    if env_refresh_token:
        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": env_refresh_token,
                "client_id": CLIENT_ID,
            },
            timeout=30
        )
        if response.status_code != 200:
            try:
                error_data = response.json()
                print("Spotify token fout:", error_data.get("error"))
                print("Spotify uitleg:", error_data.get("error_description"))
            except Exception:
                print("Spotify token fout: HTTP", response.status_code)
            response.raise_for_status()

        new_token = response.json()
        if "refresh_token" not in new_token:
            new_token["refresh_token"] = env_refresh_token
        new_token["created_at"] = int(time.time())
        save_token(new_token)
        return new_token

    return spotify_login()


# =========================
# SPOTIFY API
# =========================

def spotify_request(
    method,
    endpoint,
    **kwargs
):

    global SPOTIFY_SEARCH_HTTP_USED
    # Defense in depth: no code path may add/remove saved library tracks.
    # Unlike playlist writes, this endpoint is intentionally read-only.
    _library_path = str(endpoint or "").split("?", 1)[0].rstrip("/")
    if str(method or "").upper() in {"PUT", "POST", "DELETE"} and (
            _library_path in {"/me/library", "/me/tracks"}):
        raise RuntimeError("Playlist-only: Liked Songs wijzigingen zijn uitgeschakeld.")
    is_search = endpoint.split("?", 1)[0].rstrip("/") == "/search"
    max_server_errors = 5
    server_errors = 0

    while True:
        # ---------------------------------
        # BEWAARDE SPOTIFY RATE-LIMIT
        # ---------------------------------
        cache = load_cache()
        if v305.blocked(cache):
            raise RuntimeError("Spotify 429: " + v305.notice(cache))
        blocked_until = cache.get(
            "__spotify_api_blocked_until",
            0
        )

        server_until = float(cache.get("__spotify_server_error_until", 0) or 0)
        if server_until > time.time():
            raise RuntimeError("Spotify tijdelijke serverpauze is nog actief.")

        if blocked_until and time.time() < blocked_until:
            remaining = int(blocked_until - time.time())

            print()
            print(
                "⏸️ Spotify rate-limit is nog actief. "
                f"Nog ongeveer {remaining} seconden."
            )

            raise RuntimeError(
                "Spotify rate-limit is nog actief."
            )

        # Blokkering is afgelopen.
        if blocked_until:
            cache.pop(
                "__spotify_api_blocked_until",
                None
            )
            save_cache(cache)

        token = get_token()

        headers = kwargs.pop(
            "headers",
            {}
        )

        headers["Authorization"] = (
            "Bearer "
            + token["access_token"]
        )

        # Count real HTTP calls, not just matcher decisions. Never exceed two
        # Spotify Search HTTP attempts within one sync round, including retries.
        if is_search:
            if SPOTIFY_SEARCH_HTTP_USED >= SPOTIFY_SEARCH_HTTP_LIMIT:
                raise RuntimeError("Spotify Search HTTP-budget (2/2) bereikt; queue blijft bewaard.")
            SPOTIFY_SEARCH_HTTP_USED += 1
            print(f"🌐 Spotify Search HTTP: {SPOTIFY_SEARCH_HTTP_USED}/{SPOTIFY_SEARCH_HTTP_LIMIT}")

        # v146: tel echte requests per methode en endpointtype (geen tokens/IDs loggen).
        v146_kind = ("search" if is_search else
                     "playlist" if endpoint.startswith("/playlists/") else
                     "library" if endpoint.startswith("/me/library") else "other")
        print(f"📊 v146 API-call: {method} {v146_kind}")
        response = requests.request(
            method,
            API_URL + endpoint,
            headers=headers,
            timeout=30,
            **kwargs
        )

        # ---------------------------------
        # SPOTIFY RATE LIMIT / DEVELOPMENT QUOTA (v51.6)
        #
        # Niet onmiddellijk opnieuw proberen: bewaar de cooldown duurzaam,
        # ook als Retry-After slechts enkele seconden is. De runner slaat
        # daarna de state op en stopt met Spotify-aanvragen.
        # ---------------------------------
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            try:
                wait = max(1, int(retry_after))
            except (TypeError, ValueError):
                wait = 60

            # Development-quota is niet dezelfde 30-seconden-rate-limit.
            # Bij QUOTA_EXCEEDED niet elke twee minuten opnieuw proberen.
            quota_exhausted = v305.is_quota_error(response)
            if quota_exhausted:
                wait = max(wait, 3600)

            cache = load_cache()
            if quota_exhausted:
                v305.record(cache, wait)
                print("⏸️ " + v305.notice(cache))
            previous = float(cache.get("__spotify_api_blocked_until", 0) or 0)
            blocked_until = max(previous, time.time() + wait + 1)
            cache["__spotify_api_blocked_until"] = blocked_until
            save_cache(cache)
            print(
                f"⏸️ Spotify HTTP 429: cooldown {wait} seconden duurzaam "
                "opgeslagen; geen onmiddellijke retry."
            )
            raise RuntimeError(
                "Spotify 429: cooldown bewaard; deze sync-run stopt veilig."
            )

        # ---------------------------------
        # TIJDELIJKE SERVERFOUTEN
        # ---------------------------------
        if response.status_code in (500, 502, 503, 504):
            # Playlist POST is NOT idempotent. A 502 may arrive after Spotify
            # actually appended the track. Never blindly send a second POST
            # in this request: keep the FIFO item and let the next normal
            # sync perform its existing playlist/URI duplicate checks.
            _playlist_append = (str(method).upper() == "POST"
                                and re.fullmatch(r"/playlists/[^/]+/items", _library_path))
            if _playlist_append:
                cache = load_cache()
                # A playlist POST 5xx is isolated to this item: do NOT pause
                # other Spotify additions. Preserve the ambiguous URI below.
                # Record the exact uncertain URI and pre-POST count.
                # This is intentionally scoped to one append, not a playlist scan.
                _payload = kwargs.get("json") or {}
                _uris = _payload.get("uris", []) if isinstance(_payload, dict) else []
                if len(_uris) == 1 and isinstance(_uris[0], str):
                    _uncertain = {
                        "playlist_id": _library_path.split("/")[2],
                        "uri": _uris[0],
                        "before_count": cache.get("__vuurland_active_playlist_count"),
                    }
                    # v247: never lose a previous ambiguous append if a later
                    # (different) POST also returns 502.
                    _all_pending = cache.get("__v247_uncertain_playlist_appends")
                    if not isinstance(_all_pending, dict):
                        _all_pending = {}
                    _old_pending = cache.get("__v242_uncertain_playlist_append")
                    if isinstance(_old_pending, dict):
                        _old_key = str(_old_pending.get("playlist_id")) + "|" + str(_old_pending.get("uri"))
                        _all_pending[_old_key] = _old_pending
                    _all_pending[_uncertain["playlist_id"] + "|" + _uncertain["uri"]] = _uncertain
                    cache["__v247_uncertain_playlist_appends"] = _all_pending
                    cache["__v242_uncertain_playlist_append"] = _uncertain
                save_cache(cache)
                print(f"⏸️ Spotify playlist POST HTTP {response.status_code}: "
                      "onzekere toevoeging; geen blinde POST-retry, FIFO bewaard.")
                raise RuntimeError(
                    f"Spotify playlist POST HTTP {response.status_code}: "
                    "tijdelijke serverfout; status van toevoeging onzeker."
                )
            if is_search:
                # v255: no global pause on Search 5xx. One failed Search is
                # not a failed match. Let sync defer only its exact FIFO item.
                print(f"⚠️ Spotify Search HTTP {response.status_code}: tijdelijke fout; "
                      "geen algemene Spotify-pauze.")
                raise RuntimeError(
                    f"Spotify Search HTTP {response.status_code}: tijdelijke serverfout; "
                    "nummer blijft in de wachtrij, geen mislukte match."
                )
            server_errors += 1

            if server_errors > max_server_errors:
                response.raise_for_status()

            wait = min(
                60,
                2 ** (server_errors - 1)
            )

            print(
                f"⚠️ Spotify HTTP {response.status_code}. "
                f"Opnieuw proberen over {wait} seconden..."
            )

            time.sleep(wait)
            continue

        # v73: HTTP 403 is geen ontbrekend lied en geen 429.
        # Log alleen een beperkte Spotify-foutomschrijving; nooit tokens.
        # Bewaar een Spotify-only cooldown en houd de radioqueue intact.
        if response.status_code == 403:
            explanation = ""
            try:
                detail = response.json().get("error", {})
                if isinstance(detail, dict):
                    explanation = str(detail.get("message", ""))[:160]
            except (ValueError, TypeError, AttributeError):
                pass
            # v236: de publieke foutregel bevat alleen de methode en een
            # geanonimiseerd API-pad. Geen token, Spotify-ID of zoektekst.
            # Bewaar dit ook in de cache zodat de fout terug te vinden is
            # wanneer GitHub de lange lopende joblogs nog niet vrijgeeft.
            diagnosis = safe_403_detail(method, endpoint, explanation)
            print(
                f"🚫 Spotify HTTP 403: {diagnosis['method']} "
                f"{diagnosis['endpoint']} ({diagnosis['reason']})"
            )
            cache = load_cache()
            blocked_until = max(
                float(cache.get("__spotify_server_error_until", 0) or 0),
                time.time() + 3600,
            )
            cache["__spotify_server_error_until"] = blocked_until
            cache["__v236_last_spotify_403"] = {
                **diagnosis,
                "at": int(time.time()),
                "retry_after": int(blocked_until),
            }
            save_cache(cache)
            raise RuntimeError(
                f"Spotify HTTP 403 bij {diagnosis['method']} "
                f"{diagnosis['endpoint']}: toegangsweigering; 60 minuten "
                "Spotify-pauze, radiowachtrij bewaren."
            )

        # ---------------------------------
        # TOKEN VERLOPEN
        # ---------------------------------
        if response.status_code == 401:

            save_token({})

            token = get_token()

            headers["Authorization"] = (
                "Bearer "
                + token["access_token"]
            )

            if is_search:
                if SPOTIFY_SEARCH_HTTP_USED >= SPOTIFY_SEARCH_HTTP_LIMIT:
                    raise RuntimeError("Spotify Search HTTP-budget (2/2) bereikt na tokenvernieuwing.")
                SPOTIFY_SEARCH_HTTP_USED += 1
                print(f"🌐 Spotify Search HTTP: {SPOTIFY_SEARCH_HTTP_USED}/{SPOTIFY_SEARCH_HTTP_LIMIT} (tokenretry)")

            # A refreshed token does not make playlist POST idempotent.
            # Route the second HTTP response through the same 5xx guard.
            response = requests.request(
                method,
                API_URL + endpoint,
                headers=headers,
                timeout=30,
                **kwargs
            )
            if response.status_code in (500, 502, 503, 504) and (
                    str(method).upper() == "POST"
                    and re.fullmatch(r"/playlists/[^/]+/items", _library_path)):
                cache = load_cache()
                # No global Spotify cooldown even after token refresh.
                uris = (kwargs.get("json") or {}).get("uris", [])
                if len(uris) == 1 and isinstance(uris[0], str):
                    item = {
                        "playlist_id": _library_path.split("/")[2],
                        "uri": uris[0],
                        "before_count": cache.get("__vuurland_active_playlist_count"),
                    }
                    pending = cache.get("__v247_uncertain_playlist_appends")
                    if not isinstance(pending, dict):
                        pending = {}
                    old = cache.get("__v242_uncertain_playlist_append")
                    if isinstance(old, dict):
                        pending[str(old.get("playlist_id")) + "|" + str(old.get("uri"))] = old
                    pending[item["playlist_id"] + "|" + item["uri"]] = item
                    cache["__v247_uncertain_playlist_appends"] = pending
                    cache["__v242_uncertain_playlist_append"] = item
                save_cache(cache)
                raise RuntimeError(
                    f"Spotify playlist POST HTTP {response.status_code}: "
                    "tijdelijke serverfout na tokenvernieuwing; status van toevoeging onzeker."
                )

        response.raise_for_status()

        # Na afloop van de bewaakte pauze herneemt de bestaande runner
        # automatisch. Registreer pas een herstel NA een echte HTTP-success.
        if 200 <= response.status_code < 300:
            current = load_cache()
            last_403 = current.get("__v236_last_spotify_403")
            if isinstance(last_403, dict) and not last_403.get("recovered_at"):
                last_403["recovered_at"] = int(time.time())
                current["__v236_last_spotify_403"] = last_403
                save_cache(current)
                print("✅ Spotify API hersteld na eerdere HTTP 403; sync kan verder.")

        if response.content:
            return response.json()

        return {}


# =========================
# SPOTIFY PLAYLIST
# =========================

def get_playlist():
    # Gebruik altijd de bestaande Vuurland-playlist.
    return PLAYLIST_ID

# === VUURLAND AUTO VOLUMES v1 ===
VOLUME_LIMIT = 10000
# User preference: manual playlist deduplication via JMPerez Spotify Dedup.
# Never rebuild the automatic inventory from Spotify: removed songs must remain
# blocked by the historical cache, even after days or a runner restart.
AUTOMATIC_PLAYLIST_INVENTORY_ENABLED = False
VOLUME_NAME_PREFIX = "🔥 Vol "
VOLUME_EXACT_COUNT_GUARD = 10
PENDING_LIBRARY_LIKE_RETRY_SECONDS = 3600


def _get_playlist_total(playlist_id):
    # Read only authoritative item capacity, not any track metadata.
    # A cached full-volume response must not conceal manual removals.
    data = spotify_request(
        "GET",
        f"/playlists/{playlist_id}/items",
        params={"limit": 1, "offset": 0, "fields": "total"},
        headers={"Cache-Control": "no-cache"},
    )
    total = data.get("total") if isinstance(data, dict) else None
    if type(total) is not int or total < 0:
        raise RuntimeError("Ongeldige Spotify-playlisttelling; geen toevoeging.")
    return total


def _find_named_playlist(playlist_name):
    offset = 0
    while True:
        data = spotify_request(
            "GET", "/me/playlists", params={"limit": 50, "offset": offset}
        )
        items = data.get("items", []) or []
        for item in items:
            if str(item.get("name") or "") == playlist_name:
                playlist_id = str(item.get("id") or "").strip()
                if playlist_id:
                    return playlist_id
        if not data.get("next"):
            return None
        offset += len(items) or 50


def _create_volume_playlist(volume_number):
    playlist_name = f"{VOLUME_NAME_PREFIX}{volume_number}"
    data = spotify_request(
        "POST",
        "/me/playlists",
        json={
            "name": playlist_name,
            "public": False,
            "description": "Automatisch vervolg van de Vuurland Spotify-sync.",
        },
    )
    playlist_id = str(data.get("id") or "").strip()
    if not playlist_id:
        raise RuntimeError(f"Spotify gaf geen playlist-ID terug voor {playlist_name}.")
    print(f"🆕 Nieuwe Spotify-playlist aangemaakt: {playlist_name}")
    return playlist_id


# === v129 SAFE MULTI-VOLUME DEDUPE RECOVERY ===
def v129_restore_volume_dedupe(cache, active_volume_number):
    """Fail closed when completed volumes are not covered by the shared cache.

    Never publish partial rebuilds. Reads use the existing Spotify request wrapper,
    including its persistent 429 handling. No Spotify writes are performed.
    """
    if active_volume_number < 2:
        return False
    mapping = dict(cache.get("__vuurland_volume_playlists") or {})
    mapping["1"] = PLAYLIST_ID
    expected = [str(n) for n in range(1, active_volume_number + 1)]
    if any(not mapping.get(n) for n in expected):
        raise RuntimeError("v129: volume-ID ontbreekt; geen Spotify-toevoegingen")
    known_uris = cache.get("__playlist_uris")
    known_keys = cache.get("__playlist_keys")
    known_isrc = cache.get("__playlist_isrcs")
    minimum = VOLUME_LIMIT * (active_volume_number - 1)
    if (cache.get("__playlist_isrc_cache_ready") is True
            and isinstance(known_uris, list)
            and isinstance(known_keys, list)
            and isinstance(known_isrc, list)
            and len(set(known_uris)) >= minimum):
        return False
    print("🛡️ v129: onvolledige volume-cache; alle volumes veilig opnieuw lezen.")
    new_uris, new_isrcs, new_keys, new_uri_isrc = set(), set(), set(), {}
    for number in expected:
        playlist_id = mapping[number]
        offset = 0
        while True:
            data = spotify_request("GET", f"/playlists/{playlist_id}/items",
                                   params={"limit": 50, "offset": offset})
            batch = data.get("items")
            total = data.get("total")
            if not isinstance(batch, list) or not isinstance(total, int) or total < 0:
                raise RuntimeError("v129: ongeldige Spotify-pagina; herstel gestopt")
            for entry in batch:
                track = (entry or {}).get("item")
                if not isinstance(track, dict):
                    continue
                uri = track.get("uri")
                if not uri:
                    continue
                new_uris.add(uri)
                code = str((track.get("external_ids") or {}).get("isrc") or "").strip().upper()
                if code:
                    new_isrcs.add(code)
                    new_uri_isrc[uri] = code
                new_keys.update(make_playlist_keys(track))
                title = normalize_match(track.get("name", ""))
                if title:
                    for artist in track.get("artists", []) or []:
                        name = normalize_match((artist or {}).get("name", ""))
                        if name:
                            new_keys.add(f"{name}|||{title}")
            offset += len(batch)
            if offset >= total:
                break
            if not batch:
                raise RuntimeError("v129: onvolledige Spotify-paginering; herstel gestopt")
    if len(new_uris) < minimum:
        raise RuntimeError("v129: volume-herstel onvolledig; cache onveranderd")
    # Atomic swap only after all volumes have been read successfully.
    cache["__playlist_uris"] = sorted(new_uris)
    cache["__playlist_isrcs"] = sorted(new_isrcs)
    cache["__playlist_keys"] = sorted(new_keys)
    cache["__spotify_uri_isrc"] = new_uri_isrc
    cache["__playlist_isrc_cache_ready"] = True
    cache["__playlist_cache_time"] = int(time.time())
    save_cache(cache)
    print(f"✅ v129: {len(new_uris)} Spotify-tracks uit {len(expected)} volumes hersteld.")
    return True

def get_active_volume_playlist(cache):
    """Refill older volumes before growing the latest; keep shared dedupe.

    Only count reads through the normal quota-guarded wrapper. Historic
    volumes are checked hourly (one count each, not a full inventory).
    Local successful adds update the existing active count immediately.
    """
    import time

    volume_playlists = dict(cache.get("__vuurland_volume_playlists", {}))
    volume_playlists.setdefault("1", PLAYLIST_ID)
    if cache.get("__v274_vol3_complete"):
        volume_playlists.setdefault("3", "6jN0iXwqaI1xvJmuuQ3Ocj")

    try:
        previous = max(1, int(cache.get("__vuurland_active_volume", 1)))
        frontier = max(previous, max(int(n) for n in volume_playlists))
    except (TypeError, ValueError):
        raise RuntimeError("v314: ongeldige volumeregistratie; geen toevoeging.")
    if any(not volume_playlists.get(str(n)) for n in range(1, frontier + 1)):
        raise RuntimeError("v314: volume-ID ontbreekt; geen toevoeging.")
    if len(set(volume_playlists.values())) != len(volume_playlists):
        raise RuntimeError("v314: dubbele volume-ID; geen toevoeging.")

    cached_playlist_id = cache.get("__vuurland_active_playlist_id")
    cached_count = cache.get("__vuurland_active_playlist_count")
    now = time.time()
    # Persist only bounded counts and check times, not track data.
    checks = cache.get("__v314_refill_counts")
    if not isinstance(checks, dict):
        checks = {}
    older = {}
    refreshed = False
    for number in range(1, frontier):
        key = str(number)
        pid = volume_playlists[key]
        row = checks.get(key)
        if not isinstance(row, dict):
            row = {}
        stamp = row.get("checked_at")
        count = row.get("count")
        # v321: invalidate only the old capacity observations once after
        # deploying the count-only read. Preserve inventory and every queue.
        valid = (row.get("count_read_version") == 321
                 and row.get("playlist_id") == pid and type(count) is int
                 and count >= 0 and type(stamp) in (int, float)
                 and 0 <= now - stamp < 3600)
        if not valid:
            count = _get_playlist_total(pid)
            row = {"playlist_id": pid, "count": count, "checked_at": time.time(),
                   "count_read_version": 321}
            checks[key] = row
            refreshed = True
            # Only aggregate capacity, no track contents, playlist ID or token.
            print(f"v321: Volume {number} capaciteit gecontroleerd: {count}/{VOLUME_LIMIT}.")
        elif (cached_playlist_id == pid and type(cached_count) is int
              and cached_count >= 0):
            # A local append, exact capacity check, or previous 502 recovery
            # may have changed the count since the hourly observation.
            count = cached_count
            row["count"] = count
        older[number] = count
    cache["__v314_refill_counts"] = checks

    # Lowest-numbered known gap first. The frontier remains the highest
    # registered volume even while the active write destination is older.
    target = next((n for n, count in older.items() if count < VOLUME_LIMIT), frontier)
    volume_number = target
    playlist_id = volume_playlists[str(target)]
    # Reuse an authoritative count obtained while selecting the destination.
    # The next sync stage must not repeat that exact count immediately.
    target_checked_at = None
    if target in older:
        cached_count = older[target]
        target_checked_at = checks[str(target)]["checked_at"]
    elif (cached_playlist_id != playlist_id or type(cached_count) is not int
          or cached_count < 0):
        cached_count = _get_playlist_total(playlist_id)
        target_checked_at = time.time()

    # A cached full frontier may have lost a track just before rollover.
    # Confirm capacity once before opening or selecting a new volume.
    if (cached_count >= VOLUME_LIMIT and volume_number == frontier
            and cached_playlist_id == playlist_id and target_checked_at is None):
        cached_count = _get_playlist_total(playlist_id)
        target_checked_at = time.time()

    while cached_count >= VOLUME_LIMIT:
        next_volume = volume_number + 1
        next_key = str(next_volume)
        next_name = f"{VOLUME_NAME_PREFIX}{next_volume}"

        next_playlist_id = volume_playlists.get(next_key)
        if not next_playlist_id:
            next_playlist_id = _find_named_playlist(next_name)

        if next_playlist_id:
            next_count = _get_playlist_total(next_playlist_id)
            target_checked_at = time.time()
        else:
            next_playlist_id = _create_volume_playlist(next_volume)
            next_count = 0
            # New playlist: retain the regular authoritative count check.
            target_checked_at = None

        volume_playlists[next_key] = next_playlist_id
        volume_number = next_volume
        playlist_id = next_playlist_id
        cached_count = next_count

    if cached_playlist_id != playlist_id:
        # The existing delta cursor and count timestamp are target-specific.
        cache.pop("__v177_playlist_delta", None)
        cache.pop("__v164_playlist_count_checked_at", None)
        if volume_number < frontier:
            print(f"v314: Volume {volume_number} aanvullen ({cached_count}/{VOLUME_LIMIT}).")

    if target_checked_at is not None:
        # Same playlist: never replace a newer count-check timestamp with an
        # older refill observation. Changed playlist: timestamp was cleared.
        cache["__v164_playlist_count_checked_at"] = max(
            float(cache.get("__v164_playlist_count_checked_at", 0) or 0),
            target_checked_at,
        )
    if refreshed or cached_playlist_id != playlist_id:
        print(f"v321: Schrijfbestemming Volume {volume_number}.")
    cache["__vuurland_volume_playlists"] = volume_playlists
    cache["__vuurland_active_volume"] = volume_number
    cache["__vuurland_active_playlist_id"] = playlist_id
    cache["__vuurland_active_playlist_count"] = cached_count
    save_cache(cache)
    return playlist_id, volume_number, cached_count


# Playlist-only policy (2026-11-15): do NOT add any more Spotify Liked Songs.
# Keep previously saved likes and existing pending records untouched: neither
# retry nor delete them. Playlist POST and all dedupe safeguards remain active.
AUTO_LIKE_NEW_TRACKS = False


def save_track_to_library(uri):
    """Legacy entry point. Library writes deliberately disabled."""
    return None


def _v153_send_pending_like(cache, uri):
    """Do not replay historical pending likes while playlist-only mode is on."""
    return False


def _attempt_library_like(cache, uri):
    """Playlist additions never enqueue a new liked-song action."""
    return False


def _retry_one_pending_library_like(cache):
    """Existing pending likes are inert; never re-send them."""
    return False


def existing_tracks(playlist_id):
    tracks = set()
    keys = set()
    offset = 0

    while True:
        data = spotify_request(
            "GET",
            f"/playlists/{playlist_id}/items",
            params={
                "limit": 100,
                "offset": offset
            }
        )

        for item in data.get("items", []):
            track = item.get("item")

            if track:
                uri = track.get("uri")

                if uri:
                    tracks.add(uri)

                title = track.get("name", "").strip().lower()
                artists = track.get("artists", [])

                for artist in artists:
                    artist_name = artist.get("name", "").strip().lower()

                    if title and artist_name:
                        keys.add((artist_name, title))

        if not data.get("next"):
            break

        offset += 100

    return tracks, keys


# =========================
# ONLINE RADIO BOX
# =========================

# v145: alleen tijdelijke RadioBox-HTTP/verbindingproblemen opvangen.
# Geen Spotify-retries, geen wijziging aan FIFO of muziekmatcher.
_v277_live_poll = threading.local()


def v145_fetch_radiobox_response(source_url, source_name):
    import requests
    import time

    # Live polling retries in the next round instead of blocking all feeds.
    # Standalone/manual callers retain the original three-attempt policy.
    live_poll = getattr(_v277_live_poll, "active", False)
    attempts = 1 if live_poll else 3
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(
                source_url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=(4, 8) if live_poll else 30,
            )
            response.raise_for_status()
            return response
        except (requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.ChunkedEncodingError,
                requests.exceptions.ContentDecodingError) as error:
            temporary_error = error
        except requests.exceptions.HTTPError as error:
            status = getattr(getattr(error, "response", None), "status_code", None)
            if status not in (408, 429, 500, 502, 503, 504):
                raise  # Echte HTTP-fouten niet maskeren.
            temporary_error = error
        if attempt < attempts:
            print(f"⚠️ {source_name}: tijdelijke RadioBox-fout; "
                  f"poging {attempt}/3 mislukt, opnieuw proberen.")
            time.sleep(2 if attempt == 1 else 5)
    print(f"⏭️ {source_name}: na {attempts} mislukte poging(en) alleen deze bron "
          "voor deze ronde overgeslagen. Volgende ronde opnieuw; "
          "vorige bronstand en FIFO blijven bewaard.")
    return None


def v280_verified_radio_title(artist, title):
    """Correct an explicitly confirmed truncated radio year, not numeric titles."""
    if (str(artist or "").strip().casefold() == "the waterboys"
            and str(title or "").strip().casefold() == "the whole of the moon 198"):
        return "The Whole of the Moon"
    return title


def v262_metadata(artist, title):
    """Lossless radio annotations plus independently verified artist identities."""
    a, t = str(artist or "").strip(), str(title or "").strip()
    t = v280_verified_radio_title(a, t)
    # German broadcasting credit "mit" means featuring, not a language verdict.
    a = re.sub(r"\s+mit\s+", " feat. ", a, flags=re.I) if re.fullmatch(r"[\w .'-]+ mit [\w .'-]+", a, flags=re.I) and len(a.split(" mit ")[-1].split()) >= 2 else a
    # Only a redundant number gloss, never an arbitrary parenthetical title.
    numbers = dict(zip(("zero","one","two","three","four","five","six","seven","eight","nine","ten"), range(11)))
    m = re.fullmatch(r"(\d+)\s*\(([A-Za-z]+)\)", t)
    if m and numbers.get(m.group(2).lower()) == int(m.group(1)):
        t = m.group(2)
    # Move explicitly marked guest before a terminal mix into the credit field;
    # retain the named mix for normal version validation.
    m = re.fullmatch(r"(.+?)\s+(?:feat\.?|ft\.?|featuring)\s+([^()]+?)\s*(\([^()]+?\s+(?:remix|mix)\))", t, flags=re.I)
    if m:
        a += " feat. " + m.group(2).strip()
        t = m.group(1).strip() + " " + m.group(3)
    # Verified identities are not generic nickname or surname guesses.
    key = (a.casefold(), t.casefold())
    corrections = {
        ("wolfman feat. pete doherty", "for lovers"): ("Wolfman feat. Peter Doherty", "For Lovers"),
        ("sarah harmer", "basement apartment"): ("Sarah Harmer", "Basement Apt."),
        ("exit calm", "were on our own"): ("Exit Calm", "We're On Our Own"),
        ("sj hoffmann & clairval", "soap operas from venezuela"): ("SJ Hoffman & Clairval", t),
        ("musto & rietze", "caving"): ("Luca Musto & Florian Rietze", t),
        ("princess goes to the butterfly museum", "too cool to care"): ("Princess Goes", t),
        ("jean michel jarre", "aerozone"): ("Jean-Michel Jarre", t),
        ("curve", "rising (headspace remix)"): ("Curve", "Rising (Headspace Mix)"),
    }
    return corrections.get(key, (a, t))


def v261_station_jingle(artist, title):
    """Explicit station jingles, including concatenated station-name labels."""
    a = re.sub(r"[^\w]+", "", str(artist or "").casefold())
    t = str(title or "").strip().casefold()
    if re.fullmatch(r"jingles?\s*[-_ ]*\d*[-_ ]*", t):
        return True
    compact = re.sub(r"[^\w]+", "", t)
    return bool(a and re.fullmatch(re.escape(a) + r"jingles?\d*", compact))


def v276_non_music(source, artist, title):
    """Single conservative gate for radio ingestion, FIFO and Spotify matching."""
    return bool((source in ("caprice_dream_pop", "caprice_shoegaze", "caprice_post_rock", "caprice_post_punk", "caprice_trip_hop", "caprice_chillwave", "caprice_indie_rock", "caprice_indie_electronic", "caprice_darkwave", "caprice_math_rock", "caprice_psychedelic_rock", "caprice_space_rock", "caprice_britpop", "caprice_new_wave", "caprice_chamber_pop", "caprice_idm_ambient", "caprice_downtempo", "caprice_art_rock", "caprice_gothic_rock", "caprice_synthpop", "caprice_slowcore", "caprice_indie_twee")
                 and v318.non_music(source, artist, title)) or v261_station_jingle(artist, title) or v263.jingle(artist, title)
                or v256_non_music_fragment(source, artist, title)
                or v271.radio_set(title) or v272.non_music(artist, title)
                or is_interview_fragment(title))


def v276_clean_radio_queue(live_queue):
    before = len(live_queue)
    live_queue[:] = [item for item in live_queue if not (
        isinstance(item, dict) and not v274.direct_uri(item)
        and v276_non_music(item.get("source"), item.get("artist", ""), item.get("title", "")))]
    removed = before - len(live_queue)
    if removed:
        print(f"🧹 v276: {removed} jingles/reclames/spraakfragmenten uit FIFO verwijderd.")
    return removed


def v261_version_parts(value):
    """Peel only explicit trailing Instrumental/Original Mix labels."""
    raw = str(value or "").strip()
    label = r"(instrumental(?:\s+(?:version|mix))?|original\s+mix)"
    pattern = re.compile(
        r"(?:\s*\(\s*" + label + r"\s*\)|\s*\[\s*" + label
        + r"\s*\]|\s*[,–—-]\s*" + label + r")\s*$", re.I)
    labels = []
    while True:
        match = pattern.search(raw)
        if not match:
            break
        found = next(x for x in match.groups() if x is not None)
        labels.append("instrumental" if found.lower().startswith("instrumental") else "mix")
        raw = raw[:match.start()].strip()
    if raw and labels and len(set(labels)) == 1:
        return raw, labels[0]
    return str(value or "").strip(), None


def get_radiobox_tracks(
    source_url,
    source_name,
    program_labels=None,
    *,
    title_first=False,
):
    print(
        f"📻 {source_name} wordt gecontroleerd..."
    )

    response = v145_fetch_radiobox_response(source_url, source_name)
    if response is None:
        return []

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    tracks = []
    seen = set()

    import re

    if program_labels is None:
        program_labels = set()

    program_labels = {
        str(label).lower().strip()
        for label in program_labels
    }

    rows = []
    if source_name == "Pinguin Radio":
        from datetime import datetime
        from zoneinfo import ZoneInfo
        local_day = datetime.now(ZoneInfo("Europe/Brussels")).weekday()

    for element in soup.find_all(["tr", "li"]):
        row_text = " ".join(
            element.stripped_strings
        )

        time_match = re.search(
            r"\b(\d{1,2}:\d{2})\b\s*(.*)$",
            row_text,
        )

        if not time_match:
            continue

        time_value = time_match.group(1)
        entry = time_match.group(2).strip()

        if not entry:
            continue

        entry_lower = entry.lower().strip()

        # Current-day RadioBox playlist: reject the entire Friday metal slot.
        if source_name == "Pinguin Radio" and local_day == 4 and int(time_value.split(":")[0]) >= 22:
            continue

        if entry_lower in program_labels:
            continue

        # Radio Paradise niet-muziekregels nooit verwerken.
        if (
            "commercial-free" in entry_lower
            and "listener-supported" in entry_lower
        ):
            continue

        track_id = None

        link = element.find(
            "a",
            href=re.compile(r"/track/\d+/"),
        )

        if link:
            match_id = re.search(
                r"/track/(\d+)/",
                link.get("href", ""),
            )

            if match_id:
                track_id = match_id.group(1)

        rows.append(
            {
                "time": time_value,
                "entry": entry,
                "entry_lower": entry_lower,
                "track_id": track_id,
            }
        )

    def add_track(artist, title):
        artist = artist.strip()
        title = title.strip()

        if not artist or not title:
            return

        if artist.lower() == title.lower() or v261_station_jingle(artist, title) or v263.jingle(artist, title):
            return

        if len(artist) > 150 or len(title) > 300:
            return

        program_text = (
            f"{artist} {title}"
            .strip()
            .lower()
        )

        if program_text in program_labels:
            return

        key = (
            artist.lower(),
            title.lower(),
        )

        if key in seen:
            return

        seen.add(key)

        tracks.append(
            (artist, title)
        )

    i = 0

    while i < len(rows):
        row = rows[i]
        entry = row["entry"]

        # OUI FM Acoustic's station metadata is TITLE - ARTIST, including
        # spaced dashes inside performance titles. Split at the final dash.
        # Fail closed for any ambiguous split-row layout on this source.
        if title_first:
            reverse_match = re.match(r"^(.+)\s+-\s+(.+)$", entry)
            if reverse_match:
                add_track(reverse_match.group(2), reverse_match.group(1))
            i += 1
            continue

        # Normaal formaat:
        # ARTIST - TITLE
        match = re.match(
            r"^(.+?)\s+-\s+(.+)$",
            entry,
        )

        if match:
            add_track(
                match.group(1),
                match.group(2),
            )

            i += 1
            continue

        # RadioBox split-formaat:
        # artiest en titel op twee regels
        # met hetzelfde tijdstip.
        if i + 1 < len(rows):
            next_row = rows[i + 1]

            if (
                row["time"] == next_row["time"]
                and row["entry_lower"]
                not in program_labels
                and next_row["entry_lower"]
                not in program_labels
                and row["entry_lower"]
                != next_row["entry_lower"]
            ):
                first_is_track = (
                    row["track_id"] is not None
                )

                second_is_track = (
                    next_row["track_id"] is not None
                )

                if first_is_track and second_is_track:
                    add_track(
                        row["entry"],
                        next_row["entry"],
                    )

                    i += 2
                    continue

        i += 1

    return tracks



def get_somafm_tracks(channel_id, source_name):
    """SomaFM: laatste gespeelde tracks, nieuwste eerst; nooit audio downloaden."""
    import requests

    # SomaFM publiceert korte trackgeschiedenissen als JSON. HTML is fallback.
    url = f"https://somafm.com/songs/{channel_id}.json"
    songs = []
    try:
        response = requests.get(
            url, headers={"User-Agent": "VuurlandSpotifySync/1.0"},
            timeout=12,
        )
        response.raise_for_status()
        data = response.json()
        raw = data.get("songs", []) if isinstance(data, dict) else []
        if isinstance(raw, list):
            for song in raw:
                if not isinstance(song, dict):
                    continue
                artist = str(song.get("artist") or "").strip()
                title = str(song.get("title") or "").strip()
                if artist and title:
                    songs.append((artist, title))
    except (requests.RequestException, ValueError, TypeError) as error:
        print(f"⚠️ {source_name}: JSON-feed tijdelijk onbruikbaar: {error}")

    if not songs:
        try:
            response = requests.get(
                (f"https://somafm.com/{channel_id}/songhistory.html"
                 if channel_id in {"synphaera", "groovesalad2"}
                 else f"https://somafm.com/{channel_id}/played"),
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=12,
            )
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for table in soup.find_all("table"):
                for row in table.find_all("tr"):
                    columns = row.find_all("td", recursive=False)
                    # SomaFM: Played At | Artist | Song | Album.
                    if len(columns) < 3:
                        continue
                    artist = columns[1].get_text(" ", strip=True)
                    title = columns[2].get_text(" ", strip=True)
                    if artist and title:
                        songs.append((artist, title))
        except requests.RequestException as error:
            print(f"⏭️ {source_name}: HTML-fallback onbereikbaar: {error}")

    cleaned, seen = [], set()
    for artist, title in songs:
        if not artist or not title or len(artist) > 150 or len(title) > 300:
            continue
        if artist.lower() in {"break", "station id", "somafm", "soma fm"}:
            continue
        if "station id" in title.lower() or title.lower() in {"break", "station id"}:
            continue
        key = (artist.casefold(), title.casefold())
        if key not in seen:
            seen.add(key)
            cleaned.append((artist, title))
    print(f"🎧 {source_name}: {len(cleaned)} recente nummers.")
    return cleaned


def get_soma_digitalis_tracks():
    return get_somafm_tracks("digitalis", "SomaFM Digitalis")


def get_soma_folkfwd_tracks():
    return get_somafm_tracks("folkfwd", "SomaFM Folk Forward")


def get_rtbf_jam_tracks():
    from v291_rtbf_jam import fetch_tracks
    return [(a, t) for a, t in fetch_tracks()
            if not v276_non_music("rtbf_jam", a, t)]


def get_soma_fluid_tracks():
    return get_somafm_tracks("fluid", "SomaFM Fluid")


def get_soma_n5md_tracks():
    return get_somafm_tracks("n5md", "SomaFM n5MD")


def get_caprice_indie_folk_tracks():
    from v290_caprice_indie_folk import fetch_tracks
    return fetch_tracks()


def get_black_corvette_tracks():
    return get_radiobox_tracks("https://onlineradiobox.com/fr/blackcorvette/playlist/?lang=en", "Black Corvette")


def get_soma_indiepop_tracks():
    return get_somafm_tracks("indiepop", "SomaFM Indie Pop Rocks!")


def get_soma_lush_tracks():
    return get_somafm_tracks("lush", "SomaFM Lush")


def get_soma_beatblender_tracks():
    return get_somafm_tracks("beatblender", "SomaFM Beat Blender")


def get_george_chillsville_tracks():
    tracks = get_radiobox_tracks("https://onlineradiobox.com/nz/georgefmchillsville/playlist/?lang=en", "George FM Chillsville")
    return [(a, t) for a, t in tracks
            if not any(marker in (a + " " + t).casefold() for marker in ("gfm swp:", "chillsville music plus", "station ident"))
            and a.casefold().strip() != "artist"
            and not v276_non_music("george_chillsville", a, t)]


def get_radio_nova_porto_tracks():
    tracks = get_radiobox_tracks("https://onlineradiobox.com/pt/nova/playlist/?lang=en", "Radio Nova Porto", {"boas festas", "facebook: radionovaporto"})
    return [(a, t) for a, t in tracks
            if not any(marker in (a + " " + t).casefold() for marker in ("facebook:", "radionovaporto", "boas festas", "station ident"))
            and not v276_non_music("radio_nova_porto", a, t)]


# New broad music family feeds are intentionally restricted to known fits.
# These are source-local boundaries; existing discovery sources and global
# exclusions are unchanged. No artist identity inference from language.
_V326_ALT_SOUL = frozenset({
    "sza", "frank ocean", "mac miller", "daniel caesar", "sampha", "blood orange",
    "fka twigs", "loyle carner", "cleo sol", "kelela", "snoh aalegra",
    "brent faiyaz", "jorja smith", "steve lacy", "the internet", "kali uchis",
    "kaytranada", "ravyn lenae", "tinashe", "solange", "h.e.r.", "giveon",
    "miguel", "amber mark", "mahalia", "foushee", "fousheé",
    "childish gambino", "tyler, the creator", "tyler the creator", "anderson .paak", "little simz",
    "james blake", "moses sumney", "sault", "dominic fike", "rex orange county",
    "smino", "saba", "isaiah rashad", "noname", "earl sweatshirt",
    "thundercat", "masego", "ari lennox", "kehlani",
    "omar apollo", "dijon", "mk.gee", "6lack", "kaash paige", "partynextdoor", "jhené aiko", "victoria monet",
})
_V326_OLDER_ROCK = frozenset({
    "pink floyd", "led zeppelin", "david gilmour", "roger waters", "syd barrett",
    "richard wright", "nick mason", "genesis", "camel", "yes", "king crimson",
    "the alan parsons project", "porcupine tree", "steven wilson", "airbag",
    "marillion", "jethro tull", "the moody blues", "supertramp", "rush",
    "the who", "the yardbirds", "cream", "jimi hendrix", "the jimi hendrix experience",
    "the doors", "fleetwood mac", "david bowie", "the beatles", "neil young",
    "the rolling stones", "dire straits", "the kinks", "crosby, stills & nash",
    "crosby, stills, nash & young", "traffic", "the animals", "the band",
    "peter gabriel", "roxy music", "liverpool express", "the byrds",
})
_V326_INDIE_ROCK = frozenset({
    "sam fender", "fontaines d.c.", "fontaines dc", "placebo", "editors",
    "interpol", "white lies", "wolf alice", "radiohead", "the war on drugs",
    "slowdive", "the haunted youth", "nothing but thieves", "the xx", "the cure",
    "sufjan stevens", "band of horses", "nick cave & the bad seeds", "nick cave",
    "ben howard", "the national", "diiv", "newdad", "bleech 9:3", "bleech 9 3", "the smiths",
    "cocteau twins", "beach house", "nation of language", "the jesus and mary chain",
    "cigarettes after sex", "m83", "phoenix", "the strokes", "the last dinner party",
    "inhaler", "the murder capital", "the slow show", "bdrmm", "dry cleaning",
    "yard act", "shame", "black country, new road", "big thief", "bon iver",
    "foals", "the maccabees", "bombay bicycle club", "frightened rabbit",
    "the twilight sad", "the amazons", "the joy formidable",
    "echo & the bunnymen", "the chameleons", "joy division", "new order",
    "depeche mode", "the verve", "oasis", "blur", "pulp", "the libertines",
    "the killers", "lcd soundsystem", "future islands", "the big moon",
    "alvvays", "wolf parade", "the radio dept.", "metric",
})
_V326_SCOPE = {
    "loudrift": _V326_INDIE_ROCK,
    "rb_modern": _V326_ALT_SOUL,
    "laut_fm_sza_radio": _V326_ALT_SOUL,
    "laut_fm_mac_miller_radio": _V326_ALT_SOUL,
    "laut_fm_daniel_caesar_radio": _V326_ALT_SOUL,
    "urban_hit_love": _V326_ALT_SOUL,
    "laut_fm_don_toliver_radio": _V326_ALT_SOUL,
    "laut_fm_pink_floyd_radio": _V326_OLDER_ROCK,
    "laut_fm_led_zeppelin_radio": _V326_OLDER_ROCK,
}

def v326_music_scope(source, artist, title=""):
    scope = _V326_SCOPE.get(source)
    if scope is None:
        return True
    if scope is _V326_ALT_SOUL and drake_primary_credit(artist):
        return drake_rnb_track_allowed(artist,title)
    if scope is _V326_ALT_SOUL and melodic_primary_credit(artist):
        return melodic_track_allowed(artist,title)
    name = " ".join(str(artist).casefold().split())
    # Exact full artist or an explicit guest-credit separator; not contains.
    primary = re.split(r"\s+(?:feat\.?|ft\.?|featuring|with)\s+|\s*\(\s*(?:feat\.?|ft\.?)\s+", name, maxsplit=1, flags=re.I)[0].strip()
    return name in scope or primary in scope


def v326_source_hygiene(source, name, tracks):
    """Only explicit station identifiers; existing global music filters stay unchanged."""
    station_labels = {name.casefold(), name.casefold().replace("laut.fm ", ""),
                      "laut.fm", "station id", "station ident", "jingle", "advertising"}
    result = []
    for artist, title in tracks:
        a, t = artist.strip().casefold(), title.strip().casefold()
        combined = a + " " + t
        if source == "laut_fm_077radio" and a in {"077radio", "077 radio"} and t == "your alternative":
            continue
        if source in {"sunshine_peaceful_beats", "egofm_flash"}:
            # The dedicated chilled channel occasionally plays commercial
            # pop remixes. Exclude the observed broad pop/dance artists only
            # here, leaving unfamiliar melodic electronic artists welcome.
            primary = re.split(r"\s*(?:,|;)\s*|\s+(?:&|feat\.?|ft\.?)\s+", a, maxsplit=1, flags=re.I)[0].strip()
            if primary in {"ed sheeran", "kygo", "lost frequencies", "david guetta", "calvin harris", "armin van buuren", "martin garrix"}:
                continue
            if ((source == "sunshine_peaceful_beats" and a == "sunshine live" and t == "peaceful beats")
                    or (source == "egofm_flash" and a in {"egofm", "ego flash", "egoflash"} and t in {"egoflash", "ego flash", "station id"})):
                continue
        if source == "radio_indiexl":
            # The indie station appends a bare release year to its titles.
            # Remove that source annotation only, preserving named live/edit/
            # remix/remaster labels and the original artist credit.
            if (a in {"het radionieuws", "indiexl", "durf te ontdekken, luister indiexl"}
                    or t == "durf te ontdekken, luister indiexl"):
                continue
            if a in {"within temptation", "metallica", "rammstein", "slayer", "slipknot", "limp bizkit"}:
                continue
            title = re.sub(r"\s+\((?:19|20)\d{2}\)\s*$", "", title).strip()
            if not title:
                continue
            t = title.casefold()
        if source == "laut_fm_bristol_sound" and a in {"thebristolsoundweb radio", "thebristolsoundwebradio", "the bristol sound webradio"}:
            continue
        if a in station_labels or t in station_labels or a == "break / station id":
            continue
        if (("commercial-free" in combined and "listener-supported" in combined)
                or "news loudrift radio" in combined
                or a in {"laut.fm nachrichten", "laut.fm wetter"}
                or t in {"laut.fm nachrichten", "laut.fm wetter"}):
            continue
        if v326_music_scope(source, artist, title) and not v276_non_music(source, artist, title):
            result.append((artist, title))
    return result


def get_v326_radiobox_tracks(source, name, url, title_first=False):
    tracks = get_radiobox_tracks(url, name, {name.casefold()}, title_first=title_first)
    return v326_source_hygiene(source, name, tracks)


def get_v326_laut_tracks(source, name, slug):
    return v326_source_hygiene(source, name, get_laut_fm_station_tracks(slug, name))


def get_vuurland_tracks():
    return get_radiobox_tracks(
        SOURCE_URL,
        "Studio Brussel Vuurland",
        {
            "studio brussel vuurland",
            "oud - vrt studio brussel vuurland",
        },
    )


def get_mellow_mix_tracks():
    return get_radiobox_tracks(
        MELLOW_MIX_SOURCE_URL,
        "Radio Paradise Mellow Mix",
    )


def get_eight_radio_tracks():
    """8Radio's ordinary artist-title RadioBox history, no new taste filter."""
    return [(a,t) for a,t in get_radiobox_tracks(
        "https://onlineradiobox.com/ie/8radio/playlist/?lang=en", "8Radio"
    ) if a.strip().casefold() not in ("8radio.com", "8radio", "8 radio", "station id", "jingle")
       and not v276_non_music("eight_radio", a, t)]


def get_morow_fm_tracks():
    """Morow RadioBox history, with station-only metadata excluded."""
    return [(a, t) for a, t in get_radiobox_tracks(
        "https://onlineradiobox.com/fr/morow/playlist/?lang=en", "Morow FM"
    ) if not v276_non_music("morow_fm", a, t)]


def get_laut_fm_prog_fm_tracks():
    return [(a, t) for a, t in get_laut_fm_station_tracks("prog_fm", "laut.fm Prog FM")
            if not v276_non_music("laut_fm_prog_fm", a, t)]


def get_radio_robotic_tracks():
    return v299.fetch_tracks(v145_fetch_radiobox_response)


def get_radio_phenix_tracks():
    """Live RadioBox history; first observation is a baseline, not backfill."""
    return [(a, t) for a, t in get_radiobox_tracks(
        "https://onlineradiobox.com/fr/phenix927/playlist/?lang=en", "Radio Phenix"
    ) if not v276_non_music("radio_phenix", a, t)]


def get_electronic_radiobox_tracks(source, name, url):
    """Radio history only; exclude explicit station identifiers and nonmusic."""
    station_labels = {name.casefold(), "fluxfm - elektroflux", "fluxfm - fluxfinest",
                      "fluxfm - finest", "1.fm - gorilla fm radio", "1fm30"}
    return [(a, t) for a, t in get_radiobox_tracks(url, name, station_labels)
            if a.strip().casefold() not in station_labels
            and t.strip().casefold() not in station_labels
            and not v276_non_music(source, a, t)]


def get_fip_electro_tracks():
    """Only explicit timestamped artist/title rows, never stale history."""
    from datetime import datetime, timezone
    try:
        response = requests.get("https://fulldial.com/fip-electro-fr/playlist/",
                                timeout=(4, 8), headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        rows = []
        for row in soup.select('section[aria-labelledby="h-history"] li.lr[data-at]'):
            artist, title, stamp = row.select_one("span.la"), row.select_one("span.lt"), row.select_one("time[datetime]")
            if not (artist and title and stamp):
                continue
            a, t = artist.get_text(" ", strip=True), title.get_text(" ", strip=True)
            if not a or not t or len(a) > 150 or len(t) > 300 or t.casefold() == "le direct":
                continue
            try:
                at = datetime.fromisoformat(stamp["datetime"].replace("Z", "+00:00")).timestamp()
            except (ValueError, KeyError, TypeError):
                continue
            if at > time.time() + 60 or v276_non_music("fip_electro", a, t):
                continue
            rows.append((at, a, t))
        rows.sort(reverse=True)
        if not rows or time.time() - rows[0][0] > 7200:
            return []
        return [(a, t) for _, a, t in rows]
    except (requests.RequestException, ValueError):
        return []


def get_dirty_radio_tracks():
    """Read the explicit Ch1 history metadata; no stream or embedded media."""
    try:
        response = requests.get("https://liveradiouk.com/57842-dirtyradio.html",
                                timeout=(4, 8), headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        rows = []
        for row in soup.select("#playlistSection #playlistTracks button.ef-item"):
            artist, title, stamp = row.select_one(".ef-artist"), row.select_one(".ef-song"), row.select_one(".ef-time[data-ts]")
            if not (artist and title and stamp):
                continue
            a, t = artist.get_text(" ", strip=True), title.get_text(" ", strip=True)
            if not a or not t or len(a) > 150 or len(t) > 300:
                continue
            # The feed occasionally truncates a featured credit; never guess.
            if t.count("(") != t.count(")") or t.count("[") != t.count("]") or t.endswith(("…", "...")):
                continue
            try:
                at = int(stamp["data-ts"])
            except (ValueError, KeyError, TypeError):
                continue
            if at <= 0 or at > time.time() + 60 or v276_non_music("dirty_radio", a, t):
                continue
            rows.append((at, a, t))
        rows.sort(reverse=True)
        if not rows or time.time() - rows[0][0] > 7200:
            return []
        return [(a, t) for _, a, t in rows]
    except (requests.RequestException, ValueError):
        return []


def get_flux_lounge_tracks():
    """Live RadioBox history; first observation is a baseline, not backfill."""
    return [(a, t) for a, t in get_radiobox_tracks(
        "https://onlineradiobox.com/de/fluxlounge/playlist/?lang=en", "FluxLounge"
    ) if not v276_non_music("flux_lounge", a, t)]


def get_egofm_rnb_tracks():
    """egoFM R&B: alleen de zichtbare Online Radio Box-livemetingen."""
    return get_radiobox_tracks(EGOFM_RNB_SOURCE_URL, "egoFM R&B")


def get_egofm_chillout_tracks():
    """egoFM Chillout: Online Radio Box-playlist, met veilige live-nulmeting."""
    return get_radiobox_tracks(EGOFM_CHILLOUT_SOURCE_URL, "egoFM Chillout")


# Bewust geen brede house/techno- of nachtfilter: de bron bevat veel passende
# elektronische parels. Alleen twee uitgesproken rave-opnames uitsluiten.
DJ_NEIHTUL_EXCLUDED_TRACKS = frozenset({
    ("human resource", "dominator"),
    ("human ressource", "dominator"),
    ("hardfloor", "acperience 1"),
})


def get_dj_neihtul_tracks():
    """DJ Neihtul: live RadioBox-feed, zonder historische backfill."""
    raw = get_radiobox_tracks(DJ_NEIHTUL_SOURCE_URL, "DJ Neihtul")
    selected = []
    for artist, title in raw:
        key = (" ".join(artist.casefold().split()),
               " ".join(title.casefold().split()))
        if key in DJ_NEIHTUL_EXCLUDED_TRACKS or v191_is_german_vocal_risk(artist, title):
            print(f"⏭️ DJ Neihtul: uitgesloten opname/taalrisico: {artist} — {title}")
            continue
        selected.append((artist, title))
    return selected


def get_gri_balkon_tracks():
    """Gri Balkon: brede elektronische selectie, zonder stationjingles.

    Gri Balkon - TR/TR 2/TR 3 zijn stationidentificaties, geen muziek.
    Duitstalige titelsignalen blijven geblokkeerd; andere muziek blijft
    onderworpen aan de bestaande globale taal-, Spotify- en duplicatechecks.
    """
    raw = get_radiobox_tracks(GRI_BALKON_SOURCE_URL, "Gri Balkon")
    selected = []
    for artist, title in raw:
        station_artist = " ".join(str(artist).casefold().split())
        station_title = " ".join(str(title).casefold().split())
        if station_artist == "gri balkon" and station_title in {"tr", "tr 2", "tr 3"}:
            print(f"⏭️ Gri Balkon: stationjingle overgeslagen: {artist} — {title}")
            continue
        if v191_is_german_vocal_risk(artist, title):
            print(f"⏭️ Gri Balkon: Duitse taalsignalen: {artist} — {title}")
            continue
        selected.append((artist, title))
    return selected


def get_ignoreradio_shoegaze_tracks():
    """Ignoreradio Shoegaze: uitsluitend nieuwe live-plays na een nulmeting."""
    raw = get_radiobox_tracks(IGNORERADIO_SHOEGAZE_SOURCE_URL, "Ignoreradio Shoegaze")
    selected = []
    for artist, title in raw:
        if v191_is_german_vocal_risk(artist, title):
            print(f"⏭️ Ignoreradio Shoegaze: Duitse taalsignalen: {artist} — {title}")
            continue
        selected.append((artist, title))
    return selected


def get_big_sonic_heaven_tracks():
    return get_radiobox_tracks(
        BIG_SONIC_HEAVEN_SOURCE_URL,
        "Big Sonic Heaven Radio",
        {"big sonic heaven radio"},
    )


def get_radio_britannia_tracks():
    # Bronfilter vóór FIFO en Spotify Search. Globaal muziekbeleid blijft actief.
    return [(artist, title) for artist, title in get_radiobox_tracks(
        RADIO_BRITANNIA_SOURCE_URL, "Radio Britannia"
    ) if not v256_non_music_fragment("radio_britannia", artist, title)
       and not v256_britannia_heavy_caution(artist, title)]


def get_wbru_tracks():
    # Alleen muziek uit WBRU. DJ-IDs, gesproken station-promos en
    # reclamefragmenten horen nooit in Spotify of de gedeelde FIFO.
    return [(artist, title) for artist, title in get_radiobox_tracks(
        WBRU_SOURCE_URL, "WBRU"
    ) if not v256_non_music_fragment("wbru", artist, title)]



def get_indie_x_fm_tracks():
    return [(a, t) for a, t in get_radiobox_tracks(INDIE_X_FM_SOURCE_URL, "INDIE X FM")
            if a.strip().casefold() not in {"indie x fm", "postcards from the underground"}]


def get_pinguin_radio_tracks():
    import re
    blocked = {"hatebreed", "insomnium", "forbidden", "hatesphere", "darkest hour", "tony iommi", "prong", "xentrix", "cirith ungol", "iron savior", "yngwie malmsteen", "beast in black", "seventh wonder", "mason hill", "broken by the scream", "bombus", "disfear", "wolf", "rattlesnakes"}
    return [(a, t) for a, t in get_radiobox_tracks(PINGUIN_RADIO_SOURCE_URL, "Pinguin Radio")
            if not re.match(r"^(?:pinguin|aardschok|pr graadmeter|musisum spotlight|\(c\) 2026)", a.strip(), re.I)
            and a.strip().casefold() not in blocked
            and not global_music_reject_reason(a, t)]


def get_radio_x_chilled_tracks():
    return get_radiobox_tracks(RADIO_X_CHILLED_SOURCE_URL, "Radio X Chilled")


# Radio X (hoofdstation): gerichte donkere/emotionele alternative rock.
# Geen algemene rock-/metalfeed: alleen deze artiesten mogen via deze
# tiende bron aan de wachtrij toegevoegd worden. Andere bronnen ongewijzigd.
RADIO_X_MAIN_ALLOWED_ARTISTS = frozenset({
    "muse", "nothing but thieves", "placebo", "editors", "interpol",
    "radiohead", "the cure", "wolf alice", "foals", "bloc party",
    "fontaines d.c.", "fontaines dc", "the national", "royal blood",
    "the killers", "the twilight sad", "manic street preachers",
    "snow patrol", "the cranberries", "the verve", "doves",
    "elbow", "the xx", "the smashing pumpkins", "the last dinner party",
    "suede", "white lies", "the horrors", "arcade fire",
    "biffy clyro", "the strokes", "queens of the stone age",
})


def get_radio_x_main_tracks():
    raw = get_radiobox_tracks(RADIO_X_MAIN_SOURCE_URL, "Radio X")
    selected = []
    for artist, title in raw:
        if normalize_match(artist) not in RADIO_X_MAIN_ALLOWED_ARTISTS:
            continue
        if (is_confirmed_german_vocal(artist, title)
                or v119_is_german_title(title)
                or v143_unwanted_title(title)
                or v150_is_unwanted_language(artist, title)):
            continue
        selected.append((artist, title))
    print(f"🎸 Radio X: {len(selected)}/{len(raw)} passende alternative nummers geselecteerd.")
    return selected


def get_indie_select_tracks():
    raw = get_radiobox_tracks(INDIE_SELECT_SOURCE_URL, "Indie Select")
    clean = []
    for artist, title in raw:
        if indie_select_blocks_german(artist, title):
            print(f"⏭️ Indie Select: Duitstalig nummer geblokkeerd: {artist} — {title}")
            continue
        clean.append((artist, title))
    return clean


def get_laut_fm_post_rock_tracks():
    """Official laut.fm public history; fail safely on network/schema errors."""
    url = "https://api.laut.fm/station/post-rock/last_songs"
    try:
        response = requests.get(url, timeout=(5, 12), headers={"Accept": "application/json"})
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            return []
        rows = []
        for entry in payload:
            if not isinstance(entry, dict):
                continue
            artist = entry.get("artist")
            if isinstance(artist, dict):
                artist = artist.get("name")
            title = entry.get("title")
            if not isinstance(artist, str) or not isinstance(title, str):
                continue
            artist, title = artist.strip(), title.strip()
            if not artist or not title or len(artist) > 150 or len(title) > 300:
                continue
            rows.append((str(entry.get("started_at") or ""), artist, title))
        if rows and all(row[0] for row in rows):
            rows.sort(key=lambda row: row[0], reverse=True)
        return [(artist, title) for _, artist, title in rows]
    except (requests.RequestException, ValueError) as error:
        print(f"⚠️ laut.fm Post Rock: API niet beschikbaar ({type(error).__name__}); vorige stand behouden.")
        return []

def get_laut_fm_diiv_tracks():
    """Official laut.fm public history; fail safely on network/schema errors."""
    url = "https://api.laut.fm/station/diiv-radio/last_songs"
    try:
        response = requests.get(url, timeout=(5, 12), headers={"Accept": "application/json"})
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            return []
        rows = []
        for entry in payload:
            if not isinstance(entry, dict):
                continue
            artist = entry.get("artist")
            if isinstance(artist, dict):
                artist = artist.get("name")
            title = entry.get("title")
            if not isinstance(artist, str) or not isinstance(title, str):
                continue
            artist, title = artist.strip(), title.strip()
            if not artist or not title or len(artist) > 150 or len(title) > 300:
                continue
            rows.append((str(entry.get("started_at") or ""), artist, title))
        if rows and all(row[0] for row in rows):
            rows.sort(key=lambda row: row[0], reverse=True)
        return [(artist, title) for _, artist, title in rows]
    except (requests.RequestException, ValueError) as error:
        print(f"⚠️ laut.fm DIIV Radio: API niet beschikbaar ({type(error).__name__}); vorige stand behouden.")
        return []

def get_laut_fm_station_tracks(slug, name):
    """Official laut.fm public history; fail safely on network/schema errors."""
    url = f"https://api.laut.fm/station/{slug}/last_songs"
    try:
        response = requests.get(url, timeout=(5, 12), headers={"Accept": "application/json"})
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            return []
        rows = []
        for entry in payload:
            if not isinstance(entry, dict):
                continue
            artist = entry.get("artist")
            if isinstance(artist, dict):
                artist = artist.get("name")
            title = entry.get("title")
            if not isinstance(artist, str) or not isinstance(title, str):
                continue
            artist, title = artist.strip(), title.strip()
            if not artist or not title or len(artist) > 150 or len(title) > 300:
                continue
            rows.append((str(entry.get("started_at") or ""), artist, title))
        if rows and all(row[0] for row in rows):
            rows.sort(key=lambda row: row[0], reverse=True)
        return [(artist, title) for _, artist, title in rows]
    except (requests.RequestException, ValueError) as error:
        print(f"⚠️ {name}: API niet beschikbaar ({type(error).__name__}); vorige stand behouden.")
        return []


def get_championship_vinyl_tracks():
    return get_radiobox_tracks(CHAMPIONSHIP_VINYL_SOURCE_URL, "Championship Vinyl")


def v190_is_language_exempt_artist(artist):
    """Geautoriseerde taaluitzonderingen, ongeacht gezongen taal of titel.

    Alleen de exacte hoofdartiest (optioneel met gastartiesten), niet
    substringmatches of een willekeurige gast op een ander nummer.
    Dit omzeilt NOOIT Spotify-deduplicatie, quota of ongewenste DJ's.
    """
    import unicodedata
    main_artist = re.split(
        r"\s+(?:feat\.?|ft\.?|featuring|with)\s+|\s*(?:&|,|/)\s*",
        str(artist or ""), maxsplit=1, flags=re.I,
    )[0]
    normalized = unicodedata.normalize("NFKD", main_artist.casefold())
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = " ".join(re.sub(r"[^a-z0-9]+", " ", normalized).split())
    return normalized in {"sigur ros", "olafur arnalds", "cocteau twins"}


def v191_is_german_vocal_risk(artist, title):
    """Bevestigde Duitse zang of sterke Duitse titelsignalen.

    RadioBox bevat geen betrouwbare metadata over daadwerkelijk gezongen taal.
    Een Duitse titel is daarom een conservatief signaal (geen absoluut bewijs).
    Ook favoriete artiesten krijgen GEEN vrijstelling voor Duitse zang.
    """
    import unicodedata
    if is_confirmed_german_vocal(artist, title) or v119_is_german_title(title):
        return True
    normalized = unicodedata.normalize("NFKD", str(title or "").casefold())
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = " ".join(re.sub(r"[^a-z0-9]+", " ", normalized.replace("ß", "ss")).split())
    german_phrases = (
        r"\b(?:ich|du|wir)\s+(?:liebe|vermisse|brauche|suche|habe|hab|bin|bist|mochte|will|kann|weiss|traume|denke|fuhle)\b",
        r"\b(?:mein|meine|dein|deine)\s+(?:herz|leben|liebe|seele|welt|traum|augen)\b",
        r"\b(?:ohne|gegen|fur|fuer)\s+(?:dich|mich|uns|euch)\b",
        r"\b(?:nicht|kein|keine)\s+(?:mehr|allein|vergessen|zuruck|hier|da)\b",
    )
    return any(re.search(pattern, normalized) for pattern in german_phrases)


def dark_edge_track_allowed(artist, title):
    # v220: ook Dark Edge weigert Duitse zang/sterke Duitse titelsignalen.
    # De 35 keuzes en 7 artiesten gelden wereldwijd via music_policy.
    return (not v191_is_german_vocal_risk(artist, title)
            and dark_edge_reject_reason(artist, title) is None)


def get_dark_edge_tracks():
    # Nieuwe alternatieve artiesten mogen binnen: geen gesloten artiestenlijst.
    # Alleen expliciet ongewenste artiesten en herkenbare Roemeense titels weren.
    # Andere radiozenders en Duyster blijven onaangeroerd.
    # Geen extra Spotify-/AI-API-calls.
    # De zenderjingle blijft ook uit de RadioBox-resultaten.
    raw = get_radiobox_tracks(
        DARK_EDGE_SOURCE_URL,
        "Dark Edge Radio",
        {"dark edge radio - soft alternative/indie music"},
    )
    approved = [(artist, title) for artist, title in raw
                if dark_edge_track_allowed(artist, title)]
    print(f"🌱 Dark Edge: {len(approved)}/{len(raw)} na gerichte bronuitsluitingen "
          f"(onbekende artiesten mogen mee in de FIFO).")
    return approved


def get_dreampop_radio_tracks():
    return get_radiobox_tracks(
        DREAMPOP_SOURCE_URL,
        "Dreampop Radio",
    )


def get_radio_indie_alternative_tracks():
    # Exacte zenderjingles blokkeren vóór de Spotify-matcher en wachtrij.
    return get_radiobox_tracks(
        RADIO_INDIE_ALTERNATIVE_SOURCE_URL,
        "Radio Indie Alternative",
        {
            "alternative radio - jingle1",
            "alternative radio - jingle2",
        },
    )


# v128: enkel expliciete DKFM EDGE-station announcements blokkeren.
def get_dkfm_edge_tracks():
    raw = get_radiobox_tracks(
        DKFM_EDGE_SOURCE_URL,
        "DKFM Edge",
        {"dkfm edge"},
    )
    clean = []
    removed = 0
    for artist, title in raw:
        # Het station schrijft jingles als "DKFM EDGE" of
        # "DKFM EDGE - Tested Daily" / "DKFM EDGE - Fully Stocked".
        # Filter uitsluitend deze zenderidentiteit, niet muziekgenres.
        if re.match(r"^dkfm\s+edge(?:\b|\s*[-:])", str(artist).strip(), re.I):
            removed += 1
            continue
        clean.append((artist, title))
    if removed:
        print(f"⏭️ DKFM Edge: {removed} stationjingle(s) genegeerd.")
    return clean

# v130: DKFM Shoegaze Radio als elfde bron. Alleen expliciete station-IDs.
def get_dkfm_shoegaze_tracks():
    raw = get_radiobox_tracks(
        DKFM_SHOEGAZE_SOURCE_URL,
        "DKFM Shoegaze Radio",
        {"id/psa - id/psa", "dkfm shoegaze radio"},
    )
    clean = []
    removed = 0
    for artist, title in raw:
        artist_clean = str(artist).strip().casefold()
        title_clean = str(title).strip().casefold()
        if (artist_clean in ("id/psa", "dkfm", "dkfm shoegaze radio")
                or (artist_clean == "id" and title_clean == "psa")):
            removed += 1
            continue
        clean.append((artist, title))
    if removed:
        print(f"⏭️ DKFM Shoegaze Radio: {removed} stationjingle(s) genegeerd.")
    return clean

# v137: DKFM Classic als twaalfde bron; alleen station-identificaties weren.
def get_dkfm_classic_tracks():
    raw = get_radiobox_tracks(
        DKFM_CLASSIC_SOURCE_URL,
        "DKFM Classic",
        {"dkfm classic"},
    )
    clean = []
    removed = 0
    for artist, title in raw:
        a = str(artist).strip()
        t = str(title).strip()
        if (a.casefold() == "dkfm" and
                re.match(r"^dkfm\s+classic\s+ident(?:\b|\s*[-:#])", t, re.I)) or (
                a.casefold() == "dkfm classic" and
                re.match(r"^(?:ident|station\s+id)(?:\b|\s*[-:#])", t, re.I)):
            removed += 1
            continue
        clean.append((artist, title))
    if removed:
        print(f"⏭️ DKFM Classic: {removed} stationjingle(s) genegeerd.")
    return clean

# v119: Duitse numMERTITELS, niet Duitse artiesten, blokkeren.
# Herkenning gebeurt op TITEL, niet op artiestennaam of radioland.
# Bij twijfel nooit een Engelse titel blokkeren wegens de nationaliteit.
V119_GERMAN_TITLES = frozenset({
    "weil das morgen noch so ist", "ich muss gar nix", "ich muß gar nix",
    "ein song reicht", "die bomben meiner stadt",
    "zum laichen und sterben ziehen die lachse den fluss hinauf",
    "die schonheit der chance", "die schönheit der chance",
    "nicht atmen", "der elektrische reiter", "dialog mit dem tolpel",
    "wie kann es sein", "ich tauche auf", "neuer morgen",
    "wir waren jung und wir brauchten das geld",
    "wahre arbeit wahrer lohn", "bis ans ende der welt",
    "mama schickt mich", "begrab mein herz",
    "die transsylvanische verwandte ist da", "auch ein guter sommer",
    "jonny du lump", "lied vom ende des kapitalismus",
    "frohe weihnachten armut", "die nacht war kurz ich stehe fruh auf",
    "wohnen auf inseln", "die leute und ich",
    "die große sporadische", "das ende der beschwerde",
    "keine bewegung", "die toten auf dem rücksitz",
    # Extra bevestigde Duitse titels uit Indie Select (7-dagenlijst 11-11-2026).
    # Schrijfwijzen zonder umlaut worden ook door de expliciete opnamecheck opgepakt.
    "17 worte", "eigenes berlin", "wettentspannen", "nur mit dir",
    "eisbar", "eisbär", "im licht",
})


def v119_title_normalize(value):
    import re
    import unicodedata
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = text.replace("ß", "ss")
    # Live/remix-aanduidingen mogen Duitse basistitels niet verbergen.
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"[^\wäöü]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


# v140: Roemeense TITELS blokkeren zonder Roemeense artiesten categorisch te weren.
# Titelherkenning kan de gezongen taal niet altijd vaststellen.
def v140_is_romanian_title(title):
    import re
    import unicodedata
    value = unicodedata.normalize("NFKD", str(title or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.replace("ș", "s").replace("ş", "s").replace("ț", "t").replace("ţ", "t")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    value = " ".join(value.split())
    if not value:
        return False
    confirmed = {
        "pastreaza mi calmul",  # EYEDROPS
        "luna si noi",         # Vita de Vie / Blue Noise
        "cine iubeste si lasa",# Urma
    }
    if value in confirmed:
        return True
    # Duidelijke grammaticale combinaties; vermijd losse woorden zoals 'in', 'la', 'de'.
    phrases = (
        r"\b(?:pastreaza|iubeste|iubesti|vorbeste|asculta|aminteste|spune|spui)\s+(?:mi|ma|te|ne|si|ce|tot|adevarul|calmul|cine)\b",
        r"\b(?:nu|sa)\s+(?:ma|te|ne|spui|uiti|pleci|iubesti|stii|uita|uitați)\b",
        r"\b(?:inima|sufletul|dragostea|dorul|iubirea|viata|ochii|noaptea)\s+(?:mea|ta|noastra|mei|tai)\b",
        r"\b(?:cine|unde|cand|când|de ce)\s+(?:iubeste|esti|suntem|pleci|spui|vine|ramane)\b",
        r"\b(?:fara|pana|langa)\s+(?:tine|mine|noi|iubire|sfarsit)\b",
    )
    return any(re.search(pattern, value) for pattern in phrases)


# v143: extra, conservatieve herkenning van Roemeense en Duitse titels.
# De taal van de zang is niet betrouwbaar uit metadata af te leiden.
def v143_unwanted_title(title):
    import re
    import unicodedata
    raw = unicodedata.normalize("NFKD", str(title or "").casefold())
    plain = "".join(c for c in raw if not unicodedata.combining(c))
    plain = plain.replace("ș", "s").replace("ş", "s").replace("ț", "t").replace("ţ", "t").replace("ß", "ss")
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())
    # Vastgestelde Roemeenstalige tracks; accepteer ook versielabels.
    romanian_titles = (
        "cea mai buna zi", "vantul", "pastreaza mi calmul",
        "luna si noi", "cine iubeste si lasa",
    )
    if any(text == base or text.startswith(base + " ") for base in romanian_titles):
        return True
    # Meerwoordige grammatica is onderscheidender dan losse woorden.
    romanian = (
        r"\b(?:cea|cel)\s+mai\s+(?:buna|bun|frumoasa|frumos|mare|mic|trista|trist)\b",
        r"\b(?:ochii|inima|viata|sufletul|iubirea|noaptea|dragostea|ziua|lumea)\s+(?:mea|ta|noastra|lui|ei)\b",
        r"\b(?:nu|sa)\s+(?:mai|stiu|vreau|pot|plec|uit|spun|merg|cred|te|ma)\b",
        r"\b(?:mi|ti)\s+(?:e|ai|este|dor|place)\b",
        r"\b(?:fara|langa|pana)\s+(?:tine|mine|noi|sfarsit|iubire)\b",
        r"\b(?:te|ma)\s+(?:iubesc|astept|caut|intorc|doare)\b",
    )
    german = (
        r"\b(?:ich|wir|du)\s+(?:vermiss|vermisse|vermissen|traume|traeume|träume|denke|denken|fuhle|fuehle|fühle|weiss|weisst|weißt|bleib|bleiben)\b",
        r"\b(?:du|wir)\s+(?:bist|seid|sind|bleibst|bleiben)\s+(?:mein|meine|hier|allein|zusammen)\b",
        r"\b(?:ohne|fur|fuer|für)\s+(?:dich|mich|uns|euch)\b",
        r"\b(?:es|das)\s+(?:tut|wird|ist)\s+(?:mir|dir|nicht|gut|weh)\b",
        r"\b(?:komm|bleib|geh)\s+(?:zuruck|zurueck|zurück|mit|nach|nicht)\b",
    )
    return (v119_is_german_title(title) or v140_is_romanian_title(title)
            or any(re.search(p, text) for p in romanian + german))


# v148: bevestigde Roemeenstalige opname, geen algemene artiestenblokkade.
def v148_block_confirmed_romanian(artist, title):
    import re
    import unicodedata
    def clean(text):
        text = unicodedata.normalize('NFKD', str(text or '').casefold())
        text = ''.join(ch for ch in text if not unicodedata.combining(ch))
        return ' '.join(re.sub(r'[^a-z0-9]+', ' ', text).split())
    a, t = clean(artist), clean(title)
    # Titel met of zonder haakjes en met gangbare versiesuffixen.
    return a == 'omul cu sobolani' and (t == 'dez orientat' or
           t.startswith('dez orientat ') or t == 'dezorientat' or
           t.startswith('dezorientat '))


# v150: taalfilter en duurzame Spotify-quota-bescherming.
# Alleen sterke titelsignalen en BEVESTIGDE opnames. Geen nationaliteitsblokkade.
def v150_is_unwanted_language(artist, title):
    import re, unicodedata
    raw = str(title or '')
    # CJK-script wordt al in de bestaande aparte bron-/titelcheck afgehandeld.
    # NFKD herkent ook Roemeens zonder accent in radio-metadata.
    def norm(x):
        x = unicodedata.normalize('NFKD', str(x or '').casefold())
        x = ''.join(c for c in x if not unicodedata.combining(c))
        return ' '.join(re.sub(r'[^a-z0-9]+', ' ', x).split())
    a, t = norm(artist), norm(title)
    if not t:
        return False
    # Dit zijn bevestigde ongewenste zang/titels; geen algemene artiestblokkade.
    known = {
        ('alternosfera', 'ploile nu vin'),
        ('omul cu sobolani', 'dez orientat'),
        ('omul cu sobolani', 'dezorientat'),
        ('suie paparude', 'cea mai buna zi'),
        ('jurjak', 'vantul'),
        ('eyedrops', 'pastreaza mi calmul'),
        # Grimus - Privește-mă: bevestigd Roemeenstalige opname (ook ASCII).
        ('grimus', 'priveste ma'),
    }
    if any(a == ar and (t == ti or t.startswith(ti + ' ')) for ar, ti in known):
        return True
    # Roemeense korte zinnen, inclusief 'Ploile nu vin'. Niet enkel 'nu', 'de' of 'la'.
    romanian = (
        r'\b(?:ploile|ploaia|zilele|noptile|visele|ochii)\s+(?:nu|vin|mele|mei|tai|tale)\b',
        r'\b(?:nu|sa)\s+(?:mai|vin|vine|vreau|vrei|stiu|stii|pot|poti|plec|pleci|uita|uiti|fie|spui|suntem)\b',
        r'\b(?:te|ma|ne)\s+(?:iubesc|iubesti|astept|auzi|uiti)\b',
        r'\b(?:fara|langa|pana)\s+(?:tine|mine|noi|iubire|sfarsit)\b',
        r'\b(?:inima|sufletul|viata|iubirea|dragostea)\s+(?:mea|ta|noastra)\b',
        r'\b(?:unde|cand|cine|cum)\s+(?:esti|suntem|pleci|ramane|vine|stii)\b',
        r'\b(?:cea|cel)\s+mai\s+(?:buna|bun|frumoasa|frumos)\b',
        # Bevestigd Roemeense aanspreekvorm; accenten/streepje genormaliseerd.
        r'\bpriveste\s+ma\b',
    )
    german = (
        r'\b(?:ich|du|wir)\s+(?:liebe|vermisse|brauche|suche|habe|hab|bin|bist|mochte|will|kann|weiss)\b',
        r'\b(?:mein|meine|dein|deine)\s+(?:herz|leben|liebe|seele|welt|traum|augen)\b',
        r'\b(?:ohne|gegen)\s+(?:dich|mich|uns|euch)\b',
        r'\b(?:fur|fuer)\s+(?:immer|dich|mich|uns)\b',
    )
    return any(re.search(pattern, t) for pattern in romanian + german)


def v140_is_unwanted_language_title(title, artist=""):
    if v191_is_german_vocal_risk(artist, title):
        return True
    if v190_is_language_exempt_artist(artist):
        return False
    return v150_is_unwanted_language(artist, title) or (v148_block_confirmed_romanian(artist, title) or (v143_unwanted_title(title)))


def v119_is_german_title(title):
    import re
    text = v119_title_normalize(title)
    if not text:
        return False
    if text in V119_GERMAN_TITLES:
        return True
    # Gecontroleerde basistitels met live/remix/toevoegingen.
    if any(text.startswith(base + " ") for base in V119_GERMAN_TITLES if len(base) >= 13):
        return True
    # Duitse zinsdelen die voldoende onderscheidend zijn.
    patterns = (
        r"\bweil\s+(?:das|ich|du|wir|sie)\b",
        r"\b(?:ich|wir|du)\s+(?:bin|habe|hab|will|muss|musst|waren|brauchen|brauchten|tauche|liebe)\b",
        r"\b(?:nicht|kein|keine|keinen)\s+(?:atmen|mehr|bewegung|zeit|angst|liebe)\b",
        r"\b(?:wie|was|wer|warum)\s+(?:kann|ist|soll|sind|wird|geht|macht)\b",
        r"\b(?:zum|zur)\s+(?:laichen|sterben|welt|sonne|hölle|hoelle)\b",
        r"\b(?:meiner|meinem|meinen|deiner|deinem|deinen)\s+\w+\b",
        r"\b(?:der|die|das)\s+(?:elektrische|schonheit|schönheit|bomben|toten|ende|transsylvanische|große|grosse)\b",
    )
    if any(re.search(pattern, text) for pattern in patterns):
        return True
    # v139: extra herkenning van duidelijk Duitse TITELTAAL, niet
    # de nationaliteit van een artiest. Ambigue woorden op zichzelf
    # (bijv. nacht, in, die, das, love) zijn onvoldoende.
    v139_clear_german_phrases = (
        r"\b(?:ich|du|wir|ihr)\s+(?:liebe|hasse|suche|brauche|vermisse|vergesse|finde|sehe|hoere|höre|gehe|bleibe|komme|sind|bist|seid|moechte|möchte)\b",
        r"\b(?:du|ihr|wir)\s+(?:hast|habt|haben|kannst|koennt|könnt|koennen|können|wollt|wollen|werdet)\b",
        r"\b(?:ich|du|wir)\s+(?:will|werde|werd|kann|konnte|moechte|möchte|darf|darfst|soll|sollte)\b",
        r"\b(?:mein|meine|meinen|meinem|meiner|dein|deine|deinen|deinem|deiner)\s+(?:herz|leben|liebe|welt|traum|träume|traeume|augen|freund|freunde|seele|gedanken|zeit)\b",
        r"\b(?:ohne|gegen|wegen|zwischen)\s+(?:dich|mich|uns|euch|meine|deine)\b",
        r"\b(?:nicht|niemals)\s+(?:allein|mehr|vergessen|zurueck|zurück|hier|da|wieder)\b",
        r"\b(?:zerschmettert|zerbrochen|verloren|vergessen|sehnsucht|einsamkeit|unendlichkeit|herzschmerz|liebeslied|traurigkeit)\b",
        r"\b(?:stuecke|stücke)\b",
    )
    return any(re.search(pattern, text) for pattern in v139_clear_german_phrases)

# v102: Duitse ZANG uitsluiten, niet Duitse titels of artiesten.
# Alleen gecontroleerde opnames. Geen automatische taalherkenning op metadata.
GERMAN_VOCAL_RADIO_TRACKS = frozenset({
    # Keimzeit - Kling Klang (1993): confirmed German vocals (Dreampop Radio).
    ("keimzeit", "kling klang"),
    ("thees uhlmann", "zum laichen und sterben ziehen die lachse den fluss hinauf"),
    ("thees uhlmann", "zum laichen und sterben ziehen die lachse den fluss hinauf live gf36"),

    ("tomte", "die schönheit der chance"),
    ("tomte", "die schonheit der chance"),
    # Aanvullingen uit de aangeleverde Indie Select-afspeellijsten.
    # Alleen deze opnames, nooit alle muziek van een Duitse artiest blokkeren.
    ("thees uhlmann", "17 worte"),
    ("gloria", "eigenes berlin"),
    ("peter licht", "wettentspannen"),
    ("nouvelle vague", "eisbar"),
    ("nouvelle vague", "eisbär"),
    ("1. futurologischer congress", "nur mit dir"),
    ("public service broadcasting", "im licht"),
})
GERMAN_VOCAL_SPOTIFY_IDS = frozenset({
    "1j10uvA0XYl6TNNyY7XqGm",  # Door gebruiker bevestigde Duitse zang.
})


def is_confirmed_german_vocal(artist, title):
    # Voor bevestigde Duitse zang geldt NOOIT een artiestuitzondering.
    return (" ".join(str(artist).casefold().split()),
            " ".join(str(title).casefold().split())) in GERMAN_VOCAL_RADIO_TRACKS


def is_blocked_german_spotify_uri(uri):
    return str(uri or "").rsplit(":", 1)[-1] in GERMAN_VOCAL_SPOTIFY_IDS


# v106: fail-closed taalcontrole voor nieuwe radio-items.
# Onbekende taal = wachten op beslissing; geen gok op basis van artiest of titel.
def v106_language_decision(artist, title):
    import csv
    from pathlib import Path

    if v191_is_german_vocal_risk(artist, title):
        return "block"
    if v190_is_language_exempt_artist(artist):
        return "allow"

    key = (" ".join(str(artist).casefold().split()),
           " ".join(str(title).casefold().split()))
    decisions_path = Path("vuurland_taalbeslissingen.csv")
    pending_path = Path("vuurland_taalcontrole_nieuw.csv")

    if is_confirmed_german_vocal(artist, title):
        return "block"

    if decisions_path.exists():
        with decisions_path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                row_key = (" ".join(str(row.get("artist", "")).casefold().split()),
                           " ".join(str(row.get("title", "")).casefold().split()))
                if row_key != key:
                    continue
                status = str(row.get("beslissing", "")).strip().casefold()
                if status in ("toestaan", "allow", "ok"):
                    return "allow"
                if status in ("blokkeren", "block", "duits"):
                    return "block"
                return "review"

    existing = set()
    if pending_path.exists():
        with pending_path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                existing.add((" ".join(str(row.get("artist", "")).casefold().split()),
                              " ".join(str(row.get("title", "")).casefold().split())))
    if key not in existing:
        with pending_path.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            if pending_path.stat().st_size == 0:
                writer.writerow(["artist", "title"])
            writer.writerow([artist, title])
    return "review"


# v113: gecontroleerde niet-Duitse artiesten (exacte naam, geen fuzzy match).
# Alleen de expliciet genoemde acts: niet op woorddelen of muziekstijl gokken.
# Een bestaande MusicBrainz-blokkering krijgt altijd voorrang.
V113_VERIFIED_NON_GERMAN_ARTISTS = {
    'arctic monkeys': 'GB',
    'beady eye': 'GB',
    'biffy clyro': 'GB',
    'blink-182': 'US',
    'blonde redhead': 'US',
    'bombay bicycle club': 'GB',
    'brian eno': 'GB',
    'david bowie': 'GB',
    'david gray': 'GB',
    "dma's": 'AU',
    'elliott smith': 'US',
    'gorillaz': 'GB',
    "guns n' roses": 'US',
    'hozier': 'IE',
    'inhaler': 'IE',
    'jamie t': 'GB',
    'lisa gerrard': 'AU',
    'lorde': 'NZ',
    'maximo park': 'GB',
    'metallica': 'US',
    'mumford & sons': 'GB',
    'nick cave & the bad seeds': 'AU',
    'noel gallagher': 'GB',
    'paolo nutini': 'GB',
    'paramore': 'US',
    'peter bjorn and john': 'SE',
    'pj harvey': 'GB',
    'r.e.m.': 'US',
    'red hot chili peppers': 'US',
    'richard ashcroft': 'GB',
    'sam fender': 'GB',
    'slowdive': 'GB',
    'suede': 'GB',
    'the beatles': 'GB',
    'the church': 'AU',
    'the coral': 'GB',
    'the cranberries': 'IE',
    'the cure': 'GB',
    'the flaming lips': 'US',
    'the horrors': 'GB',
    'the jam': 'GB',
    'the lathums': 'GB',
    'the maccabees': 'GB',
    'the rolling stones': 'GB',
    'the temper trap': 'AU',
    'the verve': 'GB',
}


# v108: artiesten uit Duitsland blokkeren via MusicBrainz.
# Dit filtert op artiest-land, NIET op zangtaal. Ook Engelse zang en
# instrumentale tracks van Duitse artiesten worden dus geblokkeerd.
# Eén MusicBrainz-opzoeking per >=60 seconden, cache in bestaande Spotify-state.
def v108_artist_country_decision(artist, cache):
    import urllib.parse
    import time
    import requests
    import unicodedata

    def norm(value):
        value = unicodedata.normalize("NFKD", str(value).casefold())
        return " ".join("".join(c for c in value if not unicodedata.combining(c)).split())

    artist_name = str(artist).strip()
    key = norm(artist_name)
    if not key:
        return "unknown"

    state = cache.setdefault("__v108_musicbrainz_artists", {})
    now = time.time()
    saved = state.get(key)
    # v118: onbekende artiestenherkomst is GEEN toestemming.
    # Bevestigde Duitse band; normalisatie maakt Groß/Gross schrijfvarianten gelijk
    # waar de umlaut verschilt. Ook vóór de MusicBrainz-cooldown blokkeren.
    if key in {"großstadtgefluster", "grossstadtgefluster", "grossstadtgefluester",
               "großstadtgefluester"}:
        return "block"
    # v113: een bestaande Duitse artiestenblokkering nooit omzeilen.
    if isinstance(saved, dict) and saved.get("decision") == "block":
        return "block"
    # v113: deze exact geïdentificeerde niet-Duitse acts hoeven niet op een
    # MusicBrainz-storing te wachten. Spotify-match/versie/duplicates blijven
    # volledig door de bestaande controles gaan.
    if key in V113_VERIFIED_NON_GERMAN_ARTISTS:
        return "allow"
    if isinstance(saved, dict) and float(saved.get("until", 0) or 0) > now:
        return saved.get("decision", "unknown")

    # v118: tijdens MusicBrainz-cooldown geen nieuwe MusicBrainz HTTP-call.
    # 'unknown' wordt door de aanroeper veilig in de wachtrij gehouden.
    next_at = float(cache.get("__v108_musicbrainz_next_lookup_at", 0) or 0)
    if now < next_at:
        return "unknown"

    # Bewaar de cooldown VÓÓR de HTTP-call; ook een fout telt als poging.
    cache["__v108_musicbrainz_next_lookup_at"] = now + 60
    save_cache(cache)
    try:
        # Een exact gequote artiestennaam voorkomt een zoekopdracht op losse woorden.
        quoted = artist_name.replace("\\", " ").replace('"', " ")
        query = 'artist:"' + quoted + '"'
        response = requests.get(
            "https://musicbrainz.org/ws/2/artist/",
            params={"query": query, "fmt": "json", "limit": 10},
            headers={"User-Agent": "VuurlandSpotifySync/108 (https://github.com/Mylan2005/vuurland-spotify)",
                     "Accept": "application/json"},
            timeout=(4, 15),  # connect 4 s; trage MusicBrainz-read tot 15 s
        )
        response.raise_for_status()
        results = response.json().get("artists", [])
    except (requests.RequestException, ValueError) as exc:
        # v117: adaptieve MusicBrainz-cooldown; respecteer HTTP 429/503
        # en Retry-After, zonder onbekende artiesten uit Spotify te houden.
        # Bij onzekere herkomst is Duitse afkomst niet gegarandeerd uitgesloten.
        # v112: adaptieve MusicBrainz-cooldown
        response_error = getattr(exc, "response", None)
        status = getattr(response_error, "status_code", None)
        delay = 300 if status in (429, 503) else 60
        if status in (429, 503) and response_error is not None:
            retry_after = response_error.headers.get("Retry-After", "")
            try:
                delay = max(delay, min(86400, int(float(retry_after))))
            except (TypeError, ValueError):
                pass
        print(f"⚠️ MusicBrainz tijdelijk onbereikbaar voor {artist_name}: "
              f"{type(exc).__name__} (HTTP {status or 'onbekend'}); "
              f"volgende poging na minstens {delay} seconden.")
        retry_at = time.time() + delay
        cache["__v108_musicbrainz_next_lookup_at"] = retry_at
        # v117: HTTP 429 blijft volledig gerespecteerd: niet opnieuw
        # MusicBrainz raadplegen vóór retry_at. De radioqueue gaat WEL door.
        # Ook bij 503/netwerkfouten geldt dit. Bekende DE-blokkades blijven.
        if status != 429:
            cache["__v115_musicbrainz_outage_until"] = retry_at
        print("⏳ v118: MusicBrainz-cooldown actief; onbekende artiesten "
              "blijven veilig in de wachtrij en gaan NIET naar Spotify.")
        save_cache(cache)
        return "unknown"

    matches = [r for r in results if norm(r.get("name", "")) == key
               and int(r.get("score", 0) or 0) >= 95]
    countries = {str(r.get("country", "")).upper() for r in matches if r.get("country")}
    # Alleen DE blokkeren als de naam eenduidig is: bij meerdere landen
    # is een artiestennaam onvoldoende om de juiste act te identificeren.
    if countries == {"DE"}:
        decision = "block"
    elif countries and "DE" not in countries:
        decision = "allow"
    else:
        decision = "unknown"

    # Onbekende/ambigue artiesten korter cachen; later opnieuw beoordelen.
    ttl = 7 * 86400 if decision == "unknown" else 90 * 86400
    state[key] = {"decision": decision, "until": now + ttl,
                  "countries": sorted(countries)}
    save_cache(cache)
    return decision



# Duitse zang kan niet volledig uit enkel de songtitel bepaald worden.
# Blokkeer specifiek herkende Duits(talig)e Indie Select-nummers en
# grammaticaal herkenbare Duitse titels. Engelse songs van Duitse bands blijven.
INDIE_SELECT_GERMAN_TRACKS = frozenset({
    ("viktoriapark", "frohe weihnachten armut"),
    ("viktoriapark", "auch ein guter sommer"),
    ("viktoriapark", "wir waren jung und wir brauchten das geld"),
    ("peter licht", "die transsylvanische verwandte ist da"),
    ("thees uhlmann", "die nacht war kurz ich stehe fruh auf"),
    ("thees uhlmann", "die toten auf dem rucksitz"),
    ("die wilde jagd", "der elektrische reiter"),
    ("die zimmermanner", "die grosse sporadische"),
    ("freizeit98", "wohnen auf inseln"),
    ("betterov", "die leute und ich"),
    ("grossstadtgefluster", "weil das morgen noch so ist"),
    ("grossstadtgefluster", "ich muss gar nix"),
    ("1 futurologischer congress", "neuer morgen"),
})


def indie_select_blocks_german(artist, title):
    if v191_is_german_vocal_risk(artist, title):
        return True
    if v190_is_language_exempt_artist(artist):
        return False
    import unicodedata

    def clean(value):
        value = unicodedata.normalize("NFKD", str(value or "").casefold())
        value = "".join(ch for ch in value if not unicodedata.combining(ch))
        return " ".join(re.sub(r"[^a-z0-9]+", " ", value.replace("ß", "ss")).split())

    a, t = clean(artist), clean(title)
    if (a, t) in INDIE_SELECT_GERMAN_TRACKS:
        return True
    return (is_confirmed_german_vocal(artist, title)
            or v119_is_german_title(title)
            or v143_unwanted_title(title)
            or v150_is_unwanted_language(artist, title))


# v110: bekende fout in artiestentag van Indie Select.
# Alleen exact "M8310" (niet andere M83-achtige artiestennamen).
def v110_correct_radio_artist(artist, source):
    if str(source).strip().casefold() == "indie_select" and str(artist).strip().casefold() in ("m831", "m8310"):
        return "M83"
    return artist


# =========================
# NUMMER ZOEKEN
# =========================

def _numbered_title_equivalent(value):
    """Veilige catalogusnummering: Untitled I / Untitled #1 / Untitled 1.

    Alleen de generieke genummerde compositietitels; geen vrije
    Romeins-naar-Arabisch-conversie van gewone songtitels.
    """
    raw = str(value or "").strip()
    match = re.fullmatch(
        r"(?i)(untitled|part|movement|track)\s+(?:#\s*|no\.?\s*)?([ivx]+|\d{1,2})",
        raw,
    )
    if not match:
        return raw
    word, ordinal = match.groups()
    values = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
              "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}
    numeric = int(ordinal) if ordinal.isdigit() else values.get(ordinal.upper())
    if numeric is None or not 1 <= numeric <= 10:
        return raw
    return f"{word} {numeric}"



# === v98: algemene metadata-equivalenties, nooit autorisatie op track-ID ===
def v98_credit_identity(value):
    """Exacte creditidentiteit met veilige parenthetische transliteratie.

    Een artiest kan bij Spotify een naam in een ander schrift gebruiken
    met de RadioBox-naam expliciet tussen haakjes. Geen fuzzy transliteratie.
    """
    raw = str(value or '').strip()
    import unicodedata
    raw = unicodedata.normalize('NFKD', raw.casefold().replace('&', ' and '))
    raw = ''.join(c for c in raw if not unicodedata.combining(c))
    return ''.join(c for c in raw if c.isalnum())


def v98_exact_collaboration(radio_credit, spotify_names):
    """Volledige meerdere artiesten, ongeacht volgorde, zonder ontbrekende gasten.

    Alleen actief als Spotify 2+ losse artist objects geeft. Splits geen
    gewone bandnamen naar willekeurige zelfstandige solo-opnames.
    """
    if len(spotify_names) < 2:
        return False
    radio = str(radio_credit or '').strip()
    # `A, B & C`, `A, B and C`, `A and B` en `A & B`.
    pieces = re.split(r'\s*,\s*|\s+(?:&|and)\s+', radio, flags=re.I)
    pieces = [p.strip().lstrip('& ').strip() for p in pieces if p.strip().lstrip('& ').strip()]
    expected = [v98_credit_identity(x) for x in pieces]
    actual = [v98_credit_identity(x) for x in spotify_names]
    if (len(expected) == len(actual) and len(set(expected)) == len(expected)
            and sorted(expected) == sorted(actual)):
        return True
    # Bandnamen kunnen zelf `&` bevatten: `Iron & Wine and Calexico`.
    # Test daarom ook exacte volledige Spotify-namen, in elke volgorde,
    # zonder die bandnaam ooit tot `Iron` en `Wine` te reduceren.
    if 2 <= len(spotify_names) <= 4:
        import itertools
        wanted = v98_credit_identity(radio_credit)
        for permutation in itertools.permutations(spotify_names):
            for separator in (' and ', ' & ', ', ', ', '):
                if v98_credit_identity(separator.join(permutation)) == wanted:
                    return True
    return False


def v98_parenthetical_artist_alias(radio_artist, spotify_artist):
    """Alleen letterlijk vermelde volledige naam in Spotify-haakjes."""
    radio_key = v98_credit_identity(radio_artist)
    spotify_text = str(spotify_artist or '')
    return bool(radio_key and any(
        v98_credit_identity(part) == radio_key
        for part in re.findall(r'\(([^()]+)\)', spotify_text)
    ))


def v98_classical_movement_key(value):
    """Voorzichtig werk+deel, zonder uitvoerder uit radiometadata af te leiden."""
    s = str(value or '').casefold()
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    words = set(s.split())
    # Alleen specifieke bekende structuur: Four Seasons / Summer / movement I.
    # Geen naam-/ID-exceptie, wel volledige compositie- en bewegingstoets.
    seasons = ('four seasons' in s or '4 seasons' in s)
    summer = 'summer' in words
    movement = ('allegro non molto' in s or 'allegro non moto' in s)
    if seasons and summer and movement:
        return ('four seasons', 'summer', 'i', 'allegro non molto')
    return None


def v98_classical_composer_in_title(radio_composer, spotify_title):
    """Componist in werkmetadata, terwijl Spotify alleen uitvoerders crediteert.

    Vereis de volledige achternaam als afzonderlijk woord in de officiële
    titel. Dit geeft uitsluitend een artiestbewijs voor een al exact
    geïdentificeerd klassiek werk en deel, nooit voor een los nummer.
    """
    name = str(radio_composer or '').strip().casefold().split()
    if len(name) < 2 or len(name[-1]) < 5:
        return False
    return bool(re.search(r'(?<!\w)' + re.escape(name[-1]) + r'(?!\w)',
                          str(spotify_title or '').casefold()))


# === v80: conservatieve cataloguskennis (geen extra Spotify-requests) ===
def v80_unicode_search_text(value):
    """Veilige zoek-Schrijfwijze: behoud alle betekenisvolle woorden/cijfers."""
    import unicodedata
    text = str(value or '').translate(str.maketrans({
        'ʻ': "'", 'ʼ': "'", '’': "'", '‘': "'", '＇': "'",
        'æ': 'ae', 'Æ': 'Ae', 'œ': 'oe', 'Œ': 'Oe', 'ø': 'o', 'Ø': 'O', 'ß': 'ss',
        'ﬁ': 'fi', 'ﬂ': 'fl',
    }))
    text = unicodedata.normalize('NFKC', text)
    return ' '.join(text.split())


def v80_search_route(artist, title, variant, confirmed=None):
    """Herbruikbare zoekroute. Onzekerheid leidt NOOIT tot automatische match."""
    title = v80_unicode_search_text(title)
    artist = v80_unicode_search_text(artist)
    if confirmed and confirmed.get('title') and confirmed.get('artist'):
        # Alleen eerder gevalideerde artiest/titel; validatie blijft verplicht.
        return {'title': confirmed['title'], 'artist': confirmed['artist'], 'reason': 'confirmed_catalog_spellings'}
    # v89: afwijkende zoekroute bij gewone woorden in gemiste radiotitels.
    # De vorige strategie maakte van "Lullaby" bijvoorbeeld "L U L L A B Y".
    # Dit was geen officiële catalogustitel. Houd de normale woorden intact.
    if variant == 1 and artist.casefold().strip() == "pieta brown" and title.casefold().strip() == "lullaby":
        return {'title': title, 'artist': artist, 'reason': 'v89_preserve_title'}
    # v156: gewone enkelwoordtitels nooit automatisch in losse letters
    # omzetten. Dat schaadt de zoekranking; bekende catalogusuitzonderingen
    # (zoals Bon Iver - S P E Y S I D E) worden apart en expliciet behandeld.
    return {'title': title, 'artist': artist, 'reason': 'ordinary'}


def v80_record_confirmed(cache, artist, title, spotify_artist, spotify_title, uri):
    """Onthoud een veilige zoekhint alleen na gekozen match, zonder URI-autorisatie."""
    if not uri or not str(uri).startswith('spotify:track:'):
        return False
    key = _v47_key(artist, title)
    learned = cache.setdefault('__v80_confirmed_spellings', {})
    if not isinstance(learned, dict):
        return False
    # Vaste limiet tegen onbeperkte groei; geen ongecontroleerd model-leren.
    if key not in learned and len(learned) >= 2000:
        return False
    learned[key] = {'artist': str(spotify_artist)[:160], 'title': str(spotify_title)[:320]}
    return True


def v80_failure_reason(items, artist, title):
    """Verklarende diagnose; nooit zelfstandig beslissen dat iets matcht."""
    if not items:
        return 'no_results'
    if any(not x.get('is_playable', True) for x in items):
        return 'includes_unplayable_candidates'
    wanted = normalize_match(artist)
    names = [normalize_match(a.get('name', '')) for x in items for a in x.get('artists', [])]
    if wanted and wanted not in names:
        return 'artist_credit_or_search_ranking'
    return 'title_version_or_ambiguity'

# v101: bevestigde catalogus-ID's blijven locators: GET + dezelfde matcher,
# nooit blind toevoegen. Deze exacte bronregels verbruiken GEEN Spotify Search.
V101_VERIFIED_CATALOG_TRACKS = {
    ("adrian borland & the citizens", "brittle heaven"): "2on0xeyxeQfAPabhSsz4h9",  # Spotify confirms Adrian Borland + Citizens; matcher still validates
    ("dayflower", "heart shaped tambourines (sunday version)"): "6TsH1SCDgBSb5wCwT4EivY",  # v147: user supplied; still validate Spotify track
    ("hybris", "how can our love be blind"): "0tAO41U8SChmfAZaehIhuy",
    ("noah & the whale", "five years time"): "12je8giC2S9smUHJ81tpiL",
    ("the kooks", "naive (live for radio x)"): "7BHPGtpuuWWsvE7cCaMuEU",
    ("zbigniew preisner & lisa gerrard", "believe in yourself"): "13w23mzuktOwHzdKqtOYYV",
    ("hybris", "blood flow"): "31Rl9OwQxiRk2T66rqfJfJ",
    ("josefin öhrn & the liberation", "rushing through my mind (mang dynasty extended version)"): "2O5iXIhZbnusoU8au9gast",
    ("the flaming lips", "do you realise?"): "1GjpSlPPKzrCFD0n8Zjhp3",
    ("xymox", "imagination"): "6YVKkyrX3PkBcr5AaxrCWw",
    ("anna domino", "rhythm"): "3599axkmRnbvIAGOzV0uch",
    ("giovanni battista pergolesi", "stabat mater dolorosa"): "7LcypCVM2DeybABIv1Ydaa",
}

# Een door de gebruiker expliciet uitgesloten opname wordt niet gezocht,
# niet uit cache hersteld en niet aan de playlist toegevoegd.
V101_EXCLUDED_RADIO_TRACKS = {
    ('tones and i', 'dance monkey'),
    ("nick cave", "evil ('silver alert' remix feat. matt berninger)"),
    ("kelley polar", "entropy reigns (pearson and usher's second law dynamix)"),
    # v132: persoonlijk uitgesloten Spotify-track 3RnnKPZTVu639oOZ5Qry5y
    ('dj vadim', 'your revolution'),
    ('dj vadim & sarah jones', 'your revolution'),
    ('dj vadim feat. sarah jones', 'your revolution'),
    ('dj vadim featuring sarah jones', 'your revolution'),
    ('sarah jones', 'your revolution'),
    # v135: persoonlijk uitgesloten Spotify-track 72Q9SbemyeHRt8HuLzfCyC
    ('em', "it's not safe to turn off your computer"),
    ('silent strike', "it's not safe to turn off your computer"),
    ('silent strike & em', "it's not safe to turn off your computer"),
    ('silent strike feat. em', "it's not safe to turn off your computer"),
    ('silent strike featuring em', "it's not safe to turn off your computer"),
    ('silent strike, em', "it's not safe to turn off your computer"),

}

# Mobiele uitsluitingen via GitHub Issues; geen Spotify API-verzoek.
# Het JSON-bestand staat naast dit script en wordt bij een nieuwe run geladen.
V155_EXCLUDED_SPOTIFY_IDS = set()
try:
    with open(os.path.join(os.path.dirname(__file__), "vuurland_user_exclusions.json"), encoding="utf-8") as _v155_file:
        _v155_exclusions = json.load(_v155_file)
    V155_EXCLUDED_SPOTIFY_IDS.update(str(x) for x in _v155_exclusions.get("ids", [])
                                     if re.fullmatch(r"[A-Za-z0-9]{22}", str(x)))
    for _v155_pair in _v155_exclusions.get("pairs", []):
        if isinstance(_v155_pair, list) and len(_v155_pair) == 2:
            V101_EXCLUDED_RADIO_TRACKS.add((
                " ".join(str(_v155_pair[0]).casefold().split()),
                " ".join(str(_v155_pair[1]).casefold().split()),
            ))
except FileNotFoundError:
    pass
except (OSError, ValueError, TypeError) as _v155_error:
    # Fail closed: geen Spotify-toevoegingen met onleesbare uitsluitingslijst.
    raise RuntimeError("Mobiele uitsluitingslijst is ongeldig; sync veilig gestopt") from _v155_error



def v101_radio_key(artist, title):
    return (" ".join(str(artist).casefold().split()),
            " ".join(str(title).casefold().split()))


def v101_radio_x_studio_title(title):
    """v127: Radio X session suffix is broninformatie, geen gewenste live-versie."""
    value = str(title)
    # Alleen een afsluitende Radio X-vermelding tussen haakjes/haakjesparen.
    return re.sub(
        r"\s*[\(\[]\s*(?=[^\)\]]*\bradio\s*x\b)"
        r"(?:[^\)\]]*)[\)\]]\s*$",
        "", value, flags=re.I,
    ).strip()


def v101_safe_title_spelling(title):
    """Alleen exacte, algemeen bekende orthografische varianten."""
    text = str(title).casefold().strip()
    text = re.sub(r"[?!]+$", "", text).strip()
    text = re.sub(r"\brealise\b", "realize", text)
    return text


# v81: gecontroleerde cataloguslocators bij een Spotify Search-indexprobleem.
# De track-ID is een LOCATOR, geen gegarandeerde match. Via GET /tracks/{id}
# doorloopt de kandidaat dezelfde artiest-, titel-, regio- en versietoetsen.
# Geen vrij toepasbare fuzzy uitzondering en geen tweede Spotify Search.
V81_VERIFIED_CATALOG_TRACKS = {
    # Exact public Spotify locator; full artist/title/market checks remain.
    ("nerina pallot", "blood is blood"): "3wiVjOemlYSXKWWaTcTm6n",
    # Public catalog locators, not match approvals: full validation remains mandatory.
    ("oh hiroshima", "holding rivers"): "2hePbgQ0agdXo3bVw5WI2u",
    ("charli xcx", "guess (f billie eilish)"): "0Do1AZJJ03M0g8MmzUXLYf",
    ("charli xcx", "guess (feat. billie eilish)"): "0Do1AZJJ03M0g8MmzUXLYf",
    # v229: door gebruiker expliciet bevestigde Spotify-URI voor DKFM Edge.
    # De ID is alleen een locator: volledige artiest/titel/versie/regio-guards blijven gelden.
    ("wolfman feat. pete doherty", "for lovers"): "1wOqPAhGS6Xk58c9vD42vp",
    ("sarah harmer", "basement apartment"): "3auOmSfzDKUFxaMUVziziE",
    ("schiller mit maya saban", "i miss you"): "4gFzBRjIhhGdqlA4MSyqYj",
    ("wires to the temples", "smeared/aura"): "74VpqnAOJM1ha2XKFbdFYG",
    # v245: publicly verified original Emergence recording; GET /tracks,
    # not a bypass of the ordinary artist, version and market validation.
    ("max cooper", "trust ft. tom hodge & kathrin deboer"): "7EWkEIxfgg5cieKB6CJGws",
    ("max cooper", "trust feat. tom hodge & kathrin deboer"): "7EWkEIxfgg5cieKB6CJGws",
    ("max cooper", "trust (feat. tom hodge & kathrin deboer)"): "7EWkEIxfgg5cieKB6CJGws",
    # v94: user-confirmed original studio recording; GET /tracks validates it.
    ("the cure", "the snakepit"): "2VeryXhfwHZmwHEYqB0phS",
    ("gipsy kings", "recuerdo apasionado"): "4I1hdRXL4tCnbtJfuqv58A",
    # v87: aparte BE-cataloguscontrole; track-ID is alleen een locator.
    # Elke kandidaat moet nog door de bestaande volledige matcher.
    ("nick drake", "hangin on a star"): "3lpkLZfD2RJltSaAGgmoxb",
    ("nick drake", "hangin' on a star"): "3lpkLZfD2RJltSaAGgmoxb",
    ("nick drake", "hanging on a star"): "3lpkLZfD2RJltSaAGgmoxb",
    ("bon iver", "22 (over s??n)"): "3EYj5rxRbNM3nijF9dOtry",
    ("bon iver", "22 (over s∞∞n)"): "3EYj5rxRbNM3nijF9dOtry",
    ("this is lorelei", "box for buddy, box for star"): "0ktm6PQBeehUHJORIH76UX",
    # v87-batch: publieke Spotify-track plus volledige markt-, artiest- en titelvalidatie.
    ("ludwig van beethoven", "für elise"): "1REPTIRIQ4zI15g6rD2bpX",
    ("nick lowe", "when i write the book"): "5UN8ZYczY8p56eRWhZAKVm",
    # v89: publiek bekende originele opname; uitsluitend GET-kandidaat.
    # Volledige validatie blijft verplicht, geen toelating op basis van dit ID.
    ("pieta brown", "lullaby"): "6TnvLATtSG3WsW9vUuUZgQ",
    # v91: RadioBox voegt Phoebe Bridgers toe aan de hoofdartiestcredit.
    # De officiële Spotify-credit is jasmine.4.t; ID blijft alleen locator
    # en wordt via GET /tracks volledig gevalideerd.
    ("jasmine.4.t & phoebe bridgers", "guy fawkes tesco dissociation"): "6bPvOeqJRytjU4KFl6Wzdy",
    # v88: exact door gebruiker geteste Spotify-links; GET + volledige validatie.
    ("anoushka shankar & karsh kale", "easy (w/ norah jones)"): "1Zlp3AkCc1CCtp3yUwqdRr",
    ("casualties of cool", "flight"): "73qdi1UuN5aHXwG2trXim4",
    ("gabriels", "angels & queens"): "3C0kO7Bc51DEcJMep1deQg",
    ("jordan rakei & jalen ngonda", "what it gave me"): "40QovgBEbr3XnqTJA55jLC",
    ("manassas", "colorado"): "6VyuVYEJnZmlEQ5GT9LQvT",
}


def v81_catalog_locator(artist, title):
    key = (" ".join(str(artist).casefold().split()),
           " ".join(str(title).casefold().split()))
    return (V101_VERIFIED_CATALOG_TRACKS.get(key)
            or V81_VERIFIED_CATALOG_TRACKS.get(key))


# === v82: veilige cataloguskennis en uitlegbare zoekstrategie ===
# Uitsluitend identieke RadioBox artiest/titel sleutels. Een onthouden URI
# is een locator, NOOIT toestemming om de kandidaat zonder validatie te kiezen.
def v82_confirmed_locator(cache, artist, title):
    records = cache.get('__v82_confirmed_catalog', {})
    if not isinstance(records, dict):
        return None
    record = records.get(_v47_key(artist, title))
    if not isinstance(record, dict):
        return None
    uri = record.get('uri', '')
    if isinstance(uri, str) and re.fullmatch(r'spotify:track:[A-Za-z0-9]{22}', uri):
        return uri.rsplit(':', 1)[1]
    return None


def v82_remember_catalog(cache, artist, title, uri, metadata):
    if not metadata or not isinstance(metadata, (tuple, list)) or len(metadata) != 2:
        return False
    if not isinstance(uri, str) or not re.fullmatch(r'spotify:track:[A-Za-z0-9]{22}', uri):
        return False
    records = cache.setdefault('__v82_confirmed_catalog', {})
    if not isinstance(records, dict):
        return False
    key = _v47_key(artist, title)
    if key not in records and len(records) >= 2000:
        return False
    records[key] = {'uri': uri, 'artist': str(metadata[0])[:160],
                    'title': str(metadata[1])[:320]}
    return True


def v82_match_diagnosis(items, artist, title):
    # Dit is uitsluitend uitleg bij een afwijzing, geen acceptatiebeslissing.
    if not items:
        return 'geen_resultaten'
    playable = [x for x in items if isinstance(x, dict)
                and x.get('is_playable') is not False]
    if not playable:
        return 'niet_afspeelbaar'
    def clean(text):
        import unicodedata
        text = unicodedata.normalize('NFKD', v80_unicode_search_text(text).casefold())
        return ''.join(ch for ch in text if ch.isalnum() and not unicodedata.combining(ch))
    wanted_artist, wanted_title = clean(artist), clean(title)
    # v201: een door de bestaande matcher gekende VOLLEDIGE artiestcredit
    # (bv. 'Decemberists, The') mag de rapportdiagnose niet misleiden.
    wanted_credit = v194_artist_join_key(v194_canonical_artist(artist))
    artist_hits = [
        x for x in playable if any(
            (wanted_artist and clean(a.get('name', '')) == wanted_artist)
            or (wanted_credit and v194_artist_join_key(
                v194_canonical_artist(a.get('name', ''))) == wanted_credit)
            for a in x.get('artists', []) if isinstance(a, dict)
        )
    ]
    if not artist_hits:
        return 'artiestcredits_of_rangschikking'
    if not wanted_title:
        return 'onbruikbare_titelmetadata'
    if not any(clean(x.get('name', '')) == wanted_title for x in artist_hits):
        return 'titel_of_versie_verschilt'
    return 'veiligheidscontrole_of_ambiguiteit'


# v279: Lorelei is an ambiguous artist credit. The four original DKFM
# misses are documented on the Washington DC band's 1992/1995 releases.
# Owner explicitly confirms Lorelei Salone as the new catalog artist credit.
V279_LORELEI_ALBUMS = {
    "sometimesmethinks": "The Bitter Air",
    "the bitter air": "The Bitter Air",
    "everything's gone rain": "The Bitter Air",
    "throwaway": "Everyone Must Touch The Stove",
}


def find_spotify_track(
    artist,
    title,
    search_variant=0, matcher_state=None
):
    global LAST_SPOTIFY_MATCH_ISRC, LAST_SPOTIFY_MATCH_METADATA, LAST_SPOTIFY_TRIAGE
    matcher_state = matcher_state if isinstance(matcher_state, dict) else {}
    v268.start(matcher_state)
    matcher_state.pop('v325_plan', None)
    LAST_SPOTIFY_MATCH_ISRC = None
    LAST_SPOTIFY_MATCH_METADATA = None
    LAST_SPOTIFY_TRIAGE = ("uncertain", [])

    """
    Zoek een Spotify-track veilig op artiest + titel.

    Regels:
    - De artiest moet betrouwbaar overeenkomen.
    - De titel moet exact of sterk genoeg overeenkomen.
    - Extra officiële Spotify-toevoegingen zoals Live,
      Remastered en Spotify Singles zijn toegestaan.
    - Een ander nummer van dezelfde artiest wordt nooit
      zomaar gekozen.
    - Het beste geldige resultaat wordt gekozen.
    """

    # =============================================
    # EXACT BEKENDE RADIOBOX -> SPOTIFY MAPPINGS
    # =============================================
    #
    # Alleen bewezen uitzonderingen komen hier terecht.
    # Hierdoor hoeven we de algemene matcher NIET losser
    # te maken en kan nooit een willekeurig nummer van
    # dezelfde artiest gekozen worden.
    #
    # Deze controle gebeurt vóór Spotify Search zodat
    # bekende mappings ook werken tijdens een Search-block.

    # v238: een expliciete 'A x B'-broncredit vereist BEIDE artiesten.
    # Bewaar de originele source-key; de v233-zoekvorm wordt afzonderlijk
    # naar 'A & B' vertaald. Een A-solo-opname is nooit de juiste match.
    import re as _v238_re
    _v238_radio_duo = _v238_re.fullmatch(
        r"\s*(.{2,}?)\s+x\s+(.{2,}?)\s*", str(artist or "")
    )
    v101_original_key = v101_radio_key(artist, title)
    if v101_original_key in V101_EXCLUDED_RADIO_TRACKS:
        print(f"⏭️ v101: gebruiker heeft deze opname uitgesloten: {artist} — {title}")
        return None

    if v276_non_music(None, artist, title):
        return None

    # v317: a named, separately published reverse recording is preferred.
    # Only the owner-approved Amenra pair may use the final existing retry
    # to look for the normal Afterlife track. Preserve the radio key.
    _v317_relevant = v317.relevant(artist, title)
    _v317_fallback = v317.fallback_title(artist, title, search_variant, matcher_state)
    if _v317_fallback and (v101_radio_key(artist, _v317_fallback) in V101_EXCLUDED_RADIO_TRACKS
                            or global_music_reject_reason(artist, _v317_fallback)):
        _v317_fallback = None
    if _v317_relevant:
        title = _v317_fallback or v317.REVERSE

    artist, title = v293.verified_metadata(artist, title)
    artist, title = v297.metadata(artist, title)
    artist, title = v297.radio_metadata(artist, title)
    artist, title = v297.encoding_metadata(artist, title)
    artist, title = v297.release_metadata(artist, title)
    # Retry-only cleanup of explicit radio file/position annotations. The
    # original queue identity remains untouched; exact title/credit validation
    # below is stricter for this rescue than for normal search results.
    _v329_album_info = v297.radio_album_annotation(title) if search_variant >= 1 else None
    _v328_noise_core = v297.radio_delivery_title(title) if search_variant >= 1 else None
    if _v328_noise_core:
        title = _v328_noise_core
    title = v316.canonical(title)
    title = v243_canonical_mix(title)
    title = v293.bonus_title(title) or title
    _v238_radio_duo = _v238_re.fullmatch(r"\s*(.{2,}?)\s+x\s+(.{2,}?)\s*", str(artist or ""))

    # Canonicalize repeated/comma/bracket version metadata without changing
    # the original radio key or the persisted queue entry.
    v261_core, v261_requested = v261_version_parts(title)
    if v261_requested:
        title = v261_core + (" (Instrumental)" if v261_requested == "instrumental" else " (Original Mix)")

    title = v272.repeated_artist_tail(artist, title)
    artist, title = v262_metadata(artist, title)
    artist, title = v263.metadata(artist, title)
    # v277: preserve explicit abbreviated guest credits and original queue key.
    artist, title = v271.short_feature(artist), v271.short_feature(title)
    # Explicit guest plus bare Remix suffix is a recording request.
    featured_bare_remix = bool(
        re.search(r"\s+(?:feat\.?|ft\.?|featuring|w/)\s+\S", artist, re.I)
        and re.fullmatch(r".+\s+remix", title, re.I)
    )
    v263_core, v263_family, v263_label = v263.version_parts(title)

    # v250: owner explicitly requested the ordinary studio recording for
    # The Cure - This Is A Lie (Ambient Mix), unavailable in their Spotify.
    # Keep the original queue/cache identity; only adjust the match query.
    _v250_album_title = owner_approved_album_version(artist, title)
    if _v250_album_title != title:
        print(f"🎵 v250: goedgekeurde albumversie: {artist} — {title} → {_v250_album_title}")
        title = _v250_album_title

    # v208: een expliciet haakjes-feature is een VERPLICHTE tweede artiest.
    # Alleen vormcorrectie; laat de bestaande artiest-/titel-/versietoets
    # intact. Originele v101-cache- en bronidentiteit zijn al vastgelegd.
    _v208_feature_artist = v208_artist_feature(artist)
    _v208_had_explicit_parenthesized_guest = _v208_feature_artist != artist
    if _v208_feature_artist != artist:
        print(f"📝 v208: volledige featuring-credit behouden: {artist} → {_v208_feature_artist}")
        artist = _v208_feature_artist

    # v209: uitsluitend bewezen volledige radio-spelfout. Het expliciete
    # '(live)' blijft onaangeroerd; studio/remix kan dit niet vervangen.
    _v209_title = v209_emily_title(artist, title)
    if _v209_title != title:
        print(f"📝 v209: geverifieerde titelspelling, live blijft verplicht: {title} → {_v209_title}")
        title = _v209_title

    # v211: enkel voor Atlas is Lucy Ryan door een externe bron expliciet
    # geïdentificeerd als Bobbi Lu. Behoud BEIDE verplichte artiestcredits.
    # Geen algemene naamswissing, geen titel- of versie-ontheffing.
    _v211_guest = v211_guest_credit(artist, title)
    _v211_had_confirmed_guest = _v211_guest != artist
    if _v211_guest != artist:
        print(f"📝 v211: gecontroleerde volledige gastidentiteit: {artist} → {_v211_guest}")
        artist = _v211_guest

    # v216: zeven expliciete report-schrijfwijzen, steeds originele
    # v101 bronkey en mislukte-match-identiteit behouden. NOOIT een
    # Spotify-ID of versie automatisch goedkeuren.
    _v216_artist, _v216_title = v216_report_correction(artist, title)
    if (_v216_artist, _v216_title) != (artist, title):
        print(f"📝 v216: bronmetadata → cataloguszoekvorm: "
              f"{artist} — {title} → {_v216_artist} — {_v216_title}")
        artist, title = _v216_artist, _v216_title

    # v254: four independently verified source/catalog metadata corrections.
    # Original radio/source/FIFO/cache identity remains unchanged; all Spotify
    # candidate and edition guards still apply after this rewrite.
    _v254_artist, _v254_title = v254_report_correction(artist, title)
    if (_v254_artist, _v254_title) != (artist, title):
        print(f"📝 v254 geverifieerde Spotify-zoekvorm: {artist} — {title} → "
              f"{_v254_artist} — {_v254_title}")
        artist, title = _v254_artist, _v254_title

    # v255: exact published catalog spelling, not a different rendition.
    _v255_artist, _v255_title = v255_catalog_metadata(artist, title)
    if (_v255_artist, _v255_title) != (artist, title):
        print(f"📝 v255 catalogusspelling: {artist} — {title} → {_v255_artist} — {_v255_title}")
        artist, title = _v255_artist, _v255_title

    # v233: generieke en strikt structurele bronmetadatacorrecties.
    # Nooit de oorspronkelijke bron-/FIFO-/cachekey wijzigen. Spotify blijft
    # artiest, titel en versie volledig apart controleren.
    _v233_artist, _v233_title = v233_radio_metadata(artist, title)
    if (_v233_artist, _v233_title) != (artist, title):
        print(f"📝 v233: algemene radiometadata-correctie: "
              f"{artist} — {title} → {_v233_artist} — {_v233_title}")
        artist, title = _v233_artist, _v233_title

    # v232: alleen twee extern bevestigde RadioBox catalogusspelfouten.
    # De bron-/FIFO-/playlistkey blijft de oorspronkelijke artiest/titel;
    # ook een gecorrigeerde titel moet door alle veilige matcherchecks.
    _v232_artist, _v232_title = v232_radio_metadata(artist, title)
    if (_v232_artist, _v232_title) != (artist, title):
        print(f"📝 v232: bevestigde radiometadata: "
              f"{artist} — {title} → {_v232_artist} — {_v232_title}")
        artist, title = _v232_artist, _v232_title

    # v194: generieke en controleerbare RadioBox-metadata-correcties.
    # De ORIGINELE item-/cache-key en bron blijven onveranderd. De schone
    # artiest/titel dienen uitsluitend voor Spotify Search en kandidaatmatch.
    _v194_corrected_artist = v194_canonical_artist(artist)
    _v194_corrected_title = v194_explicit_version(
        v194_canonical_title(artist, title)
    )
    if (_v194_corrected_artist, _v194_corrected_title) != (artist, title):
        print(f"📝 v194: duidelijke metadata opgeschoond: "
              f"{artist} — {title} → {_v194_corrected_artist} — {_v194_corrected_title}")
        artist, title = _v194_corrected_artist, _v194_corrected_title

    # v147: uitsluitend de door de gebruiker bevestigde catalogusschrijfwijze.
    # De originele radio-key blijft behouden voor de v81 locator. Daarna
    # blijven Spotify artiest/titel/versie en alle overige guards verplicht.
    if v101_original_key == ("noah & the whale", "five years time"):
        artist, title = "Noah and the Whale", "5 Years Time"
        print("📝 v147: gecontroleerde catalogusschrijfwijze Noah And The Whale — 5 Years Time")

    # Alleen expliciete Radio X-sessietag mag als gewone studio-opname gelden.
    # Alle andere live/akoestische/remix-specificaties blijven streng.
    if v101_radio_x_studio_title(title) != str(title).strip():
        title = v101_radio_x_studio_title(title)
        print(f"📝 v101: Radio X-sessietag genegeerd; studio-opname: {artist} — {title}")

    # v87 batch-15: alleen deze exacte RadioBox-credit, bevestigd door gebruiker.
    # War nam "Summer" op; dit is geen algemene Eric Burdon/War-alias.
    if (" ".join(str(artist).casefold().split()),
        " ".join(str(title).casefold().split())) == ("eric burdon & war", "summer"):
        artist = "War"
        print("📝 Bevestigde cataloguscredit: Eric Burdon & War — Summer → War — Summer")

    # v88: uitsluitend exacte, door gebruiker gecontroleerde radiocredits.
    # Cataloguslocators worden nog steeds gevalideerd; nooit vrij aliasen.
    v88_radio_key = (" ".join(str(artist).casefold().split()),
                     " ".join(str(title).casefold().split()))
    if v88_radio_key == ("casualties of cool", "flight"):
        artist = "Devin Townsend & Ché Aimee Dorval"
        print("📝 v88: Casualties of Cool — Flight → Devin Townsend & Ché Aimee Dorval")
    elif v88_radio_key == ("manassas", "colorado"):
        artist = "Stephen Stills"
        print("📝 v88: Manassas — Colorado → Stephen Stills (albumcontrole verplicht)")
    elif v88_radio_key == ("jasmine.4.t & phoebe bridgers", "guy fawkes tesco dissociation"):
        artist = "jasmine.4.t"
        print("📝 v91: RadioBox-duetcredit → Spotify-hoofdartiest jasmine.4.t")
    elif v88_radio_key == ("波卡利甜 pocari sweet", "by the ocean"):
        # Exacte RadioBox-credit en titel; geen algemene versoepeling.
        # Spotify zet de Latijnse naam vóór de Chinese naam, aaneengeschreven.
        artist = "Pocari Sweet波卡利甜"
        print("📝 Exacte artiestcorrectie: 波卡利甜 Pocari Sweet → Pocari Sweet波卡利甜")

    # v127: gerichte, bevestigde schrijfwijzen (geen fuzzy zoekopdrachten).
    v127_artist_key = " ".join(str(artist).casefold().split())
    if v127_artist_key == "llyod cole":
        artist = "Lloyd Cole"
    elif v127_artist_key == "llyod cole & the commotions":
        artist = "Lloyd Cole & The Commotions"
    elif v127_artist_key in {"/- {plus/minus}", "/- (plus/minus)", "+/- {plus/minus}", "plus/minus"}:
        artist = "+/-"
    v127_key = (" ".join(str(artist).casefold().split()),
                " ".join(str(title).casefold().split()))
    if v127_key == ("phoenix", "liztomania"):
        title = "Lisztomania"
    elif v127_key == ("white lies", "getting even (demo)"):
        title = "Getting Even"   # gewone opname/remaster, exact dezelfde song
    known_artist = " ".join(
        artist.strip().casefold()
        .replace("feat.", "feat")
        .split()
    )

    known_title = " ".join(
        title.strip().casefold().split()
    )

    # v76: uitsluitend deze door de gebruiker bevestigde RadioBox-titel.
    # Corrigeer de ZOEKtitel vóór Spotify Search, maar behoud alle bestaande
    # Spotify-controles op artiest, afspeelbaarheid en versie.
    if (known_artist, known_title) == (
        "jackson browne", "sing my songs for everyman"
    ):
        print("📝 RadioBox-titelcorrectie: Jackson Browne — Sing My Songs to Me")
        title = "Sing My Songs to Me"
        known_title = title.casefold()

    # v77: gecontroleerde RadioBox-catalogustitels. De aanpassing gebeurt
    # voor het zoeken; de gewone artiest-, titel-, regio- en versiechecks
    # blijven vereist. Geen vrije fuzzy vervanging van ontbrekende woorden.
    confirmed_radio_titles = {
        ("don williams", "'till the rivers run dry"): "'Till The Rivers All Run Dry",
        ("don williams", "till the rivers run dry"): "'Till The Rivers All Run Dry",
        ("prince", "affirmations way back home"): "Way Back Home",
    }
    corrected_title = confirmed_radio_titles.get((known_artist, known_title))
    if corrected_title:
        print(f"📝 Bevestigde RadioBox-titelcorrectie: {artist} — {corrected_title}")
        title = corrected_title
        known_title = title.casefold()

    known_uri_overrides = {
        # Verifieerbare originele Spotify-uitvoeringen wanneer Search enkel
        # covers/karaoke laat zien (beperkt tot exacte artiest en titel).
        ("bird york", "in the deep"): "spotify:track:5JiFBL8ty9N5Zyy8hiV0Qg",
        # v49: exacte Spotify-links die de gebruiker bij gemiste matches gaf.
        # Alleen deze precieze artiest/titel-combinaties, geen fuzzy alias.
        ("father john misty", "to r."): "spotify:track:3aSBBiVguFashsLChx8JZN",
        ("iso68", "est plus"): "spotify:track:3IhIPnC66fiNtnNby3VGTm",
        # v39: exacte, door gebruiker aangewezen Spotify-tracks.
        # Albumopname/uitvoerder blijven via deze expliciete sleutel afgebakend.
        ("alison krauss & gillian welch", "i'll fly away"): "spotify:track:4rJtUMlnhJzlzlnxyoc3tb",
        ("béla fleck", "shanti"): "spotify:track:54auLP9WyrASUYMMBJQVdn",
        ("clannad", "harry's game"): "spotify:track:7CTSDg60OC15XUJusBLPuo",
        # v38: door gebruiker met exacte Spotify-link bevestigde versies.
        ("john lennon", "imagine"): "spotify:track:7pKfPomDEeI4TPT6EOYjn9",
        ("gary numan", "down in the park (piano version)"): "spotify:track:34JQZdbVOrShEVhkYCUuNK",
        ("jimin oh-havenith", "prelude in c major (js bach)"): "spotify:track:50jjQJKueYPhNnJmAzMN6O",

        (
            "delvis",
            "money",
        ): "spotify:track:60ARQ6JZcL6QxiCRcaEMq6",

        (
            "mount kimbie feat king krule",
            "empty and silent",
        ): "spotify:track:64mpPHhJIs1Fzlk1n7b9Kn",

        # RadioBox geeft alleen artiest + basistitel. Voor deze opname is
        # door handmatige controle bevestigd welke Spotify-opname bedoeld is.
        (
            "sophia",
            "oh my love",
        ): "spotify:track:6Cume4afdQJnWFFpVPRds1",

        (
            "ry x feat hermanos gutierrez",
            "you",
        ): "spotify:track:3r14cTnRNBAXpYfRorUFa7",

        (
            "gabriel rios feat devendra banhart",
            "la torre",
        ): "spotify:track:4k8dMINfckUXvcjDfNm4vP",

        (
            "zita swoon",
            "thinking about you all the time",
        ): "spotify:track:7zmXOkHrbbTtPb8OLamdnC",

        # RadioBox gebruikt DELVIS, Spotify catalogiseert als Delv!s.
        (
            "delvis",
            "walk alone track",
        ): "spotify:track:1TbzpNoZ6rrUTytsAfraik",

        (
            "leon bridges feat lydia kitto",
            "all day, all night",
        ): "spotify:track:3bzPIGOvMnnePP7GzZrwF2",

        # RadioBox toont de verklarende titel tussen haakjes,
        # Spotify gebruikt alleen "PDLIF".
        (
            "bon iver",
            "pdlif (please don't live in fear)",
        ): "spotify:track:0kT1QOkgYYaW0lnMpXY76h",

        # RadioBox-typfout: "THE BAD SEES" i.p.v. "THE BAD SEEDS".
        (
            "nick cave & the bad sees",
            "skeleton tree",
        ): "spotify:track:3iC4tcs4MfcTBXMV2ptj1M",

        (
            "ben kweller feat mj lenderman",
            "oh dorian",
        ): "spotify:track:6DTw1VZjHrH0o9G8IyckwM",

        # RadioBox: ":) (smiley face)"
        # Spotify:  ":)"
        # Bewezen dezelfde track; gebruik exact deze URI.
        (
            "the japanese house",
            ":) (smiley face)",
        ): "spotify:track:36YY9Yeq3XastTeC1e0VmN",

        # Spotify heeft meerdere catalogus-URI's voor
        # The Flaming Lips - Do You Realize??.
        #
        # De bestaande Vuurland-versie die we willen behouden:
        # spotify:track:2DFRFqWNahKtFD112H2iEZ
        #
        # RadioBox gebruikt de Britse spelling "realise".
        (
            "the flaming lips",
            "do you realise",
        ): "spotify:track:2DFRFqWNahKtFD112H2iEZ",

        # Vuurland bedoelt de gewone albumversie van Exile.
        # Zet die exact vast zodat een andere Spotify-catalogusversie
        # niet opnieuw uit de positieve cache kan worden gebruikt.
        (
            "taylor swift feat bon iver",
            "exile",
        ): "spotify:track:4pvb0WLRcMtbPGmtejJJ6y",

        (
            "francis and the lights feat bon iver & kanye west",
            "friends",
        ): "spotify:track:0ZpBPavoID3eDbaXKSWpAD",

        (
            "lana del rey",
            "young & beautiful",
        ): "spotify:track:2nMeu6UenVvwUktBCpLMK9",

        # RadioBox: "Crosses (Bibio remix)"
        # Spotify:  "Crosses - Bibio Rework"
        (
            "jose gonzalez",
            "crosses (bibio remix)",
        ): "spotify:track:2heQS09dKKuGiJqyKApAWz",

        (
            "taylor swift feat the national",
            "coney island",
        ): "spotify:track:3k7ne7VmH43ZPWxPdvPUgR",

        (
            "angélique kidjo",
            "salala (w/ peter gabriel)",
        ): "spotify:track:1AwNQDoTIfpJ2GxwRvyPUN",
        (
            "david bowie",
            "changes",
        ): "spotify:track:0LrwgdLsFaWh9VXIjBRe8t",

        # RadioBox-spelfout:
        # "Kalipono Slack Key"
        #
        # Spotify:
        # "Kaliponi Slack Key"
        (
            "keola & kapono beamer",
            "kalipono slack key",
        ): "spotify:track:7F6WQ31PmRgZ6JeDxnfXaP",

        # RadioBox:
        # The Pretenders - Back On The Chain Gang
        #
        # Spotify:
        # Pretenders - Back on the Chain Gang - 2007 Remaster
        (
            "the pretenders",
            "back on the chain gang",
        ): "spotify:track:4cMHCRLPNoEbpnl2rz6GS9",
        (
            "pretenders",
            "back on the chain gang",
        ): "spotify:track:4cMHCRLPNoEbpnl2rz6GS9",

        # RadioBox:
        # Charlie Hunter Quartet - More Than This (w/ Norah Jones)
        #
        # De algemene matcher vond eerder een verkeerde Spotify-URI.
        # Deze exacte opname is door ons handmatig bevestigd.
        (
            "charlie hunter quartet",
            "more than this (w/ norah jones)",
        ): "spotify:track:5d8L73s2DVUlIi4KENcxeO",

        # === VUURLAND MATCHER v28 STRICT CREDIT FIX ===
        # Door gebruiker gecontroleerde RadioBox -> Spotify-opnames.
        (
            "the beatles",
            "dear prudence",
        ): "spotify:track:5NQYyej46WQkgCbnzGD21W",

        (
            "johann sebastian bach",
            "prelude #1 in c",
        ): "spotify:track:0laoMHZRUJypy5DzuUBIuT",

        (
            "antonio vivaldi",
            "summer - allegro non molto",
        ): "spotify:track:7LzhdKvW75fFqTWBLEgHtb",
        ("antonio vivaldi", "summer – allegro non molto"): "spotify:track:7LzhdKvW75fFqTWBLEgHtb",

        (
            "suzanne vega",
            "tom's diner (2010)",
        ): "spotify:track:4ytYDfE4i1C1IeD8W79gab",

        # v32: door de gebruiker bevestigde opnames; exacte RadioBox-keys.
        # Niet veralgemenen tot willekeurige gastartiesten of titelprefixen.
        ("sam roberts", "hard road"): "spotify:track:3am6WjJ2mEcOsSSTHplTJ3",
        ("liz cooper & the stampede", "the night"): "spotify:track:5I6gBia5fPMCqy3ry4WJ4l",
        ("lyle lovett", "friend of the devil"): "spotify:track:5ZLzl6T8JwqMTMdoE0nCbU",
        ("robert plant", "killing the blues"): "spotify:track:4MiX7j4kYbWZlGOimqFvtE",
        ("kids with buns", "nothing"): "spotify:track:7ncRC6F2HAUuPGquz86dvX",
    }

    known_uri = known_uri_overrides.get(
        (known_artist, known_title)
    )

    if known_uri and v101_original_key not in V101_VERIFIED_CATALOG_TRACKS:
        return known_uri

    if time.time() < SPOTIFY_SEARCH_BLOCKED_UNTIL:
        remaining = int(
            SPOTIFY_SEARCH_BLOCKED_UNTIL - time.time()
        )
        raise RuntimeError(
            f"Spotify Search nog geblokkeerd "
            f"({remaining} seconden resterend)"
        )

    # Use module-level re throughout find_spotify_track; a local import
    # would shadow it before this point and crash early metadata validation.
    import unicodedata
    from difflib import SequenceMatcher

    # RadioBox kan uitzonderlijk artiest en titel omdraaien.
    # Een veilige generieke indicatie is: het "artiest"-veld draagt een
    # duidelijke versie-aanduiding, terwijl het "titel"-veld een expliciete
    # featuring-credit bevat (zoals Nothing New / Taylor Swift feat...).
    if (
        re.search(
            r"\b(?:taylor'?s\s+version|from\s+the\s+vault|remaster(?:ed)?|radio\s+edit|live)\b",
            str(artist or ""),
            flags=re.IGNORECASE
        )
        and re.search(
            r"\b(?:feat\.?|ft\.?|featuring)\b",
            str(title or ""),
            flags=re.IGNORECASE
        )
    ):
        artist, title = title, artist

    # =============================================
    # SPOTIFY SEARCH-TERM VOORBEREIDEN
    # =============================================
    #
    # RadioBox kan features in de artiest of titel zetten.
    #
    # Bijvoorbeeld:
    # BADBADNOTGOOD feat Sam Herring
    # Time Moves Slow (Feat Sam Herring)
    #
    # Zoek daarom met:
    # - de echte tracktitel zonder titel-feat
    # - iedere RadioBox-artiest afzonderlijk
    #
    # De resultaten worden daarna nog steeds streng
    # gecontroleerd door de matchinglogica hieronder.

    # RadioBox kan een featured artiest achter de titel zetten:
    #
    #   Sail Away (w/ Carl Broemel)
    #   Suddenly (w/ Beatie Wolfe)
    #   More Than This (w/ Norah Jones)
    #   Sing Me to Sleep (w/ Neko Case)
    #
    # Dat stuk hoort bij de artiestenmetadata, niet bij de titel.
    def split_title_feature(value):
        """
        Splits only explicit feature metadata from a title.

        Plain-language title words such as "Handle with Care" must remain
        part of the song title. Therefore bare `with X` is never treated as
        a feature marker; `with` is only accepted inside parentheses.
        """
        raw = str(value or "").strip()

        explicit = re.search(
            r"(?:\s+|\s*\()\s*(?:feat\.?|ft\.?|featuring|w/)\s+"
            r"([^\(\)\[\]]+?)\)?\s*$",
            raw,
            flags=re.IGNORECASE,
        )
        if explicit:
            return raw[:explicit.start()].strip(), explicit.group(1).strip()

        parenthesized_with = re.search(
            r"\s*\(\s*with\s+([^()\[\]]+?)\s*\)\s*$",
            raw,
            flags=re.IGNORECASE,
        )
        if parenthesized_with:
            return (
                raw[:parenthesized_with.start()].strip(),
                parenthesized_with.group(1).strip(),
            )

        return raw, None

    # Explicit feature followed by a descriptive alternate title. Keep
    # recording/version markers untouched and require every guest below.
    trailing_feature_alias = re.fullmatch(
        r"(.+?)\s+(?:feat\.?|ft\.?|featuring|w/)\s+([^()\[\]]+?)\s*\(([^()\[\]]+)\)\s*",
        str(title or "").strip(), flags=re.I,
    )
    if trailing_feature_alias:
        core, guests, alias = (x.strip() for x in trailing_feature_alias.groups())
        if (len(core.split()) < 2 or not guests or len(alias.split()) < 2
                or re.search(r"\b(?:live|acoustic|remix|mix|demo|edit|version|instrumental|session|take|remaster\w*|radio|extended|dub|cover|karaoke|rework|bootleg|feat\w*|ft)\b", alias, re.I)):
            trailing_feature_alias = None
    search_title, title_feature_artist = split_title_feature(title)
    if trailing_feature_alias:
        search_title, title_feature_artist = core, guests

    # v211: catalogus gebruikt een andere VOLLEDIGE titel voor exact één
    # bewezen Mint Julep-single. Uitsluitend zoekhint: originele titel
    # blijft behouden en matching hieronder eist exact song + album.
    _v211_catalog_title = v211_mint_search_title(artist, title)
    if _v211_catalog_title:
        search_title = _v211_catalog_title

    # RadioBox beschrijft de titel ":)" soms als
    # ":) (smiley face)". Voor Spotify Search moet
    # alleen de echte titel gebruikt worden.
    search_title = re.sub(
        r"\s*\(\s*smiley\s+face\s*\)\s*$",
        "",
        search_title,
        flags=re.IGNORECASE
    ).strip()

    # RadioBox kan live-locaties Nederlandstalig formuleren:
    # "Lippy kids (live op Rock Werchter 2011)"
    #
    # Voor Spotify Search gebruiken we hier de basistitel.
    # De strenge versie- en titelcontrole verderop blijft actief.
    search_title = re.sub(
        r"\s*\(\s*live\s+(?:op|at)\b[^)]*\)\s*$",
        "",
        search_title,
        flags=re.IGNORECASE
    ).strip()

    # RadioBox zet soms credits of verklarende context tussen haakjes
    # achter de titel. Dat is geen onderdeel van de muzikale titel.
    # Voorbeelden:
    #   The Whole Night Sky (Bob Weir=Harmony Vocals/Bonnie Raitt=Slide Guitar)
    #   Falling (Twin Peaks Theme)
    # Alleen duidelijke credit-/contextpatronen verwijderen; gewone
    # betekenisvolle haakjestitels blijven onaangeraakt.
    search_title = re.sub(
        r"\s*\((?=[^)]*(?:=|\b(?:vocals?|guitar|bass|drums?|piano|keys?|harmony|theme|theme song|soundtrack)\b))[^)]*\)\s*$",
        "",
        search_title,
        flags=re.IGNORECASE
    ).strip()

    # Bekende Beck-titelvariant:
    # RadioBox: "Everybody's got to learn sometime"
    # Spotify:  "Everybody's Gotta Learn Sometime"
    #
    # Alleen voor deze exacte bekende titel gebruiken we
    # de Spotify-spelling in de zoekopdracht.
    if (
        artist.strip().lower() == "beck"
        and search_title.strip().lower()
        == "everybody's got to learn sometime"
    ):
        search_title = "Everybody's Gotta Learn Sometime"

    search_artists = re.split(
        r"\s+(?:feat\.?|ft\.?|featuring|w/)\s+",
        artist,
        flags=re.IGNORECASE
    )

    search_artists = [
        part.strip()
        for part in search_artists
        if part.strip()
    ]

    # Alleen de primaire artiest als Spotify Search-filter.
    #
    # Featuring-artiesten en kleine schrijfverschillen mogen
    # de zoekopdracht niet al blokkeren.
    #
    # De echte controle gebeurt hieronder.
    primary_search_artist = (
        search_artists[0]
        if search_artists
        else artist.strip()
    )

    # ---------------------------------------------------------
    # BEKENDE ARTIEST-NAAMSWIJZIGINGEN
    # ---------------------------------------------------------

    def alias_key(value):
        value = str(value or "").lower().strip()
        # Spotify kan een officiële bandcredit als "&" of "and" tonen.
        # Beide kanten van de gecontroleerde alias worden identiek behandeld.
        value = re.sub(r"\s*(?:&|\+)\s*", " and ", value)
        value = re.sub(r"[^a-z0-9]+", " ", value)
        return " ".join(value.split())

    # Radioproject met bandleden tussen haakjes: Spotify gebruikt de
    # projectnaam als hoofdartiest en de leden als extra artiestobjects.
    project_credit = re.match(r'^(.+?)\s*\(([^()]+)\)\s*$', primary_search_artist)
    if project_credit and len(v71_credit_parts(project_credit.group(2))) >= 2:
        primary_search_artist = project_credit.group(1).strip()

    normalized_primary = alias_key(primary_search_artist)

    search_artist_aliases = ARTIST_ALIASES.get(
        normalized_primary,
        []
    )

    spotify_search_artist = (
        search_artist_aliases[0]
        if search_artist_aliases
        else primary_search_artist
    )

    # v207: uitsluitend VOLLEDIG geverifieerde artiestennaam-varianten
    # voor de zoekhint; kandidaatcontrole blijft onafhankelijk verplicht.
    spotify_search_artist = v207_artist_search_name(spotify_search_artist, title)
    # v235: algemene zoekhint voor letter-voor-letter geschreven artiesten.
    # Dit verandert NOOIT primary_search_artist of de eindmatchcriteria.
    spotify_search_artist = v235_search_artist(spotify_search_artist)

    # Zoek op de actuele Spotify-artiestnaam wanneer een
    # expliciete alias bekend is.
    #
    # De kandidaat wordt daarna nog steeds streng gecontroleerd.

    # Zoek op de primaire artiest, maar maak de titel
    # GEEN harde track-filter.
    #
    # Hierdoor kunnen kleine typefouten zoals:
    # "allright" -> "alright"
    # alsnog relevante Spotify-kandidaten opleveren.
    #
    # De kandidaat wordt daarna verplicht door de
    # strenge matchinglogica hieronder gecontroleerd.
    # Houd de artiest gericht, maar maak de titel geen exacte
    # phrase-query. Zo kan Spotify ook kandidaten teruggeven bij
    # kleine RadioBox-spelfouten zoals:
    #
    #   Kalipono Slack Key
    #   Kaliponi Slack Key
    #
    # De uiteindelijke kandidaat moet hieronder nog steeds door
    # alle strenge artiest-, titel- en versiecontroles.
    # Eén brede Spotify Search per track.  De zoekopdracht zelf mag
    # tolerant zijn; de lokale kandidaatcontrole hieronder blijft streng.
    # Geen harde artist:-filter: die blokkeerde geldige catalogusvarianten
    # zoals J.S. Ondara -> Ondara en album/project-credits.
    # Spotify geeft sinds 2026 maximaal 10 resultaten terug. Daarom
    # moet de ene zoekquery niet te veel op een mogelijk afwijkende
    # artieststring leunen. Bij langere/specifieke titels gebruiken we
    # alleen het laatste artiestwoord als zachte ranking-hint. Zo blijven
    # bv. Raymond Kane/Ray Kane en catalogusnaamsvarianten vindbaar, terwijl
    # de volledige artiestnaam hieronder lokaal streng wordt gecontroleerd.
    search_title_words = re.findall(r"[\w'’]+", search_title, flags=re.UNICODE)

    def spotify_search_title_variant(value):
        """
        Maak de ENIGE Spotify-query tolerant voor vormverschillen.
        De uiteindelijke kandidaatcontrole blijft streng op artiest,
        kerntitel en versie, dus bredere recall maakt de beslislaag
        niet losser.
        """
        text = _numbered_title_equivalent(value).replace("’", "'")
        # Dotted initialisms: M.O.R. -> MOR, without changing ordinary words.
        # Require at least three single letters and a complete token.
        text = re.sub(
            r"(?<![\w.])(?:[A-Za-z]\.){2,}[A-Za-z]\.?(?![\w.])",
            lambda match: match.group(0).replace(".", ""),
            text,
        )

        contractions = {
            "dont": "don't", "cant": "can't", "wont": "won't",
            "isnt": "isn't", "arent": "aren't", "wasnt": "wasn't",
            "werent": "weren't", "havent": "haven't", "hasnt": "hasn't",
            "hadnt": "hadn't", "couldnt": "couldn't", "wouldnt": "wouldn't",
            "shouldnt": "shouldn't", "didnt": "didn't", "doesnt": "doesn't",
            "im": "i'm", "ive": "i've", "ill": "i'll",
            "youre": "you're", "youve": "you've", "youll": "you'll",
            "theyre": "they're", "theyve": "they've", "theyll": "they'll",
            "mustnt": "mustn't", "mightnt": "mightn't", "neednt": "needn't",
            "couldve": "could've", "wouldve": "would've",
            "shouldve": "should've", "lets": "let's",
        }

        parts = re.split(r"(\s+)", text)
        rebuilt = []
        for part in parts:
            key = re.sub(r"[^a-z]", "", part.casefold())
            replacement = contractions.get(key)
            if replacement and part.strip():
                if part[:1].isupper():
                    replacement = replacement[:1].upper() + replacement[1:]
                rebuilt.append(replacement)
            else:
                rebuilt.append(part)
        text = "".join(rebuilt)

        # Catalogusnummering en datumseparators als zoekvorm.
        text = re.sub(r"\bno\.?\s*(\d+)\b", r" \1 ", text, flags=re.IGNORECASE)
        text = re.sub(r"#\s*(\d+)\b", r" \1 ", text)
        text = re.sub(r"(?<=\d)[./-](?=\d)", " ", text)

        # Duidelijke titel-separatoren mogen de Spotify-ranking niet breken.
        text = re.sub(r"\s+[-–—/]\s+", " ", text)
        text = re.sub(r"\s*/\s*", " ", text)

        # Alleen randquotes verwijderen; apostrofs in woorden behouden.
        text = text.strip(' "`“”')
        return " ".join(text.split())

    # v80: gekozen zoekroute uit schrijfwijzen; geen extra aanvraag.
    # Bewezen catalogushints hebben voorrang, maar zijn nooit vrijstellingen
    # van de originele artiest-, titel- en afspeelbaarheidscontrole.
    learned_spellings = load_cache().get('__v80_confirmed_spellings', {})
    learned_entry = learned_spellings.get(_v47_key(artist, title)) if isinstance(learned_spellings, dict) else None
    route = v80_search_route(primary_search_artist, search_title, search_variant,
                             learned_entry if isinstance(learned_entry, dict) else None)
    if learned_entry and route['reason'] == 'confirmed_catalog_spellings':
        search_title = route['title']
        spotify_search_artist = route['artist']
    else:
        search_title = v80_unicode_search_text(search_title)

    if search_variant >= 1:
        learned_artist_hint = v263.learned_artist(load_cache(), primary_search_artist)
        if learned_artist_hint:
            spotify_search_artist = learned_artist_hint

    # v77: Spotify catalogiseert sommige enkelwoordtitels als losse
    # letters (Speyside -> S P E Y S I D E). Alleen op een later zoekpad
    # één structureel gespelde zoekterm; geen extra Spotify HTTP-call.
    # v156: geen generieke letter-voor-letter-zoekopdracht meer.
    # De expliciet geverifieerde Bon Iver / Speyside-uitzondering hieronder
    # blijft actief, ook zonder deze algemene fallback.

    # v79: een bekende structureel gespatieerde catalogustitel mag al
    # bij de eerste zoekpoging met de Spotify-schrijfwijze gezocht worden.
    # Dit is uitsluitend een zoekvorm, geen bypass van de veilige matcher.
    if (search_variant == 0 and
        str(primary_search_artist).casefold().strip() == "bon iver" and
        str(search_title).casefold().strip() == "speyside"):
        search_title = "S P E Y S I D E"

    # v38: benoemde versies horen bij zoekpoging nul in de zoekterm te
    # blijven; anders vinden we b.v. een pianoversie vaak niet.
    explicit_version_request = re.search(
        r"\(\s*(piano|acoustic|orchestral|live|remix|instrumental)\s+version\s*\)\s*$",
        str(title or ""), flags=re.IGNORECASE
    )
    if explicit_version_request and search_variant == 0:
        search_title = str(title).strip()
    search_query_title = spotify_search_title_variant(search_title)
    # v51: maak de EERSTE zoekopdracht ook bruikbaar als Spotify het werk
    # anders catalogiseert. De latere varianten behouden het oorspronkelijke
    # zoekpad; geen extra requests of versoepelde kandidaatselectie.
    if search_variant == 0:
        classical_query = re.match(
            r"(?i)^prelude\s+to\s+cello\s+suite\s*(?:#|no\.?\s*)?([1-6])\b",
            str(search_title).strip(),
        )
        if classical_query:
            search_query_title = f"Cello Suite No. {classical_query.group(1)} Prelude"
        else:
            # Descriptieve titelverduidelijking is niet hetzelfde als een
            # uitvoeringsversie: '(Acoustic)' of '(Live)' blijft bewaard.
            descriptive = re.fullmatch(r"(.{7,}?)\s*\(([^()]{4,75})\)",
                                        str(search_title).strip())
            if descriptive and not re.search(
                r"(?i)\b(?:live|acoustic|remix|mix|demo|edit|version|instrumental|session|take)\b",
                descriptive.group(2),
            ):
                search_query_title = spotify_search_title_variant(descriptive.group(1))
            search_query_title = re.sub(
                r"(?i)\b(?:a|one)\s+million\s+dollars?\b",
                "$1,000,000", search_query_title,
            )

    artist_hint_parts = [
        part for part in re.split(r"\s+", str(spotify_search_artist or "").strip())
        if part
    ]

    # Gebruik alleen betekenisvolle artiesttokens als zachte ranking-hint.
    # De volledige artiest wordt lokaal nog steeds streng gevalideerd.
    generic_artist_words = {
        "the", "and", "with", "feat", "featuring", "ft",
        "band", "music", "orchestra", "ensemble", "project",
    }
    safe_artist_hint_parts = []
    for part in artist_hint_parts:
        hint_token = re.sub(r"[^\w]+", "", part.casefold(), flags=re.UNICODE)
        if len(hint_token) < 2 or hint_token in generic_artist_words:
            continue
        safe_artist_hint_parts.append(part)

    safe_artist_hint = " ".join(safe_artist_hint_parts[:2])
    artist_hint = safe_artist_hint or spotify_search_artist

    # Eén Spotify Search per track blijft de harde limiet.
    #
    # Bij een duidelijke artiestnaam met precies twee betekenisvolle tokens
    # zetten we de artiest vóór de titel. Dat helpt vooral bij veelgebruikte
    # titels (bv. "Holding on to You") en kleine titelspelfouten
    # (bv. "Yemanja" -> "Iemanja"), zonder een harde artist:-filter te
    # gebruiken. Project-/groepnamen met meer tokens blijven titel-eerst,
    # zodat album/project-as-artist rescues niet onnodig worden benadeeld.
    if len(safe_artist_hint_parts) == 2:
        query_parts = (artist_hint, search_query_title)
    else:
        query_parts = (search_query_title, artist_hint)

    query = " ".join(
        part for part in query_parts
        if str(part or "").strip()
    )

    # v98: bij samengestelde artiestcredits met meerdere afzonderlijke
    # namen rangschikt Spotify de volledige radio-string soms slecht.
    # Gebruik enkel de eerste volledige naam plus exacte titel als zoekhint;
    # ALLE artiesten blijven verplicht in de lokale kandidaatvalidatie.
    v98_search_collaborators = re.split(
        r'\s*,\s*|\s+(?:&|and)\s+',
        str(primary_search_artist or ''), flags=re.I
    )
    if len(v98_search_collaborators) >= 2 and all(
        len(x.strip()) >= 4 for x in v98_search_collaborators
    ):
        first_credit = v98_search_collaborators[0].strip()
        if len(first_credit) < 5:
            first_credit = v98_search_collaborators[-1].strip()
        query = f'"{first_credit}" {search_query_title}'

    # Bij titels van losse letters + een lange artiestnaam verhindert het
    # fragment 'School of' vaak de vindbaarheid; zoek de GEHELE artiest.
    if re.fullmatch(r'(?:[A-Za-z]\s+){2,}[A-Za-z]', str(search_query_title).strip()):
        query = f'"{spotify_search_artist}" "{search_query_title}"'

    # Houd een remaster-jaartal uit de zoekquery; de muziekidentiteit
    # en versiekeuze worden NADAT Spotify kandidaten geeft gecontroleerd.
    if re.search(r'(?i)\(\s*\d{4}\s+remaster(?:ed)?\s*\)\s*$', str(search_title)):
        core = re.sub(r'(?i)\s*\(\s*\d{4}\s+remaster(?:ed)?\s*\)\s*$', '', str(search_title)).strip()
        if core:
            query = f'artist:"{spotify_search_artist}" track:"{core}"'

    # v49: ultrakorte titels zijn moeilijk te ranken met een ingekorte
    # artiestennaam (bv. "To R. Father John"). Gebruik meteen de volledige
    # artiest + exact afgebakende titel. Bij latere varianten blijft het
    # bestaande alternatieve zoekpad beschikbaar.
    if search_variant == 0 and len(search_title_words) <= 2 and len(search_query_title.strip()) <= 12:
        quoted_artist = str(spotify_search_artist).replace('"', ' ').strip()
        quoted_title = search_query_title.replace('"', ' ').strip()
        if quoted_artist and quoted_title:
            query = f'artist:"{quoted_artist}" track:"{quoted_title}"'

    # v98: ultrakorte titels met samengestelde artiestcredits hoeven niet
    # de letterlijk samengevoegde RadioBox-string als artist:-veld te hebben.
    if len(v98_search_collaborators) >= 2 and all(
        len(x.strip()) >= 4 for x in v98_search_collaborators
    ) and search_variant == 0:
        first_credit = v98_search_collaborators[0].strip()
        if len(first_credit) < 5:
            first_credit = v98_search_collaborators[-1].strip()
        query = f'"{first_credit}" {search_query_title}'

    # v98: niet onnodig filteren op een algemene EP-versieaanduiding.
    # De eindmatch controleert wel de EP-familie.
    if (search_variant == 0 and
            re.search(r'(?i)\(\s*ep\s+version\s*\)\s*$', str(search_title))):
        core = re.sub(r'(?i)\s*\(\s*ep\s+version\s*\)\s*$', '', str(search_title)).strip()
        if core:
            query = f'"{spotify_search_artist}" "{core}"'

    # v52.1: Zoekstrategie 1/2 gebruikt de KERNTITEL als de bron een
    # uitvoeringslabel toevoegt. Versievoorkeur blijft uitsluitend in de
    # kandidaatselectie; zoekresultaten mogen niet door '(live)' verdwijnen.
    # Bij langere titels filteren we enkele functiewoorden uit de tweede
    # zoekopdracht, zodat een kleine bronfout ('Was' vs 'Has') niet opnieuw
    # exact dezelfde Spotify-ranking veroorzaakt.
    def v521_broad_catalog_title(value):
        text = str(value or '').strip()
        text = re.sub(
            r'\s*\(\s*(?:(?:live|remastered?|remaster|acoustic|studio|demo|instrumental|radio edit|single edit|club mix|extended mix|remix)(?:\s+(?:version|recording|mix|edit))?|(?:\d{4}\s+)?remaster)\s*\)\s*$',
            '', text, flags=re.IGNORECASE,
        ).strip()
        # Ook het veel voorkomende ' - Live' en ' - 2019 Remaster'.
        text = re.sub(
            r'\s+[-–—]\s+(?:(?:live|acoustic|demo|instrumental)(?:\s+version)?|(?:\d{4}\s+)?remaster(?:ed)?|(?:club|radio|extended)\s+mix)\s*$',
            '', text, flags=re.IGNORECASE,
        ).strip()
        return text or str(value or '').strip()

    def v521_distinct_search_terms(value):
        words = re.findall(r"[\w'’]+", value, flags=re.UNICODE)
        if len(words) >= 5:
            stop = {'the', 'a', 'an', 'of', 'and', 'or', 'was', 'has',
                    'is', 'are', 'were', 'been', 'to', 'in', 'on', 'at'}
            pruned = [word for word in words if word.casefold() not in stop]
            if len(pruned) >= 2:
                return ' '.join(pruned[:6])
        return value

    # v34: alternatieve query PAS bij de volgende sync-ronde.
    # Ook deze zoekpoging vraagt maximaal tien Spotify-resultaten.
    # Geen extra Spotify API-call in find_spotify_track().
    if search_variant == 1 and title_feature_artist:
        # v51.8: RadioBox kan de hoofdartiest en gast verwisselen.
        # Eén ALTERNATIEVE bestaande zoekpoging op de expliciet genoemde
        # gast, niet een extra Spotify-request. De uiteindelijke match
        # blijft beperkt tot een EXACTE gastcredit en exacte kerntitel.
        guest_query = " ".join(str(title_feature_artist).replace('"', ' ').split())
        query = " ".join(part for part in (guest_query, search_query_title) if part)
    elif search_variant == 1:
        # Exacte titel als gerichte track-filter; de artiest controleren
        # we achteraf in de bestaande strenge matcher.
        quoted_title = search_query_title.replace('"', ' ').strip()
        short_title = len(re.findall(r"[\w]+", quoted_title)) <= 2
        if short_title:
            # v51.7: poging 0 gebruikte bij ultrakorte titels al
            # artist:"..." track:"...". Dezelfde velden omdraaien
            # verandert de Spotify-filter niet en verspilt een poging.
            # Daarom is poging 1 nu een ongefilterde catalogusquery:
            # Spotify mag alternatieve credits en titelspelling ranken;
            # onze strenge lokale matcher valideert elke kandidaat.
            loose_artist = str(spotify_search_artist).replace('"', ' ').strip()
            loose_artist = loose_artist.translate(str.maketrans({
                'ø': 'o', 'Ø': 'O', 'æ': 'ae', 'Æ': 'Ae',
                'œ': 'oe', 'Œ': 'Oe', 'ß': 'ss',
            }))
            # v72: niet op één artist:-veld vastlopen wanneer Spotify
            # een samenwerking als twee artist-objects opslaat.
            # Volledige artiestnaam blijft een zachte zoekhint; de
            # uiteindelijke kandidaat krijgt een strenge creditcontrole.
            # v79: een track:-filter met losse letters kan de juiste opname
            # wegfilteren. Maak bij deze STRUCTURELE schrijfwijze een vrije
            # catalogusquery (de kandidaatvalidatie blijft strikt).
            is_spaced_letter_title = bool(re.fullmatch(
                r"[A-Za-z](?: [A-Za-z]){5,15}", quoted_title
            ))
            if is_spaced_letter_title:
                query = ' '.join(part for part in (loose_artist, f'"{quoted_title}"') if part)
            else:
                query = ' '.join(part for part in (f'track:"{quoted_title}"', loose_artist) if part)
        else:
            # Zoek met de artiest als ZACHTE hint en een brede kerntitel.
            # Een harde track:-filter op bronmetadata, bv. '(live)', sloot
            # echte Spotify-kandidaten onnodig uit.
            core_title = v521_broad_catalog_title(search_query_title)
            broad_title = v521_distinct_search_terms(core_title)
            loose_artist = str(spotify_search_artist).replace('"', ' ').strip()
            query = ' '.join(part for part in (loose_artist, broad_title) if part)
    elif search_variant == 2:
        # Gerichte artiestfilter, maar zonder verplichte versie-achtervoegsels
        # of mogelijk foutieve kleine functiewoorden in de bronmetadata.
        quoted_artist = str(spotify_search_artist).replace('"', ' ').strip()
        core_title = v521_broad_catalog_title(search_query_title)
        broad_title = v521_distinct_search_terms(core_title)
        query = f'artist:"{quoted_artist}" {broad_title}'

    # v217: derde poging op exact gerapporteerde mislukte bronparen:
    # volledige artiest en kerntitel als zachte phrase-hints, geen
    # field-filters. Spotify krijgt nooit een extra zoekaanvraag;
    # alle artiest-, titel-, versie- en regiocontroles blijven verplicht.
    _v217_query = v217_report_query(*v101_original_key, search_variant)
    if _v217_query:
        query = _v217_query
    elif search_variant == 2:
        # v223: exact uit rapporten voorgestelde EN gereviewde zoekhint.
        # Alleen dezelfde reeds geplande derde Search, NOOIT match-approval.
        _v223_query = v223_report_query(*v101_original_key, search_variant)
        if _v223_query:
            query = _v223_query

    # v79: do not prune spaced letters to six tokens.
    if search_variant == 1 and re.fullmatch(r"[A-Za-z](?: [A-Za-z]){5,15}", str(search_query_title)):
        query = f'{spotify_search_artist} "{search_query_title}"'

    # v208: vier eerder gerapporteerde missers hebben VERIFIEERBAAR
    # hetzelfde album op Spotify. Gebruik dat alleen als zoekhint,
    # enkel op eerste poging, ZONDER een extra Spotify-request.
    # De bestaande volledige kandidaatvalidatie blijft verplicht.
    if search_variant == 0:
        _v208_source_album_query = v208_report_query(artist, title)
        if _v208_source_album_query:
            query = _v208_source_album_query

    # v211: reguliere eerste zoekpoging mag het door de broneigenaar
    # bevestigde album gebruiken als extra zoekfilter. Geen extra Spotify
    # Search en geen enkele omzeiling van de strenge kandidaatvalidatie.
    if search_variant == 0:
        _v211_targeted_query = (v211_album_query(artist, title)
                                or v211_unconfirmed_search(artist, title))
        if _v211_targeted_query:
            query = _v211_targeted_query

    # v142d: eerste poging op Acoustic/Unplugged richten; bij geen match
    # probeert de bestaande retrylogica een bredere zoekopdracht later.
    v142_requested_acoustic = re.search(
        r"(?i)\b(acoustic|unplugged)\b", str(title or "")
    )
    if v142_requested_acoustic and search_variant == 0:
        qualifier = v142_requested_acoustic.group(1).lower()
        if not re.search(rf"(?i)\b{qualifier}\b", query):
            query = f"{query} {qualifier}"
        print(f"🎸 Eerst gericht zoeken naar {qualifier}.")

    # v81: exact geverifieerde cataloguslocator in plaats van nog een
    # vruchteloze Search. Maximaal één Spotify-opzoekactie per ronde;
    # de gemeenschappelijke kandidaatvalidatie hieronder blijft intact.
    catalog_id = v81_catalog_locator(*v101_original_key) or (v81_catalog_locator(*v88_radio_key) if v88_radio_key in {("casualties of cool", "flight"), ("manassas", "colorado"), ("jasmine.4.t & phoebe bridgers", "guy fawkes tesco dissociation")} else v81_catalog_locator(artist, title))
    catalog_reason = 'v81' if catalog_id else None
    if not catalog_id and search_variant == 0:
        catalog_id = v82_confirmed_locator(load_cache(), artist, title)
        if catalog_id:
            catalog_reason = 'v82'
    # v235: alleen de reeds geplande zoekquery veilig verbreden bij
    # afgebroken radiotitels; geen extra Spotify Search of match-autorisatie.
    if not catalog_id:
        query = v235_rescue_query(spotify_search_artist, search_title, query, search_variant)
        # Reuse an ALREADY scheduled later Search for confirmed album evidence.
        query = v255_catalog_album_query(*v101_original_key, search_variant) or query

        # v260: a *named* remix suffix (e.g. Strange Talk Remix) may
        # poison both later searches with a remixer not in Spotify's
        # ordinary recording. On variants 1/2 query ONLY the full core
        # song title + primary artist; never grant a match automatically.
        # The existing v243 artist/credits/base-title/edition guards still
        # determine whether any ordinary recording is acceptable.
        if search_variant >= 1:
            _v260_hint = original_search_hint(artist, title, spotify_search_artist)
            if _v260_hint:
                query = _v260_hint
                print(f"🎵 v260: alternatieve zoekbeurt op originele songtitel: {artist} — {title}")

    if not catalog_id and v261_requested and search_variant >= 1:
        core = v261_core.replace('"', ' ').strip()
        name = str(spotify_search_artist).replace('"', ' ').strip()
        query = f'artist:"{name}" track:"{core}"' if search_variant == 1 else f'{name} "{core}"'

    if search_variant >= 1 and catalog_id and matcher_state.get("request_kind") == "locator":
        # Only skip a locator actually tried and rejected for this queue item.
        # Preserve verified catalog lookups on standalone calls and old queues.
        catalog_id = None
        catalog_reason = None
    if not catalog_id and v263_family:
        query = v263.version_query(spotify_search_artist, v263_core, v263_label, search_variant) or query

    if not catalog_id and search_variant >= 1 and not v263_family:
        hint = v265.learned_name(load_cache(), primary_search_artist) or v264.artist_hint(load_cache(), primary_search_artist)
        query = v264.adaptive_query(matcher_state, hint or spotify_search_artist, title, query, search_variant)
    if not catalog_id and featured_bare_remix:
        query = v265.featured_remix_queries(artist, title, matcher_state, search_variant) or query
    elif (not catalog_id and search_variant == 2 and not v263_family
          and not v261_requested and not title_feature_artist
          and not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|instrumental|version|session|remaster\w*)\b", title, re.I)):
        # Last scheduled search: substantial title prefix may recover a typo.
        # The complete title is still independently validated below.
        prefix_words = search_title.split()
        if len(prefix_words) >= 4 and len("".join(prefix_words[:-1])) >= 10:
            query = f'{spotify_search_artist} {" ".join(prefix_words[:-1])}'
    if not catalog_id and not v263_family and not v261_requested and not featured_bare_remix and not trailing_feature_alias and search_variant >= 1:
        query = v265.search_rescue(hint or artist, search_title, matcher_state, query, search_variant)
    if not catalog_id and not featured_bare_remix and not trailing_feature_alias and not v263_family and not v261_requested:
        query = v265.semicolon_query(artist, search_title, matcher_state, search_variant) or query
    # Reapply explicit named-remix search rescue after generic query layers.
    # This is search-only: the existing complete-credit and version guards
    # still decide whether the ordinary recording is safe.
    if not catalog_id and search_variant >= 1 and not featured_bare_remix and not trailing_feature_alias and not v263_family and not v261_requested:
        _v268_original_hint = original_search_hint(artist, title, spotify_search_artist)
        if not _v268_original_hint and v272.named_mix_core(title):
            _v268_original_hint = f'{spotify_search_artist} "{v272.named_mix_core(title)}"'
        if _v268_original_hint:
            query = _v268_original_hint
    if not catalog_id and not featured_bare_remix and not trailing_feature_alias and not v263_family and not v261_requested:
        query = (v272.retry_query(artist, title, matcher_state, search_variant)
                 or v271.search_hint(artist, title, matcher_state, search_variant)
                 or v272.plain_search(artist, title, matcher_state, search_variant) or query)
    if not catalog_id:
        protected_query = bool(v263_family or v261_requested or featured_bare_remix or trailing_feature_alias or v265.semicolon_credits(artist) or re.search(r"\b(?:remix|mix|live|acoustic|demo|instrumental|edit|version|session)\b", title, re.I))
        query = v268.plan_query(matcher_state, query, [
            ("known_isrc", v268.known_recording_query(load_cache(), artist, title)),
            ("catalog_number", v268.catalog_number_query(spotify_search_artist, search_title)),
            ("artist_title", f'artist:"{spotify_search_artist}" track:"{search_title}"'),
            ("title_artist", f'"{search_title}" "{spotify_search_artist}"'),
            ("unquoted", f"{spotify_search_artist} {search_title}"),
        ], search_variant, protected=protected_query)
    else:
        matcher_state["strategy"] = "locator"
    if not catalog_id:
        if not protected_query:
            query = v273.plan(load_cache(), artist, title, matcher_state, search_variant) or query
            query = v272.avoid_repeat(matcher_state, query, [f"{spotify_search_artist} {search_title}", f"{search_title} {spotify_search_artist}", f'track:"{search_title}" {spotify_search_artist}'], search_variant)
        if not protected_query:
            query = v272.typography_queries(artist, search_title, matcher_state, search_variant) or query
        if search_variant >= 1 and v272.bare_live_core(title):
            _live_core = v272.bare_live_core(title).replace('"', " ")
            query = f'artist:"{spotify_search_artist}" track:"{_live_core}"' if search_variant == 1 else f'{spotify_search_artist} "{_live_core}"'
        elif search_variant >= 1 and len(search_title.split()) >= 5 and ":" in search_title and not protected_query:
            _prefix = search_title.split(":", 1)[0].strip().replace('"', " ")
            if len(_prefix) >= 5 and search_variant == 2:
                query = f'artist:"{spotify_search_artist}" {_prefix}'
        _recovery_query = v272.recovery_query(artist, title, matcher_state, search_variant)
        if _recovery_query and not v263_family and not v261_requested and not featured_bare_remix:
            query = _recovery_query
        # Final search-only rescue, after all competing planners. No extra API call.
        _v278_hint = v278_final_search_hint(artist, title, matcher_state, search_variant, protected=protected_query)
        if _v278_hint:
            query = _v278_hint
        _v294_mix_hint = v293.original_mix_query(artist, title, matcher_state, search_variant)
        _v293_hint = v293.query(artist, title, matcher_state, search_variant, protected_query)
        if _v293_hint and (not _v278_hint or v293.number_variant(title)):
            query = _v293_hint
            matcher_state["strategy"] = "v293_complete_credit_search"
        if _v294_mix_hint:
            query = _v294_mix_hint
            matcher_state["strategy"] = "v294_original_mix_retrieval"
        _v325_learning_cache = load_cache()  # reuse the existing album-hint cache read
        _v295_album_query = v295.album_query(_v325_learning_cache, artist, title, matcher_state, search_variant)
        if _v295_album_query:
            query = _v295_album_query
            matcher_state["strategy"] = "v295_observed_album_retrieval"
        _v297_index_query = v297.query(artist, title, matcher_state, search_variant)
        if _v297_index_query and not protected_query:
            query = _v297_index_query
        _v304_radio_query = v297.radio_query(artist, title, matcher_state, search_variant, protected_query)
        if _v304_radio_query and not _v295_album_query and not _v294_mix_hint:
            query = _v304_radio_query
            matcher_state["strategy"] = "v304_radio_metadata_retrieval"
        _v306_encoding_query = v297.encoding_query(artist, title, matcher_state, search_variant, protected_query)
        if _v306_encoding_query and not _v295_album_query and not _v294_mix_hint and not _v304_radio_query:
            query = _v306_encoding_query
            matcher_state["strategy"] = "v306_encoding_retrieval"
        _v310_release_query = (v297.radio_album_query(artist,_v329_album_info,matcher_state,search_variant)
                             or v297.release_query(artist, title, matcher_state, search_variant, protected_query))
        if _v310_release_query and not _v295_album_query:
            query = _v310_release_query
            matcher_state["strategy"] = "v310_release_retrieval"
        # Independent spelling evidence is only a fallback on an existing
        # retry. Never override a specific release/album/edition search.
        if not any((_v278_hint, _v294_mix_hint, _v293_hint, _v295_album_query,
                    _v297_index_query, _v304_radio_query, _v306_encoding_query,
                    _v310_release_query)):
            _v315_hint = v315.query(artist, title, matcher_state, search_variant, protected_query)
            if _v315_hint:
                query = _v315_hint
                matcher_state["strategy"] = "v315_independent_radio_spelling"
    # v279: try the requested new credit without an extra Spotify request.
    # Known historical songs also get a label-verified original album query.
    if not catalog_id and v101_original_key[0] == "lorelei" and not protected_query:
        _v279_album = V279_LORELEI_ALBUMS.get(v101_original_key[1])
        _v279_title = title.replace('"', ' ').strip()
        if search_variant == 0:
            query = f'artist:"Lorelei Salone" track:"{_v279_title}"'
        elif _v279_album and search_variant == 1:
            query = f'artist:"Lorelei" track:"{_v279_title}" album:"{_v279_album}"'
    # Final retry diversification: use the ACTUAL previous Spotify queries
    # (v264 records them after the response), not intermediate planner guesses.
    # Preserve the first search, catalog locators and all acceptance guards.
    if not catalog_id and search_variant >= 1:
        def _v292_query_key(value):
            value = " ".join(str(value or "").casefold().split())
            # Reversing two exact field filters is not a new search strategy.
            fields = re.findall(r'(?:artist|track):"[^"]+"', value)
            if len(fields) == 2 and not re.sub(r'(?:artist|track):"[^"]+"', '', value).strip():
                return " ".join(sorted(fields))
            return value

        _v292_seen = {_v292_query_key(q) for q in matcher_state.get("queries", [])}
        if _v292_query_key(query) in _v292_seen:
            _v292_a = " ".join(str(spotify_search_artist or artist).replace('"', ' ').split())
            # Protected editions retain their full source title in rescue searches.
            _v292_t = " ".join(str(title if protected_query else search_title).replace('"', ' ').split())
            _v292_options = [
                f'artist:"{_v292_a}" track:"{_v292_t}"',
                f'track:"{_v292_t}" {_v292_a}',
                f'"{_v292_t}" "{_v292_a}"',
                f'artist:"{_v292_a}" {_v292_t}',
                f'{_v292_a} {_v292_t}',
                f'{_v292_t} {_v292_a}',
            ] if _v292_a and _v292_t else []
            _v292_fresh = next((q for q in _v292_options if _v292_query_key(q) not in _v292_seen), None)
            if _v292_fresh:
                query = _v292_fresh
                matcher_state["strategy"] = "distinct_final_retry"
                print("🔎 v292: herhaalde zoekquery vervangen door een nieuwe strategie.")
    if not catalog_id:
        _v243_query_title = title
        if featured_bare_remix and v265.featured_remix_core(title):
            _v243_query_title = v265.featured_remix_core(title) + " (Remix)"
        _v243_last_query = v243_original_mix_query(primary_search_artist, _v243_query_title, matcher_state, search_variant)
        if _v243_last_query:
            query = _v243_last_query
            matcher_state["strategy"] = "v243_original_mix_last_resort"
    if not catalog_id:
        _v316_query = v316.query(spotify_search_artist, title, matcher_state, search_variant)
        if _v316_query:
            query = _v316_query
            matcher_state["strategy"] = "v316_remaster_core_search"
    _v327_query = None
    if (not catalog_id and not _v317_fallback and not v316.parts(title)
            and not v243_mix_parts(title) and not featured_bare_remix
            and not v297.is_ardor_instrumental(artist, title)):
        _v327_query = v327_version_query(spotify_search_artist, title, matcher_state, search_variant)
        if _v327_query:
            query = _v327_query
            matcher_state["strategy"] = "v327_ordinary_version_last_resort"
    if not catalog_id:
        _v330_hint = v297.dec30_query(artist,title,matcher_state,search_variant)
        if _v330_hint:
            query = _v330_hint
            matcher_state["strategy"] = "v330_independent_release_retrieval"
    # Online strategy selection operates only on the already planned,
    # generic retry Search. Never override specialized release/credit/version
    # hints or create another API call. The same candidate guards run below.
    if (not catalog_id and search_variant >= 1 and not protected_query
            and not _v316_query and not _v327_query and not _v317_fallback
            and not v297.dec25_retry_relevant(artist, title)
            and not v297.dec30_retry_relevant(artist, title)
            and not any((_v278_hint, _v294_mix_hint, _v293_hint,
                         _v295_album_query, _v297_index_query, _v304_radio_query,
                         _v306_encoding_query, _v310_release_query))
            and not locals().get("_v315_hint")
            and v101_original_key[0] != "lorelei"):
        _v325_query = v264.learned_retry_query(
            _v325_learning_cache, matcher_state, spotify_search_artist, title,
            query, search_variant, protected_query)
        if _v325_query:
            query = _v325_query
            matcher_state["strategy"] = "v325_bounded_learning"
    if _v317_fallback:
        # Keep the existing single-request budget and explicit full-title
        # validation. Do not use a locator learned for the reverse track.
        catalog_id = None
        query = f'artist:"Amenra" track:"{v317.NORMAL}"'
        matcher_state["strategy"] = "v317_owner_normal_title_fallback"
    matcher_state["request_kind"] = "locator" if catalog_id else "search"
    if catalog_id:
        print(f"📀 {catalog_reason} cataloguscontrole: {artist} — {title} (geen Search nodig; volledige validatie)")
        catalog_track = spotify_request(
            "GET", f"/tracks/{catalog_id}", params={"market": "from_token"}
        )
        data = {"tracks": {"items": [catalog_track] if isinstance(catalog_track, dict)
                                           and catalog_track.get("id") == catalog_id else []}}
    else:
        data = spotify_request(
            "GET",
            "/search",
            params={
            "q": query,
            "type": "track",
            "limit": 10,
            # Spotify bepaalt de afspeelbaarheid voor het land van de
            # ingelogde gebruiker. Geen hardcoded BE of extra HTTP-call.
            "market": "from_token",
            }
        )

    if not catalog_id:
        # Remember only the final query that was actually executed and
        # answered, not intermediate plans from the recovery strategies.
        v272.remember_query(matcher_state, query)

    items = data.get(
        "tracks",
        {}
    ).get(
        "items",
        []
    )

    if _v317_relevant and not _v317_fallback:
        v317.observe_primary(matcher_state, search_variant, items)

    matcher_state["replay_items"] = v269.snapshot_candidates(items)
    matcher_state["replay_query"] = query
    v264.remember_candidates(matcher_state, items, artist, title, query)
    matcher_state["reason"] = v263.diagnostic(items, artist, title)

    # ---------------------------------------------------------
    # ALGEMENE STRUCTURELE SEARCH-RESCUE
    # ---------------------------------------------------------
    # De eerste Spotify Search blijft breed en goedkoop. Alleen wanneer de
    # top-10 geen kandidaat bevat die zowel qua artiest als qua titelvorm
    # plausibel is, doen we maximaal EEN extra gerichte Search.
    #
    # Die rescue is bedoeld voor catalogus-vormverschillen, niet voor fuzzy
    # gokken. Voorbeelden:
    #   Speyside <-> S P E Y S I D E
    #   Yemanja  <-> Iemanja
    #   veelgebruikte titel + juiste artiest (Holding on to You)
    #
    # De uiteindelijke kandidaatselectie hieronder blijft onaangeraakt en
    # controleert nog steeds streng artiest, kerntitel, versie en ambiguiteit.
    def search_identity(value):
        raw = str(value or "").casefold().replace("’", "'")
        raw = unicodedata.normalize("NFKD", raw)
        raw = "".join(
            char for char in raw
            if not unicodedata.combining(char)
        )
        return "".join(char for char in raw if char.isalnum())

    def search_words(value):
        raw = str(value or "").casefold().replace("’", "'")
        raw = unicodedata.normalize("NFKD", raw)
        raw = "".join(
            char for char in raw
            if not unicodedata.combining(char)
        )
        raw = re.sub(r"[^a-z0-9']+", " ", raw)
        return [part for part in raw.split() if part]

    def search_title_structural_equivalent(left, right):
        left_id = search_identity(left)
        right_id = search_identity(right)
        if left_id and left_id == right_id:
            return True

        left_words = search_words(left)
        right_words = search_words(right)
        if left_words == right_words and left_words:
            return True

        # Eén optioneel "the" mag ontbreken.
        if abs(len(left_words) - len(right_words)) == 1:
            longer, shorter = (
                (left_words, right_words)
                if len(left_words) > len(right_words)
                else (right_words, left_words)
            )
            for i, token in enumerate(longer):
                if token == "the" and longer[:i] + longer[i + 1:] == shorter:
                    return True

        # Veilige AKA-catalogustitel: één kant mag exact één van de
        # twee volledige titeldelen zijn. Geen losse substring-match.
        for full_words, short_words in ((left_words, right_words), (right_words, left_words)):
            if "aka" in full_words and short_words:
                aka_index = full_words.index("aka")
                before = full_words[:aka_index]
                after = full_words[aka_index + 1:]
                if short_words == before or short_words == after:
                    return True

        # Eén veilig voorzetsel vooraan, bv. My Secret Life / In My Secret Life.
        if abs(len(left_words) - len(right_words)) == 1:
            longer, shorter = (
                (left_words, right_words)
                if len(left_words) > len(right_words)
                else (right_words, left_words)
            )
            if (
                len(shorter) >= 3
                and longer[0] in {"in", "on", "at", "from", "to"}
                and longer[1:] == shorter
            ):
                return True

        # Zeer smalle Y/I/J-transliteratie aan het begin van één lang woord.
        if (
            len(left_words) == 1
            and len(right_words) == 1
            and len(left_id) >= 6
            and len(left_id) == len(right_id)
            and left_id[1:] == right_id[1:]
            and left_id[:1] != right_id[:1]
            and {left_id[:1], right_id[:1]} <= {"y", "i", "j"}
        ):
            return True

        return False

    def search_artist_plausible(item):
        candidate_names = [
            str(obj.get("name", ""))
            for obj in item.get("artists", [])
            if obj.get("name")
        ]
        if not candidate_names:
            return False

        wanted_names = {
            str(primary_search_artist or ""),
            str(spotify_search_artist or ""),
        }
        wanted_names.update(str(alias) for alias in search_artist_aliases)

        wanted_ids = {search_identity(name) for name in wanted_names if name}
        candidate_ids = {search_identity(name) for name in candidate_names if name}

        # Ook de gecombineerde officiële Spotify-artist objects meenemen.
        if len(candidate_names) > 1:
            candidate_ids.add(search_identity(" and ".join(candidate_names)))

        # Metadata van sommige Spotify-artiesten schrijft een solist uit
        # als '[solist] and/with [band]'. Dit geeft uitsluitend toestemming
        # om de kandidaat inhoudelijk te beoordelen; de titel-/versiecontrole
        # hieronder blijft beslissend.
        if any(
            candidate.startswith(wanted + connector)
            and len(candidate) > len(wanted + connector) + 2
            for wanted in wanted_ids if len(wanted.split()) >= 2
            for candidate in candidate_ids
            for connector in (' and ', ' with ')
        ):
            return True

        for wanted_id in wanted_ids:
            if not wanted_id:
                continue
            for candidate_id in candidate_ids:
                if not candidate_id:
                    continue
                if wanted_id == candidate_id:
                    return True
                # Alleen om te beslissen OF een rescue nodig is; dit accepteert
                # zelf nooit een track. Houd deze drempel bewust zeer hoog:
                # een middelmatige artiestgelijkenis mag de gerichte rescue
                # niet blokkeren.
                if SequenceMatcher(None, wanted_id, candidate_id).ratio() >= 0.985:
                    return True
        return False

    def search_version_hint(value):
        """Versieclassificatie voor rescue-gating; bekijk alle suffixsegmenten."""
        raw = str(value or "").casefold().replace("–", "-").replace("—", "-")
        segments = re.findall(r"\(([^()]*)\)", raw)
        dash_parts = re.split(r"\s+-\s+", raw)
        if len(dash_parts) > 1:
            segments.extend(dash_parts[1:])
        suffix = " | ".join(part.strip() for part in segments if part.strip())
        if not suffix:
            return None
        checks = (
            ("live", r"\blive\b"),
            ("acoustic", r"\bacoustic\b"),
            ("remix", r"\bremix\b"),
            ("mix", r"\bmix\b"),
            ("demo", r"\bdemo\b"),
            ("instrumental", r"\binstrumental\b"),
            ("arrangement", r"\b(?:arr\.?|arranged)\s+(?:for|by)\b"),
            ("edit", r"\b(?:radio\s+)?edit\b"),
            ("alternate", r"\b(?:alternate|alternative)\b"),
            ("unplugged", r"\bunplugged\b"),
            ("stripped", r"\bstripped\b"),
            ("session", r"\bsession\b"),
            ("remaster", r"\bremaster(?:ed)?\b"),
            ("named version", r"\b\w[\w -]*\s+version\b"),
        )
        for family, pattern in checks:
            if re.search(pattern, suffix):
                return family
        return None

    wanted_search_version = search_version_hint(title)
    hard_search_alternatives = {
        "live", "acoustic", "remix", "mix", "demo", "instrumental",
        "alternate", "unplugged", "stripped", "session", "arrangement",
        "named version",
    }

    def first_search_candidate_blocks_rescue(item):
        if not search_artist_plausible(item):
            return False
        if not search_title_structural_equivalent(search_title, item.get("name", "")):
            return False

        candidate_version = search_version_hint(item.get("name", ""))
        if wanted_search_version:
            # Expliciet gevraagde versie: alleen dezelfde familie is een echte
            # reden om de rescue over te slaan.
            return candidate_version == wanted_search_version

        # Gewone RadioBox-titel: live/remix/etc. mag nooit verhinderen dat we
        # nog naar een gewone/remaster-opname zoeken.
        if candidate_version in hard_search_alternatives:
            return False
        return True

    first_search_has_plausible_match = any(
        first_search_candidate_blocks_rescue(item)
        for item in items
    )

    if False and not first_search_has_plausible_match:  # One Spotify Search per call, hard limit
        title_words_for_rescue = search_words(search_query_title)
        title_id_for_rescue = search_identity(search_query_title)
        rescue_title = search_query_title
        rescue_reason = "focused artist+track"

        # Lange enkelwoordtitels krijgen een structurele catalogusvariant.
        if (
            len(title_words_for_rescue) == 1
            and 6 <= len(title_id_for_rescue) <= 24
        ):
            first = title_id_for_rescue[:1]
            transliteration_map = {"y": "i", "j": "i", "i": "y"}
            if first in transliteration_map:
                rescue_title = (
                    transliteration_map[first]
                    + title_id_for_rescue[1:]
                )
                rescue_reason = "initial transliteration"
            else:
                rescue_title = " ".join(title_id_for_rescue.upper())
                rescue_reason = "spaced-letter title"

        # Spotify ondersteunt artist: en track: als officiële Search-filters.
        # We gebruiken die alleen als tweede kans; de eerste brede Search
        # blijft nodig voor aliases, projectcredits en afwijkende metadata.
        rescue_artist = str(spotify_search_artist or primary_search_artist or "").strip()

        # Meerwoordige field-values quoten zodat Spotify de volledige titel
        # en artiest als één zoekwaarde behandelt.
        def spotify_search_quote(value):
            value = str(value or "").replace('"', ' ').strip()
            return f'"{value}"' if value else ""

        rescue_query = " ".join(
            part for part in (
                f"track:{spotify_search_quote(rescue_title)}" if rescue_title else "",
                f"artist:{spotify_search_quote(rescue_artist)}" if rescue_artist else "",
            )
            if part
        )

        if rescue_query and rescue_query != query:
            rescue_data = spotify_request(
                "GET",
                "/search",
                params={
                    "q": rescue_query,
                    "type": "track",
                    "limit": 10,
                    "market": "from_token",
                }
            )

            rescue_items = rescue_data.get(
                "tracks",
                {}
            ).get(
                "items",
                []
            )

            seen_item_ids = {
                item.get("id")
                for item in items
                if item.get("id")
            }
            for rescue_item in rescue_items:
                rescue_id = rescue_item.get("id")
                if rescue_id and rescue_id in seen_item_ids:
                    continue
                items.append(rescue_item)
                if rescue_id:
                    seen_item_ids.add(rescue_id)

            print(
                "🧪 Spotify structurele rescue-query "
                f"({rescue_reason}): {rescue_query}"
            )

    def normalize(value):
        value = str(value or "").lower().strip()

        # NFKD zet ø, ł en ß niet om naar hun gebruikelijke ASCII-vorm.
        # Vóór accentverwijdering veilig translitereren voor metadata-matches.
        value = value.translate(str.maketrans({
            "ø": "o", "ł": "l", "đ": "d", "ð": "d",
            "þ": "th", "æ": "ae", "œ": "oe", "ß": "ss",
        }))

        value = unicodedata.normalize(
            "NFKD",
            value
        )

        value = "".join(
            char
            for char in value
            if not unicodedata.combining(char)
        )

        value = value.replace("’", "'").replace("ʻ", "'").replace("ʼ", "'")
        value = value.replace("–", "-")
        value = value.replace("—", "-")
        value = value.replace("+", " ")

        # Catalogi wisselen vaak tussen "&" en "and".  Behandel die
        # schrijfwijzen als gelijk zonder artiestennamen op te splitsen.
        value = re.sub(r"\s*&\s*", " and ", value)

        # Spotify gebruikt soms gestileerde tekens in titels
        # die door de radiofeed als vraagtekens binnenkomen.
        #
        # Voorbeeld:
        #   RadioBox : 22 (over s??n)
        #   Spotify  : 22 (OVER S∞N)
        #
        # Alleen een dubbele ?? tussen letters wordt behandeld
        # als de gestileerde "oo"-klank. Losse vraagtekens
        # blijven onaangeroerd.
        value = re.sub(
            r"(?<=[a-z])\?\?(?=[a-z])",
            "oo",
            value
        )

        # Het Spotify-symbool ∞ wordt in "S∞N" gebruikt
        # als gestileerde "oo".
        # v87: S∞∞N is gestileerd als SOON; niet twee keer 'oo'.
        # Uitsluitend deze woordvorm, geen algemene fuzzy-versoepeling.
        value = re.sub(r"\bs∞∞n\b", "soon", value)
        value = value.replace("∞", "oo")

        for char in [
            ".", ",", "(", ")", "[", "]",
            "{", "}", "_"
        ]:
            value = value.replace(char, " ")

        return " ".join(value.split())

    def compact(value):
        return "".join(
            normalize(value).split()
        )

    def title_compact(value):
        """
        Compacte titelvergelijking.

        Naast gewone spaties worden ook gespatieerde lettertitels
        gelijkgetrokken:
        "Speyside" <-> "S P E Y S I D E"

        Nummeraanduidingen in titels worden gecontroleerd gelijkgetrokken:
        "nø2", "no. 2", "no 2" en "#2" -> "no2"

        Alleen voor titels; artiestennamen blijven onaangeraakt.
        """
        normalized = normalize(value)

        # Gestileerde ø gelijkstellen aan gewone "o"
        # voor titelvergelijking, bv. "Waltz nø2".
        normalized = normalized.replace("ø", "o")

        # Veilige, algemene spreektaalvarianten die catalogi vaak
        # verschillend uitschrijven.
        phrase_equivalents = (
            (r"\bgotta\b", "got to"),
            (r"\bwanna\b", "want to"),
            (r"\bgonna\b", "going to"),
            (r"\bkinda\b", "kind of"),
            (r"\boutta\b", "out of"),
        )
        for pattern, replacement in phrase_equivalents:
            normalized = re.sub(pattern, replacement, normalized)

        # v51: uitspraak/valutaspelling. De volledige hoeveelheidswaarde moet
        # identiek zijn; dit is geen vrije fuzzy titelovereenkomst.
        normalized = re.sub(r"\b(?:a|one)\s+million\s+dollars?\b", "1000000", normalized)
        normalized = re.sub(r"\$\s*1\s+000\s+000\b", "1000000", normalized)

        # Apostrofverschillen zijn voor titelidentiteit niet betekenisdragend.
        # Dont <-> Don't en Cello Song <-> 'Cello Song.
        normalized = normalized.replace("'", "")

        # Catalogus-/deelnummering veilig gelijkzetten, maar alleen achter
        # een duidelijke marker: Part II <-> Part 2, Vol. Two <-> Volume 2.
        number_words = {
            "one": "1", "two": "2", "three": "3", "four": "4",
            "five": "5", "six": "6", "seven": "7", "eight": "8",
            "nine": "9", "ten": "10",
            "i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5",
            "vi": "6", "vii": "7", "viii": "8", "ix": "9", "x": "10",
        }

        def canonical_catalog_number(match):
            marker = match.group(1).lower()
            raw_number = match.group(2).lower()
            number = number_words.get(raw_number, raw_number)
            if marker in {"pt", "part"}:
                marker = "part"
            elif marker in {"vol", "volume"}:
                marker = "volume"
            else:
                marker = "no"
            return f"{marker} {number}"

        normalized = re.sub(
            r"\b(pt|part|vol|volume|no|number)\.?\s*"
            r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|"
            r"i|ii|iii|iv|v|vi|vii|viii|ix|x)\b",
            canonical_catalog_number,
            normalized,
        )

        # Trek gecontroleerde nummernotaties gelijk:
        # "no 2", "no2", "#2" -> "no2"
        normalized = re.sub(
            r"\bno\s*(\d+)\b",
            r"no\1",
            normalized
        )

        normalized = re.sub(
            r"#\s*(\d+)\b",
            r"no\1",
            normalized
        )

        # Spotify kan een structureel deelnummer voor de titel zetten:
        #
        #   Part One - Homecoming
        #   Part 1 - Homecoming
        #
        # RadioBox kan alleen "Homecoming" tonen.
        #
        # Alleen een duidelijk "Part <nummer> -" prefix verwijderen.
        normalized = re.sub(
            r"^part\s+(?:one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s*[-:]\s*",
            "",
            normalized,
            flags=re.IGNORECASE
        ).strip()

        # Gecontroleerde titelvariant:
        # "Waltz nø2"
        # "Waltz No. 2"
        # "Waltz, NO. 2 (XO)"
        # "Waltz #2 (XO)"
        if re.fullmatch(
            r"waltz\s+no2(?:\s+xo)?",
            normalized
        ):
            normalized = "waltz no2"

        compacted = re.sub(r"[^\w]+", "", normalized, flags=re.UNICODE)

        parts = normalized.split()

        if len(parts) >= 3 and all(
            len(part) == 1 and part.isalnum()
            for part in parts
        ):
            return "".join(parts)

        return compacted

    def artist_parts(value):
        value = normalize(value)

        # &, "and" en komma's kunnen deel uitmaken van
        # één officiële artiestennaam:
        #
        # Nick Cave & The Bad Seeds
        # Angus & Julia Stone
        # Crosby, Stills & Nash
        # Emerson, Lake & Palmer
        #
        # Alleen expliciete feature-markers splitsen.
        parts = re.split(
            r"\s+(?:feat\.?|ft\.?|featuring|w/)\s+",
            value
        )

        # v240: only within explicitly marked feat/ft/featuring/w/ metadata,
        # two complete guest names joined by '&' must BOTH be present as
        # Spotify artist objects. Never split a primary band's own name.
        if len(parts) > 1:
            expanded = [parts[0]]
            for credit in parts[1:]:
                guests = v240_dual_feature(credit)
                if guests:
                    expanded.extend(guests)
                else:
                    expanded.append(credit)
            parts = expanded
        return [part.strip() for part in parts if part.strip()]

    def title_identity(value):
        """
        Zeer conservatieve titelidentiteit voor catalogusverschillen.

        Alleen vormverschillen worden gelijkgetrokken, nooit betekenis:
        - 12-17-12 / 12/17/12 / 12.17.12
        - Head ... - Road ... / Head .../Road ...
        - 'Cello Song / Cello Song
        - No. 2 / #2 (via title_compact)
        """
        value = normalize(value)
        value = value.lstrip("'\"` ")

        # Datumachtige cijfergroepen: separator is niet betekenisvol.
        value = re.sub(r"(?<=\d)[./-](?=\d)", "", value)

        # Duidelijke titel-separatoren. Alleen een koppelteken met
        # omliggende spaties wordt behandeld als separator; interne
        # woordkoppelteken blijven intact.
        value = re.sub(r"\s+/\s+|\s+-\s+", " ", value)
        value = re.sub(r"\s*/\s*", " ", value)

        return title_compact(value)

    def title_tokens_without_optional_the(value):
        value = normalize(value).lstrip("'\"` ")
        value = value.replace("'", "")
        value = re.sub(r"(?<=\d)[./-](?=\d)", "", value)
        value = re.sub(r"\s+/\s+|\s+-\s+", " ", value)
        value = re.sub(r"\s*/\s*", " ", value)
        return [token for token in value.split() if token]

    def optional_the_equivalent(left, right):
        left_tokens = title_tokens_without_optional_the(left)
        right_tokens = title_tokens_without_optional_the(right)
        # v201: lege/alleen-interpunctie titels zijn nooit een identiteit.
        if not left_tokens or not right_tokens:
            return False
        if left_tokens == right_tokens:
            return True

        # Hoogstens één los "the" mag aan één kant ontbreken.
        if abs(len(left_tokens) - len(right_tokens)) != 1:
            return False

        longer, shorter = (left_tokens, right_tokens) if len(left_tokens) > len(right_tokens) else (right_tokens, left_tokens)
        for i, token in enumerate(longer):
            if token == "the" and longer[:i] + longer[i + 1:] == shorter:
                return True
        return False

    def aka_title_equivalent(left, right):
        """Veilige catalogusvariant: "A aka B" <-> exact A of exact B."""
        left_norm = normalize(left).strip()
        right_norm = normalize(right).strip()

        def split_aka(value):
            parts = re.split(r"\s+aka\s+", value, maxsplit=1, flags=re.IGNORECASE)
            if len(parts) != 2:
                return None
            first, second = (part.strip() for part in parts)
            return (first, second) if first and second else None

        for full, short in ((left_norm, right_norm), (right_norm, left_norm)):
            aka_parts = split_aka(full)
            if not aka_parts:
                continue
            short_id = title_identity(short)
            if short_id and short_id in {title_identity(aka_parts[0]), title_identity(aka_parts[1])}:
                return True
        return False


    def leading_preposition_equivalent(left, right):
        """
        Zeer beperkte rescue voor één ontbrekend kort voorzetsel vooraan.

        Voorbeeld: "My Secret Life" <-> "In My Secret Life".
        Alleen geldig als:
        - één titel exact één extra eerste woord heeft;
        - dat woord een kort voorzetsel is;
        - de resterende woorden exact gelijk zijn;
        - de kortere titel minstens 3 woorden bevat.

        De caller vereist daarnaast een exacte primaire artiestmatch.
        """
        left_tokens = title_tokens_without_optional_the(left)
        right_tokens = title_tokens_without_optional_the(right)

        if len(left_tokens) == len(right_tokens):
            return False

        longer, shorter = (
            (left_tokens, right_tokens)
            if len(left_tokens) > len(right_tokens)
            else (right_tokens, left_tokens)
        )

        if len(shorter) < 3 or len(longer) != len(shorter) + 1:
            return False

        safe_prefixes = {"in", "on", "at", "from", "to"}
        return longer[0] in safe_prefixes and longer[1:] == shorter

    def initial_transliteration_equivalent(left, right):
        """
        Zeer smalle transliteratie-rescue voor lange éénwoordtitels.

        Sommige catalogi wisselen een beginnende Y/I/J terwijl de rest van
        de naam exact gelijk blijft, bv. Yemanja <-> Iemanja. We staan dit
        alleen toe als:
        - beide titels uit precies één woord bestaan;
        - het woord minstens 6 letters lang is;
        - alleen de eerste letter verschilt;
        - beide beginletters uit de transliteratieset Y/I/J komen.

        De normale artiestcontrole blijft volledig actief.
        """
        left_value = title_identity(left)
        right_value = title_identity(right)

        if not left_value or not right_value:
            return False
        if " " in normalize(left).strip() or " " in normalize(right).strip():
            return False
        if len(left_value) < 6 or len(left_value) != len(right_value):
            return False
        if left_value[1:] != right_value[1:]:
            return False
        if left_value[0] == right_value[0]:
            return False

        return {left_value[0], right_value[0]} <= {"y", "i", "j"}

    def version_family(value):
        """Classificeer duidelijke versie-segmenten met semantische prioriteit."""
        raw = str(value or "").strip().lower()
        raw = raw.replace("–", "-").replace("—", "-")
        raw = raw.replace("’", "'")  # typografische apostrof in versienaam

        # Een Spotify-titel kan meerdere versie-segmenten combineren, bv.
        # "Treetop Flyer (Live) - Remastered". Bekijk daarom ALLE duidelijke
        # haakjes- en dashsegmenten, niet alleen het allerlaatste suffix.
        suffixes = re.findall(r"\(([^()]*)\)", raw)
        dash_parts = re.split(r"\s+-\s+", raw)
        if len(dash_parts) > 1:
            suffixes.extend(dash_parts[1:])

        context = " | ".join(part.strip() for part in suffixes if part.strip())
        if not context:
            return None

        # Meest betekenisvolle opnamefamilie eerst. Een live-remaster blijft
        # dus live; remaster beschrijft alleen de mastering, niet de uitvoering.
        if re.search(r"\blive\b", context): return "live"
        if re.search(r"\bacoustic\b", context): return "acoustic"
        if re.search(r"\bremix\b", context): return "remix"
        if re.search(r"\bmix\b", context): return "mix"
        if re.search(r"\bdemo\b", context): return "demo"
        if re.search(r"\binstrumental\b", context): return "instrumental"
        if re.search(r"\breprise\b", context): return "reprise"
        if re.search(r"\balternate|alternative\b", context): return "alternate"
        if re.search(r"\bspotify\s+singles?\b", context): return "spotify singles"
        if re.search(r"\bunplugged\b", context): return "unplugged"
        if re.search(r"\bstripped\b", context): return "stripped"
        if re.search(r"\bsession\b", context): return "session"
        if re.search(r"\b(?:alternate\s+)?take\s*\d*\b", context): return "take"
        if re.search(r"\bmono\b", context): return "mono"
        if re.search(r"\bstereo\b", context): return "stereo"
        if re.search(r"\bextended\b", context): return "extended"
        if re.search(r"\bpiano\s+version\b", context): return "piano version"
        if re.search(r"\borchestral\s+version\b", context): return "orchestral version"
        if re.search(r"\b(?:arr\.?|arranged|arrangement)\s+(?:for|by)\b", context): return "arrangement"
        if re.search(r"\b(?:re[- ]?record(?:ed|ing)?|taylor'?s\s+version)\b", context): return "re-recorded"
        if re.search(r"\bsped\s*up\b", context): return "sped up"
        if re.search(r"\bslowed(?:\s*\+?\s*reverb)?\b", context): return "slowed"
        if re.search(r"\bnightcore\b", context): return "nightcore"
        if re.search(r"\bkaraoke\b", context): return "karaoke"
        if re.search(r"\b(?:ep\s+version|ep\s+edit)\b", context): return "ep version"
        if re.search(r"\bradio\s+edit\b", context): return "edit"
        if re.search(r"\bedit\b", context): return "edit"
        if re.search(r"\bbonus\s+track\b", context): return "bonus track"
        if re.search(r"\b(?:radio|single|album)\s+mix\b", context): return "mix"
        if re.search(r"\bsingle\s+version\b", context): return "single version"
        if re.search(r"\balbum\s+version\b", context): return "album version"
        if re.search(r"\boriginal\s+version\b", context): return "original version"
        if re.search(r"\bremaster(?:ed)?\b", context): return "remaster"
        if re.search(r"\b(?:deluxe|anniversary|original|standard)\s+(?:edition|version)\b", context): return "edition"
        if re.search(r"\bversion\b", context):
            # Alleen exact "Version" is neutraal. Benoemde varianten zoals
            # "Mfp Version" / "Then Again Version" blijven apart en lager.
            version_parts = [part for part in suffixes if re.search(r"\bversion\b", part)]
            if any(re.fullmatch(r"\s*version\s*", part) for part in version_parts):
                return "version"
            return "named version"
        return None

    def requested_version(value):
        """
        Bepaal welke bekende versie-aanduiding aan het einde
        van een titel staat.

        Voorbeelden:
        - "(live)" -> "live"
        - "- Live at the BBC" -> "live"
        - "(acoustic)" -> "acoustic"
        - "- Acoustic Version" -> "acoustic"
        - "(remix)" -> "remix"
        - "- Radio Edit" -> "radio edit"

        Bekende varianten zoals "Short Reprise" worden herkend.
        """
        raw_value = str(value or "").strip()

        family = version_family(raw_value)
        if family:
            return family

        version_pattern = re.compile(
            r"""
            (?:\s*[-(]\s*)
            (
                live
                |remaster(?:ed)?
                |remix
                |radio\s+edit
                |edit
                |acoustic
                |demo
                |instrumental
                |reprise
                |short\s+reprise
                |alternate(?:\s+version)?
                |version
                |spotify\s+singles
                |unplugged
                |stripped
                |session
                |(?:alternate\s+)?take\s*\d*
                |mono
                |stereo
                |extended
                |(?:arr\.?|arranged)\s+(?:for|by)\s+[^)]*
                |(?:arr\.?|arranged)\s+(?:for|by)\s+.*
                |piano\s+version
                |orchestral\s+version
                |re[- ]?record(?:ed|ing)?
                |taylor'?s\s+version
                |sped\s*up
                |slowed(?:\s*\+?\s*reverb)?
                |nightcore
                |karaoke
                |single\s+version
                |album\s+version
                |original\s+version
                |deluxe\s+version
                |bonus\s+track
            )
            (?:\s+[^)]*)?
            \s*\)?\s*$
            """,
            re.IGNORECASE | re.VERBOSE
        )

        match = version_pattern.search(raw_value)

        if not match:
            return None

        return match.group(1).lower().strip()


    def spotify_candidate_version(item):
        """Versiefamilie uit tracktitel, met zeer veilige album-context fallback."""
        track_family = requested_version(item.get("name", ""))
        if track_family:
            return track_family

        album_raw = str((item.get("album") or {}).get("name", "") or "").strip().casefold()
        if not album_raw:
            return None

        # Albumcontext alleen gebruiken bij ondubbelzinnige cataloguslabels.
        # Een album als "Live Through This" is dus GEEN live-signaal.
        album_checks = (
            ("live", r"^(?:live\s*$|live\s+(?:at|from|in|on)\b|.*\blive\s+(?:at|from|in|on)\b)"),
            ("acoustic", r"\bacoustic\s+(?:sessions?|versions?)\b"),
            ("remix", r"\b(?:the\s+)?remixes\b|\bremix\s+(?:album|collection)\b"),
            ("demo", r"\b(?:demos?|demo\s+sessions?)\b"),
            ("instrumental", r"\binstrumental\s+(?:versions?|album)\b"),
            ("karaoke", r"\bkaraoke\s+(?:versions?|album)\b"),
            ("unplugged", r"\bunplugged\b"),
            ("stripped", r"\bstripped\s+(?:sessions?|versions?)\b"),
        )
        for family, pattern in album_checks:
            if re.search(pattern, album_raw, flags=re.IGNORECASE):
                return family
        return None


    def title_base(value):
        """
        Verwijder bekende versie-/credit-aanduidingen van een titel.

        RadioBox en Spotify plaatsen featuring-credits, catalogusversies
        en "From The Vault" niet altijd in hetzelfde veld.
        """
        raw_value = str(value or "").strip()

        # Verklarende prefix:
        # "(Looking For) The Heart Of Saturday Night"
        # -> "The Heart Of Saturday Night".
        leading_context = re.match(
            r"^\(([^()]{1,40})\)\s+(.+)$",
            raw_value
        )
        if leading_context:
            context = leading_context.group(1)
            if not re.search(
                r"\b(?:live|remix|mix|acoustic|demo|edit|version|remaster)\b",
                context,
                flags=re.IGNORECASE
            ):
                raw_value = leading_context.group(2).strip()

        # Benoemde Spotify "Cut" is een catalogussuffix; de naam van de
        # variant wordt hierboven apart streng gecontroleerd.
        raw_value = re.sub(
            r"\s+-\s+[^-()]+?\s+cut\s*$",
            "",
            raw_value,
            flags=re.IGNORECASE
        ).strip()

        # Duidelijke RadioBox credit-/contexthaakjes horen niet bij de titel.
        raw_value = re.sub(
            r"\s*\((?=[^)]*(?:=|\b(?:vocals?|guitar|bass|drums?|piano|keys?|harmony|theme|theme song|soundtrack)\b))[^)]*\)\s*$",
            "",
            raw_value,
            flags=re.IGNORECASE
        ).strip()

        # v71: '(with Cat Power)' is een credit, geen uitvoeringsversie.
        raw_value = re.sub(r'\s*\(with\s+[^()]+\)\s*$', '', raw_value,
                           flags=re.IGNORECASE)

        # Featuring-credit in de officiële Spotify-titel hoort niet bij
        # de muzikale kerntitel; de artiestenmetadata wordt apart getest.
        raw_value = re.sub(
            r"\s*\((?:feat\.?|ft\.?|featuring)\s+[^)]*\)",
            "",
            raw_value,
            flags=re.IGNORECASE
        )

        # v98: EP-aanduiding met een extra EP-naam ('Up Home EP version')
        # is dezelfde familie, zonder de genoemde EP-naam als een andere
        # song te behandelen. Versiecontrole blijft verplicht.
        raw_value = re.sub(
            r'(?i)\s*(?:-\s*)?\([^()]*\bep\s+version\)\s*$',
            '', raw_value
        ).strip()
        raw_value = re.sub(
            r'(?i)\s+-\s+[^-()]*\bep\s+version\s*$',
            '', raw_value
        ).strip()

        # Cataloguslabels die dezelfde opname/titel beschrijven.
        raw_value = re.sub(
            r"\s*\((?:[^)]*?\s+version|from\s+the\s+vault)\)",
            "",
            raw_value,
            flags=re.IGNORECASE
        )

        # Algemene versie-suffix: als een duidelijk afgescheiden laatste
        # segment door version_family() als versie wordt herkend, haal alleen
        # dat segment van de kerntitel af. Dit dekt bv. "Bright-Side Mix",
        # "Mandolin / Guitar Mix" en "Live at ..." zonder vrije fuzzy.
        if version_family(raw_value):
            if re.search(r"\s+-\s+[^()]+$", raw_value):
                raw_value = re.sub(r"\s+-\s+[^()]+$", "", raw_value).strip()
            elif re.search(r"\s*\([^()]+\)\s*$", raw_value):
                raw_value = re.sub(r"\s*\([^()]+\)\s*$", "", raw_value).strip()

        value = normalize(_numbered_title_equivalent(raw_value))

        # Officiële film-/soundtracktoevoeging.
        motion_picture_pattern = re.compile(
            r"(?:\s+|\[\s*|\(\s*)from\s+the\s+motion\s+picture\b.*(?:\]|\))?\s*$",
            re.IGNORECASE
        )

        value = motion_picture_pattern.sub(
            "",
            value
        ).strip()

        # v52.10: titelcontext van een HBO-serie, geen nieuwe uitvoering.
        # Alleen een VOLLEDIG afgescheiden catalogussuffix, niet willekeurige
        # titelwoorden; artiest- en versievergelijking blijven verplicht.
        value = re.sub(
            r'\s+-\s+from\s+[\"“”]?[^\"“”]+[\"“”]?\s+an\s+hbo\s+original\s+series\s*$',
            '', value, flags=re.IGNORECASE
        ).strip()

        # Gebruik dezelfde bekende versies als requested_version().
        #
        # Omdat normalize() haakjes verwijdert, werken we hier
        # bewust op het genormaliseerde einde van de titel.
        known_suffix_pattern = re.compile(
            r"""
            \s*[-]?\s*
            (
                live
                |remaster(?:ed)?
                |remix
                |radio\s+edit
                |edit
                |acoustic
                |demo
                |instrumental
                |reprise
                |short\s+reprise
                |alternate(?:\s+version)?
                |version
                |spotify\s+singles
                |unplugged
                |stripped
                |session
                |(?:alternate\s+)?take\s*\d*
                |mono
                |stereo
                |extended
                |piano\s+version
                |orchestral\s+version
                |re[- ]?record(?:ed|ing)?
                |taylor'?s\s+version
                |sped\s*up
                |slowed(?:\s*\+?\s*reverb)?
                |nightcore
                |karaoke
                |single\s+version
                |album\s+version
                |original\s+version
                |deluxe\s+version
                |bonus\s+track
            )
            (?:\s+.*)?
            \s*$
            """,
            re.IGNORECASE | re.VERBOSE
        )

        previous = None

        while value != previous:
            previous = value

            match = known_suffix_pattern.search(value)

            if match:
                value = value[:match.start()].strip()
            else:
                break

        return value

    def title_extension_bases(value):
        """
        Mogelijke veilige kerntitels van een officiële Spotify-titel.

        RadioBox laat geregeld verklarende Spotify-suffixen weg, bv.:
        "Can't Catch Me Now" -> "... - From The Hunger Games..."
        "Redemption Song" -> "... - Bob Marley: One Love ..."
        "America" -> "America (What's This Idea)"

        We verwijderen hier alleen een duidelijk afgescheiden suffix.
        De artiestcontrole en ambiguïteitsranking blijven actief.
        """
        raw = str(value or "").strip()
        bases = {title_base(raw)}

        # Duidelijk afgescheiden officiële toelichting.
        for pattern in (r"\s+-\s+", r"\s+\(", r"\s+\["):
            parts = re.split(pattern, raw, maxsplit=1)
            if len(parts) == 2 and parts[0].strip():
                bases.add(normalize(parts[0]))
                bases.add(title_base(parts[0]))

        return {base for base in bases if base}

    wanted_title = normalize(title)
    wanted_title_base = title_base(title)
    wanted_version = requested_version(title)
    if featured_bare_remix:
        wanted_version = "remix"

    wanted_artists = artist_parts(artist)

    # v71: expliciet gecrediteerde gast in de radiotitel.
    with_credit = re.search(r'\(with\s+([^()]+)\)\s*$', str(title), flags=re.I)
    if with_credit and normalize(with_credit.group(1)) not in wanted_artists:
        wanted_artists.append(normalize(with_credit.group(1)))

    # Bewezen historische bandcredit is één artiestenidentiteit, niet
    # een verplichte extra gastartiest. Elders blijft de collab-regel streng.
    if re.sub(r"[^a-z0-9]+", " ", str(artist).casefold()).strip() == "liz cooper the stampede":
        wanted_artists = ["liz cooper"]

    # Een feature die achter de RadioBox-titel staat,
    # hoort bij de Spotify-artiesten en moet aanwezig zijn.
    # Title guests are validated against each candidate's actual artist objects.
    # Do not pre-split a potentially compound artist name.
    if title_feature_artist:
        for title_guest in split_explicit_multiword_guests(title_feature_artist):
            normalized_title_feature = normalize(title_guest)
            # Retain this legacy parsing only as a diagnostic; candidate evidence
            # below decides whether the credit is one artist or several.

    # Legacy rule replaced: wanted_artists.append(normalized_title_feature)

    # RadioBox vermeldt bij "Never Back Down":
    # "Novastar & Piet Goddaer".
    # Spotify catalogiseert de track onder Novastar.
    # Alleen voor deze expliciet bekende combinatie mag
    # Piet Goddaer als extra RadioBox-credit genegeerd worden.
    if (
        wanted_title == "never back down"
        and wanted_artists in (
            ["novastar & piet goddaer"],
            ["novastar", "piet goddaer"],
        )
    ):
        wanted_artists = ["novastar"]

    if not wanted_title or not wanted_artists:
        return None

    # Bewaar de artiesten in dezelfde volgorde als de radio-input.
    # De eerste artiest is de primaire artiest.
    # De overige artiesten zijn eventuele featuring-artiesten.
    wanted_artist_compact = [
        compact(part)
        for part in wanted_artists
        if compact(part)
    ]

    candidates = []

    for item in items:
        if _v317_relevant and not v317.exact_candidate(
                item, v317.NORMAL if _v317_fallback else v317.REVERSE,
                normal_fallback=bool(_v317_fallback)):
            v268.reject(matcher_state, item, "amenra_reverse_recording_identity")
            continue
        if v88_radio_key == ("manassas", "colorado"):
            # Catalogus van Stephen Stills bevat veel Colorado-opnames.
            # RadioBox vraagt de opname uit het album Manassas.
            if (item.get("id") != "6VyuVYEJnZmlEQ5GT9LQvT"
                    or str((item.get("album") or {}).get("name", "")).casefold().strip() != "manassas"):
                v268.reject(matcher_state, item, "catalog_identity")
                continue
        # v72: een resultaat dat voor dit account niet speelbaar is,
        # nooit toevoegen. Spotify Search met market=from_token kan
        # is_playable=False of restrictions.reason=market teruggeven.
        # Ontbrekende velden betekenen niet automatisch 'onbeschikbaar'.
        if item.get("is_playable") is False:
            print(f"⏭️ Niet afspeelbaar in accountregio: {item.get('name', '')}")
            v268.reject(matcher_state, item, "market_unplayable")
            continue
        if (item.get("restrictions") or {}).get("reason") == "market":
            print(f"⏭️ Regionaal geblokkeerd: {item.get('name', '')}")
            v268.reject(matcher_state, item, "market_restricted")
            continue
        spotify_artist_objects = [
            a
            for a in item.get("artists", [])
            if a.get("name")
        ]

        spotify_artists = [
            normalize(a.get("name", ""))
            for a in spotify_artist_objects
        ]

        if not spotify_artists:
            v268.reject(matcher_state, item, "missing_artist_metadata")
            continue

        # Owner-confirmed exact artist alias; retain exact song identity and
        # ordinary version/market gates. Catalog albums may change on rename.
        _v279_alias = False
        if (v101_original_key[0] == "lorelei"
                and alias_key(spotify_artist_objects[0].get("name", "")) == "lorelei salone"):
            _v279_alias = (v101_radio_key("Lorelei", item.get("name", "")) == v101_original_key)
            if not _v279_alias:
                v268.reject(matcher_state, item, "catalog_identity")
                continue

        # v277: neutral catalog bonus annotation, exact primary and exact
        # complete source title only. Keep the actual catalog item immutable.
        # Delimiters only: keep actual requested performance/edition label.
        _v297_title = v297.version_typography(item.get("name", ""))
        if _v297_title != item.get("name", ""):
            item = dict(item, name=_v297_title)
        v277_raw_name = item.get("name", "")
        _v330_credits = [a.get("name", "") for a in spotify_artist_objects]
        _v330_album = (item.get("album") or {}).get("name","")
        if not v297.dec30_ordinary_candidate_allowed(artist,title,_v330_credits,_v330_album):
            v268.reject(matcher_state,item,"v330_independent_release_identity")
            continue
        _v330_candidate_title = v297.dec30_candidate_title(
            artist,title,v277_raw_name,_v330_credits,_v330_album,search_variant)
        _v316_candidate_title = v243_canonical_mix(v316.canonical(_v330_candidate_title))
        _instrumental_core, _instrumental_label = v261_version_parts(_v316_candidate_title)
        if _instrumental_label == "instrumental":
            # The source already canonicalizes pure Instrumental Mix/Version;
            # catalog metadata must use the same label so the mix word cannot
            # be misclassified as a different remix. All compound modifiers
            # in the core remain available to the existing performance guard.
            _v316_candidate_title = _instrumental_core + " (Instrumental)"
        if _v316_candidate_title != v277_raw_name:
            item = dict(item, name=_v316_candidate_title)
        v277_bonus = None
        if not title_feature_artist and requested_version(title) is None:
            v277_bonus = v271.bonus_match_core(
                artist, title, v277_raw_name,
                [a.get("name", "") for a in spotify_artist_objects])
        if v277_bonus:
            item = dict(item, name=v277_bonus)

        # v238: bij A x B moet Spotify precies de twee VOLLEDIGE artiesten
        # als afzonderlijke artist objects hebben. Geen solo-fallback en
        # geen ontbrekende featuring-credits, ongeacht de titelscore.
        _v238_complete_duo = False
        if _v238_radio_duo:
            required = {
                alias_key(_v238_radio_duo.group(1).strip()),
                alias_key(_v238_radio_duo.group(2).strip()),
            }
            credited = {alias_key(name) for name in spotify_artists}
            # A joint catalog artist may retain the entire literal A x B credit.
            # Never accept A alone, B alone, a prefix or an unrelated third artist.
            _v238_joint = v271.exact_joint_duo(_v238_radio_duo.group(0), [a.get("name", "") for a in spotify_artist_objects])
            if not _v238_joint and (len(required) != 2 or credited != required or len(spotify_artists) != 2):
                v268.reject(matcher_state, item, "explicit_duo_mismatch")
                continue
            _v238_complete_duo = _v238_joint

        # -------------------------------------------------
        # ID-VEILIGE ARTIEST-ALIAS
        # -------------------------------------------------
        #
        # Een expliciete naamswijziging mag alleen matchen
        # wanneer Spotify ook exact de bekende artist-ID
        # teruggeeft.
        #
        # THE INDIEN -> Rianne
        # Spotify artist ID: 1M6DAgCuvRE1Ct0Tsq74Lb
        #
        # Dit voorkomt dat een andere artiest met dezelfde
        # naam per ongeluk als alias wordt geaccepteerd.

        allowed_spotify_artist_ids = set()

        if normalized_primary == "the indien":
            allowed_spotify_artist_ids.add(
                "1M6DAgCuvRE1Ct0Tsq74Lb"
            )

        if allowed_spotify_artist_ids:
            candidate_artist_ids = {
                a.get("id")
                for a in spotify_artist_objects
                if a.get("id")
            }

            if not (
                candidate_artist_ids
                & allowed_spotify_artist_ids
            ):
                v268.reject(matcher_state, item, "artist_id_mismatch")
                continue

        spotify_artist_compact = {
            compact(a)
            for a in spotify_artists
        }

        # De volledige RadioBox-credit kan één officiële
        # artiestnaam zijn, maar Spotify kan echte collabs
        # ook als meerdere artist objects teruggeven.
        #
        # Daarom vergelijken we veilig met beide vormen.
        spotify_artist_match_compact = set(
            spotify_artist_compact
        )

        if len(spotify_artists) > 1:
            spotify_artist_match_compact.add(
                compact(" & ".join(spotify_artists))
            )
            spotify_artist_match_compact.add(
                compact(", ".join(spotify_artists))
            )
            spotify_artist_match_compact.add(
                compact(" and ".join(spotify_artists))
            )

        # =============================================
        # ARTIEST MOET STERK KLIPPEN
        # =============================================
        #
        # De EERSTE artiest is de primaire artiest.
        # Kleine typefouten zijn toegestaan, maar alleen
        # bij een hoge overeenkomst.
        #
        # Featured artiesten mogen op Spotify anders zijn
        # opgebouwd of zelfs ontbreken in de hoofdmetadata.
        # De titel + primaire artiest blijven de veiligheidsgrens.

        primary_wanted_artist = compact(
            wanted_artists[0]
        )

        # De primaire RadioBox-artiest mag alleen door Spotify-artiest #1
        # worden bevestigd. Een gastartiest op plaats 2+ mag de match niet redden.
        spotify_primary_artist = spotify_artists[0]
        spotify_primary_compact = compact(
            spotify_primary_artist
        )

        v267_semicolon_match = v265.exact_semicolon_collaboration(artist, [a.get("name", "") for a in spotify_artist_objects])
        if v265.semicolon_credits(artist) and not v267_semicolon_match:
            # Never silently drop a semicolon-delimited collaboration credit.
            if not any(compact(artist) == compact(a) for a in spotify_artists):
                v268.reject(matcher_state, item, "semicolon_credit_mismatch")
                continue
        v272_unseparated = v272.complete_unseparated_guests(artist, [a.get("name", "") for a in spotify_artist_objects])
        v271_complete_credit = v271.complete_credit(artist, [a.get("name", "") for a in spotify_artist_objects]) or v272_unseparated
        v265_collaboration = v267_semicolon_match or v265.exact_collaboration(artist, spotify_artists) or v271_complete_credit
        v_cross_credit = v265.explicit_cross_credit(artist, [a.get("name", "") for a in spotify_artist_objects], title, item.get("name", ""))
        _v293_full = v293.full_credit(artist, [a.get("name", "") for a in spotify_artist_objects], title, item.get("name", ""))
        v265_collaboration = v265_collaboration or v_cross_credit or _v238_complete_duo or _v293_full
        primary_artist_score = SequenceMatcher(
            None,
            primary_wanted_artist,
            spotify_primary_compact
        ).ratio()

        primary_artist_exact = (
            primary_wanted_artist
            == spotify_primary_compact
        )
        # v194: & / + / 'and' zijn identieke expliciete verbindingswoorden
        # tussen dezelfde VOLLEDIGE artiestnamen; nooit een prefix/substring.
        if (not primary_artist_exact and
                v194_artist_join_key(wanted_artists[0]) ==
                v194_artist_join_key(spotify_primary_artist)):
            primary_artist_exact = True
            primary_artist_score = 1.0
        # v207: externe bron bevestigt expliciet DEZELFDE volledige artiest-
        # identiteit, alleen voor de exacte nummers uit de matcher-rapporten.
        # De titel, versie, afspeelbaarheid en ambiguïteitsregels blijven intact.
        if (not primary_artist_exact and
                v207_artist_identity(artist, spotify_primary_artist, title, item.get('name', ''))):
            primary_artist_exact = True
            primary_artist_score = 1.0
        # v208: Spotify toont één geverifieerde band uitsluitend als '+/-'.
        # Dit is alleen dezelfde artiest als de VOLLEDIGE songnaam,
        # EN het originele album 'Jumping the Tracks' exact overeenkomen.
        # Geen symbolen- of substringmatch buiten deze twee brontracks.
        if (not primary_artist_exact and
                len(spotify_artist_objects) == 1 and
                v208_plusminus_identity(
                    artist, title, spotify_artist_objects[0].get('name'),
                    item.get('name'), (item.get('album') or {}).get('name'))):
            primary_artist_exact = True
            primary_artist_score = 1.0
        # v52.5: intern koppelteken versus spatie in DEZELFDE volledige
        # hoofdartiest is een schrijfvariant, geen andere artiest.
        # Bijvoorbeeld "Warrington Runcorn" en "Warrington-Runcorn".
        # Geen prefix-, gedeeltelijke of fuzzy match.
        if not primary_artist_exact:
            def _v525_artist_words(value):
                return re.sub(r"[-‐‑‒–—]", " ", value).split()
            if _v525_artist_words(primary_wanted_artist) == _v525_artist_words(spotify_primary_compact):
                primary_artist_exact = True
                primary_artist_score = 1.0

        # v51.8: expliciete gast in de RadioBox-titel kan in Spotify
        # de enige hoofdartiest zijn. Alleen EXACTE gastidentiteit,
        # precies één Spotify-artist en geen andere artiest.
        guest_only_catalog_match = bool(
            title_feature_artist
            and len(spotify_artists) == 1
            and compact(re.sub(r'["“”]', '', title_feature_artist))
                == compact(re.sub(r'["“”]', '', spotify_primary_artist))
        )
        if guest_only_catalog_match:
            primary_artist_exact = True
            primary_artist_score = 1.0

        # v51: correcte cataloguscredit kan extra sessiemuzikanten bevatten,
        # een bandnaam uitschrijven, of de artiest pas na een componist noemen.
        # Alleen identieke VOLLEDIGE namen tellen; definitieve titeltoets volgt.
        v51_credit_rescue = False
        v51_artist_parts = [alias_key(a) for a in spotify_artists]
        v51_requested = alias_key(wanted_artists[0])
        v51_splits = [alias_key(x) for x in re.split(
            r"\s+(?:&|and|with)\s+", wanted_artists[0]) if x.strip()]
        if len(spotify_artists) > 1:
            # Eén exact gecrediteerde artiest, naast componist of ensemble.
            if v51_requested in v51_artist_parts and len(spotify_artists) == 2:
                v51_credit_rescue = True
            # Echte samenwerkingen: beide volledige namen, volgorde onbelangrijk.
            elif len(v51_splits) == 2 and len(spotify_artists) == 2 and all(x in v51_artist_parts for x in v51_splits):
                v51_credit_rescue = True
            # Een project met 'A & B' waarvan Spotify A als hoofdartiest en
            # B als oorspronkelijke groepscredit weglaat: nog niet automatisch,
            # behalve wanneer overige artiesten als begeleiders vermeld staan.
            elif (len(v51_splits) == 2 and len(v51_splits[0]) >= 9
                  and v51_splits[0] == v51_artist_parts[0]
                  and v51_splits[1] not in v51_artist_parts
                  and len(spotify_artists) >= 3):
                v51_credit_rescue = True
        # v51.1: Spotify zet een solist soms onder een uitgebreide officiële
        # bandcredit, bv. "Ben Harper And The Innocent Criminals". Accepteer
        # uitsluitend de HELE naam plus een expliciete bandverbinding; een
        # gewone tekstprefix is nooit voldoende. Exacte titelcontrole volgt.
        v51_named_band_credit = False
        if len(wanted_artists) == 1 and len(spotify_artists) == 1:
            requested_tokens = alias_key(wanted_artists[0]).split()
            catalog_tokens = alias_key(spotify_artists[0]).split()
            if (len(requested_tokens) >= 2
                    and len(catalog_tokens) >= len(requested_tokens) + 2
                    and catalog_tokens[:len(requested_tokens)] == requested_tokens
                    and catalog_tokens[len(requested_tokens)] in {'and', 'with', '&'}
                    and len(catalog_tokens[len(requested_tokens)+1:]) >= 1):
                v51_named_band_credit = True
                primary_artist_score = 1.0
                primary_artist_exact = True
        # v71: 'Vince Guaraldi' -> 'Vince Guaraldi Trio' wordt alleen
        # toegestaan als de volledige eigennaam + expliciet 'Trio' klopt.
        if (len(spotify_artists) == 1
                and alias_key(spotify_artists[0]) == alias_key(wanted_artists[0]) + ' trio'):
            v51_credit_rescue = True

        if v51_credit_rescue:
            primary_artist_score = 1.0
            primary_artist_exact = True

        # v71: Spotify publiceert een project ook als band + afzonderlijke
        # leden. De VOLLEDIGE projectnaam moet de eerste Spotify-artiest
        # zijn; leden moeten exact onder de extra credits staan.
        project_members = re.match(r'^(.+?)\s*\(([^()]+)\)\s*$', str(artist))
        if project_members and len(spotify_artists) >= 2:
            if (alias_key(project_members.group(1)) == alias_key(spotify_artists[0])
                    and set(v71_credit_parts(project_members.group(2))).issubset(
                        {normalize_match(x) for x in spotify_artists[1:]})):
                primary_artist_exact = True
                primary_artist_score = 1.0
                v51_credit_rescue = True

        # v45: ALGEMENE regels voor Spotify-project- en samenwerkingscredits.
        # Geen artiest-/titel-specifieke uitzonderingen.
        #
        # 1. Een project mag zijn naam na de solist hebben, als de
        #    solonaam de volledige BEGINcomponent van de projectnaam is,
        #    gevolgd door een echte groepsverbinding (and/&/with).
        #    Bv. "Susanna" + "Susanna and the Magical Orchestra".
        # 2. Bij een EXPLICIET gevraagde gastartiest mag Spotify precies
        #    EEN aanvullende hoofdcredit vooraan zetten, mits de gevraagde
        #    hoofdartiest op plaats twee staat, alle gevraagde gasten verder
        #    exact vermeld staan, en de Spotify-titel de gast expliciet noemt.
        #    Bv. producer, primaire uitvoerder en expliciete zang-gast.
        #
        # Bij beide vormen blijven de bestaande volledige titel-, versie-,
        # ambiguïteits- en ISRC-controles verderop verplicht.
        def _credit_tokens(value):
            return alias_key(value).split()

        project_artist_credit = False
        if len(wanted_artists) == 1 and len(spotify_artists) == 2:
            solo_tokens = _credit_tokens(spotify_artists[0])
            band_tokens = _credit_tokens(spotify_artists[1])
            wanted_tokens = _credit_tokens(wanted_artists[0])
            if (len(solo_tokens) >= 1
                    and len(band_tokens) >= len(solo_tokens) + 2
                    and band_tokens[:len(solo_tokens)] == solo_tokens
                    and band_tokens[len(solo_tokens)] in {"and", "with"}
                    and band_tokens == wanted_tokens):
                project_artist_credit = True

        explicit_guest_credit = False
        if (title_feature_artist
                and len(wanted_artists) >= 2
                and len(spotify_artists) == len(wanted_artists) + 1
                and alias_key(spotify_artists[1]) == alias_key(wanted_artists[0])
                and all(alias_key(a) == alias_key(b)
                        for a, b in zip(spotify_artists[2:], wanted_artists[1:]))):
            spotify_raw_title = str(item.get("name") or "")
            # Een expliciete "feat. X" in de officiële tracktitel is de
            # onafhankelijke aanwijzing voor de genoemde gast, los van
            # Spotify's artist-array. Een loutere generieke titel volstaat niet.
            spotify_title_guest = re.search(
                r"\b(?:feat\.?|ft\.?|featuring|with)\s+([^()\[\],]+)",
                spotify_raw_title, flags=re.IGNORECASE)
            if (spotify_title_guest
                    and alias_key(spotify_title_guest.group(1))
                        == alias_key(title_feature_artist)):
                explicit_guest_credit = True

        # v46: bij een cover/tribute-album crediteert Spotify soms ook
        # de oorspronkelijke componist als derde artiest. Accepteer dat
        # alleen als beide gevraagde uitvoerders exact en in volgorde
        # aanwezig zijn EN het album de derde credit expliciet noemt in
        # "songs of X" of "tribute to X". Geen algemene extra-artiestvrijstelling.
        tribute_composer_credit = False
        if len(wanted_artists) == 1 and len(spotify_artists) == 3:
            wanted_pair = re.split(r"\s+(?:&|and)\s+", wanted_artists[0])
            album_credit = alias_key((item.get("album") or {}).get("name", ""))
            composer = alias_key(spotify_artists[2])
            if (len(wanted_pair) == 2
                    and all(alias_key(a) == alias_key(b)
                            for a, b in zip(wanted_pair, spotify_artists[:2]))
                    and composer
                    and (f"songs of {composer}" in album_credit
                         or f"tribute to {composer}" in album_credit)):
                tribute_composer_credit = True

        if project_artist_credit or explicit_guest_credit or tribute_composer_credit:
            primary_artist_score = 1.0
            primary_artist_exact = True

        # RadioBox may encode a collaboration as one `A & B` credit,
        # while Spotify exposes A and B as separate artists. Accept only
        # the EXACT ordered full credit, never a substring or missing guest.
        if len(spotify_artists) > 1:
            spotify_joint_credit = normalize(" & ".join(spotify_artists))
            wanted_joint_credit = normalize(wanted_artists[0])
            if spotify_joint_credit == wanted_joint_credit:
                primary_artist_score = 1.0
                primary_artist_exact = True

        # v40: Spotify may reverse two *complete* collaborator credits.
        # Require precisely the same two artist identities and no guests;
        # do not split band names unless Spotify actually supplies two artists.
        reversed_duo_match = False
        if len(spotify_artists) == 2 and len(wanted_artists) == 1:
            wanted_duo = re.split(r"\s+(?:&|and)\s+", wanted_artists[0])
            # v92: werk hier met de ORIGINELE RadioBox-credit: normalize()
            # verwijdert komma's en zet '&Tilly' om naar 'and tilly'.
            # Alleen 'A, &B' is een ondubbelzinnige twee-artiesten-credit.
            comma_ampersand_duo = re.fullmatch(
                r"\s*([^,]+?)\s*,\s*(&\s*[^,]+?)\s*",
                str(artist),
            )
            if comma_ampersand_duo:
                wanted_duo = [comma_ampersand_duo.group(1),
                              comma_ampersand_duo.group(2)]
            if (len(wanted_duo) == 2
                    and all(compact(name) for name in wanted_duo)
                    and {compact(name) for name in wanted_duo}
                        == {compact(name) for name in spotify_artists}
                    and compact(wanted_duo[0]) != compact(wanted_duo[1])):
                reversed_duo_match = True
                primary_artist_exact = True
                primary_artist_score = 1.0

        # v98: exacte 2+ credit-set, ook voor `A, B & C` en omgekeerde
        # volgorde. Geen ontbrekende gast / geen fuzzy artiestenvergelijking.
        if (len(wanted_artists) == 1
                and v98_exact_collaboration(artist, spotify_artists)):
            primary_artist_exact = True
            primary_artist_score = 1.0
            v51_credit_rescue = True

        # v98: originele spelling letterlijk in haakjes achter Spotify-
        # artiestnaam (bv. niet-Latijns schrift + transliteratie).
        if (len(wanted_artists) == 1
                and v98_parenthetical_artist_alias(
                    wanted_artists[0], spotify_artist_objects[0].get("name", ""))):
            primary_artist_exact = True
            primary_artist_score = 1.0

        # v98: in klassieke muziek kan Spotify de uitvoerders als artiesten
        # tonen, met de componist uitsluitend in de VOLLEDIGE werktitel.
        # De strenge werk+deelvergelijking hieronder blijft verplicht.
        v98_performer_classical_credit = bool(
            v98_classical_movement_key(title)
            and v98_classical_movement_key(title)
                == v98_classical_movement_key(item.get('name', ''))
            and v98_classical_composer_in_title(
                wanted_artists[0], item.get('name', ''))
        )
        if v98_performer_classical_credit:
            primary_artist_exact = True
            primary_artist_score = 1.0
            v51_credit_rescue = True

        # v98: een artiest met exact dezelfde volledige naam kan later
        # als gast op soundtrackcredits staan. Alleen het VOLLEDIGE
        # kernnummer mag matchen; nooit een andere titel of vage substring.
        v98_credit_at_any_position = bool(
            len(wanted_artists) == 1 and len(spotify_artists) >= 3
            and compact(wanted_artists[0]) in spotify_artist_compact
        )
        if v98_credit_at_any_position:
            primary_artist_exact = True
            primary_artist_score = 1.0
            v51_credit_rescue = True

        # v30: RadioBox kan een samenwerking als "A & B" schrijven,
        # terwijl Spotify alleen A als primaire artiest heeft. Dit is
        # uitsluitend een solo-fallback bij exacte A-credit; geen fuzzy prefix.
        # Officiële bandnamen blijven beschermd tegen splitsen.
        possible_collab = re.split(r"\s+(?:&|and)\s+", wanted_artists[0])
        solo_collab_fallback = False
        # v72: 'Angus & Julia Stone', 'Simon & Garfunkel' en andere
        # officiële duo-/bandnamen mogen NOOIT stilzwijgend als een
        # solo-opname van het eerste naamdeel worden goedgekeurd.
        # Volledige bandcredit of aantoonbaar afzonderlijke Spotify-
        # artist objects blijven geldig (reversed_duo_match hierboven).

        # "The" aan het begin van een artiestennaam is vaak
        # alleen een catalogusverschil:
        #
        #   The Pretenders <-> Pretenders
        #
        # Alleen het volledige eerste woord "the" negeren.
        # De rest van de artiestennaam moet nog steeds streng kloppen.
        def without_leading_the(value):
            normalized_value = normalize(value)

            if normalized_value.startswith("the "):
                normalized_value = normalized_value[4:]

            return compact(normalized_value)

        wanted_without_the = without_leading_the(
            wanted_artists[0]
        )

        spotify_without_the = without_leading_the(
            spotify_primary_artist
        )

        if spotify_without_the:
            the_artist_score = SequenceMatcher(
                None,
                wanted_without_the,
                spotify_without_the
            ).ratio()

            primary_artist_score = max(
                primary_artist_score,
                the_artist_score
            )

            if wanted_without_the == spotify_without_the:
                primary_artist_exact = True

        # Een expliciet bekende naamswijziging mag de oude
        # artiestnaam koppelen aan de actuele Spotify-naam.
        alias_artist_match = (
            alias_key(spotify_primary_artist)
            in {
                alias_key(alias)
                for alias in search_artist_aliases
            }
        )

        if alias_artist_match or _v279_alias:
            primary_artist_score = 1.0
            primary_artist_exact = True

        # Persoonsnaam-variant met dezelfde familienaam en een duidelijke
        # verkorte/uitgeschreven voornaam. Voorbeeld: Raymond Kane <-> Ray Kane.
        # Dit is bewust beperkt tot tweedelige persoonsnamen; de titelcontrole
        # verderop blijft volledig actief.
        wanted_name_parts = normalize(wanted_artists[0]).split()
        person_name_variant = False

        if len(wanted_name_parts) == 2:
            spotify_name_parts = normalize(
                spotify_primary_artist
            ).split()

            if len(spotify_name_parts) == 2:
                wanted_first, wanted_last = wanted_name_parts
                spotify_first, spotify_last = spotify_name_parts

                if (
                    wanted_last == spotify_last
                    and min(len(wanted_first), len(spotify_first)) >= 3
                    and (
                        wanted_first.startswith(spotify_first)
                        or spotify_first.startswith(wanted_first)
                    )
                ):
                    person_name_variant = True

        if person_name_variant:
            primary_artist_score = max(primary_artist_score, 0.96)

        # RadioBox gebruikt soms een vroegere groepsnaam/projectcredit,
        # terwijl Spotify alleen de huidige/verkorte artiest toont.
        # Voorbeelden uit de echte logs:
        #   J.S. Ondara -> Ondara
        #   Liz Cooper & The Stampede -> Liz Cooper
        #   Stevie Ray Vaughan and Double Trouble -> Stevie Ray Vaughan
        # Dit is GEEN vrije fuzzy match: één volledige naam moet duidelijk
        # in de andere vervat zitten en minstens 6 tekens lang zijn.
        # Do not grant ownership from arbitrary substrings, even if Spotify's
        # artist is shorter. Only previously confirmed catalog aliases survive.
        confirmed_project_aliases = {
            ("j s ondara", "ondara"),
            ("liz cooper the stampede", "liz cooper"),
            ("stevie ray vaughan and double trouble", "stevie ray vaughan"),
        }
        primary_artist_contained = (
            (alias_key(wanted_artists[0]), alias_key(spotify_artists[0]))
            in confirmed_project_aliases
        )

        if primary_artist_contained:
            # Exact bewezen projectalias krijgt dezelfde identiteit als de
            # gewone artiest, zonder algemene substring-tolerantie.
            primary_artist_score = 1.0
            primary_artist_exact = True

        # v38: Strength in Numbers wordt bij Spotify als losse bandleden
        # gecrediteerd. Alleen de bekende vijf leden, zonder vreemde artiesten.
        if alias_key(wanted_artists[0]) == "strength in numbers":
            band_members = {
                "bela fleck", "jerry douglas", "sam bush",
                "mark o connor", "edgar meyer",
            }
            artist_credits = {alias_key(a) for a in spotify_artists}
            if (len(artist_credits) >= 2
                    and artist_credits <= band_members
                    and "bela fleck" in artist_credits
                    and "jerry douglas" in artist_credits):
                primary_artist_score = 1.0
                primary_artist_exact = True

        # v38: bij dit klassieke werk vermeldt Spotify de componist als
        # eerste artiest, gevolgd door de door RadioBox genoemde uitvoerder.
        # Geen generieke vrijstelling voor alle Bach-opnames.
        if (alias_key(wanted_artists[0]) == "jimin oh havenith"
                and "prelude in c major" in str(title).casefold()
                and "bach" in str(title).casefold()
                and spotify_artist_compact
                and alias_key(spotify_artists[0]) == "johann sebastian bach"
                and any(alias_key(a) == "jimin oh havenith" for a in spotify_artists[1:])):
            primary_artist_score = 1.0
            primary_artist_exact = True

        # Soms zet RadioBox de album-/projectnaam in het artiestveld.
        # Alleen een exacte albumnaam mag zo de artiestcontrole redden;
        # de titel moet verderop nog steeds sterk/exact overeenkomen.
        album_name = normalize(
            (item.get("album") or {}).get("name", "")
        )
        album_as_artist_match = bool(
            album_name
            and compact(album_name) == primary_wanted_artist
        )

        if album_as_artist_match:
            primary_artist_score = max(primary_artist_score, 0.97)

        if len(spotify_artist_objects) == 1 and v272.punctuation_artist(artist, spotify_artist_objects[0].get("name","")):
            primary_artist_exact = True
            primary_artist_score = 1.0
        if v265_collaboration:
            primary_artist_exact = True
            primary_artist_score = 1.0

        if (
            not primary_artist_exact
            and not person_name_variant
            and not primary_artist_contained
            and not album_as_artist_match
            and not solo_collab_fallback
            and primary_artist_score < 0.90
        ):
            v268.reject(matcher_state, item, "primary_artist_score")
            continue

        # Explicit title guests: accept a complete group name OR a partition
        # into independently credited Spotify artists, never infer from word count.
        if title_feature_artist:
            from v245_multi_guest_credits import complete_guest_credit
            if not complete_guest_credit(title_feature_artist, [
                    a.get("name", "") for a in spotify_artist_objects[1:]]):
                v268.reject(matcher_state, item, "mandatory_guest_missing")
                continue

        # Featured artiesten moeten aanwezig zijn wanneer
        # RadioBox ze expliciet vermeldt.
        matched_feature_count = 0

        for wanted_feature in wanted_artist_compact[1:]:

            feature_score = max(
                SequenceMatcher(
                    None,
                    wanted_feature,
                    spotify_artist
                ).ratio()
                for spotify_artist in spotify_artist_compact
            )

            if feature_score >= 0.98 or any(
                wanted_feature == spotify_artist
                for spotify_artist in spotify_artist_compact
            ):
                matched_feature_count += 1

        # v30: een soloversie is een fallback, nooit de eerste keuze.
        # Een ONJUISTE gastcredit is geen soloversie en blijft verboden.
        explicit_feature_count = max(0, len(wanted_artist_compact) - 1)
        if v267_semicolon_match:
            # Independently verified all full source credits. Additional
            # title-supplied features still pass the original guest checks.
            if not title_feature_artist:
                explicit_feature_count = len(v265.semicolon_credits(artist)) - 1
                matched_feature_count = explicit_feature_count
        if v271_complete_credit and not title_feature_artist and not with_credit:
            explicit_feature_count = (len(spotify_artist_objects) - 1 if v272_unseparated else len(v271.credit_groups(artist)) - 1)
            matched_feature_count = explicit_feature_count
        if v_cross_credit and not title_feature_artist and not with_credit:
            explicit_feature_count = len(v265.credit_parts(artist)) - 1
            matched_feature_count = explicit_feature_count
        if _v293_full and not title_feature_artist and not with_credit:
            explicit_feature_count = len(spotify_artist_objects) - 1
            matched_feature_count = explicit_feature_count
        if _v238_complete_duo and not title_feature_artist and not with_credit:
            explicit_feature_count = max(1, explicit_feature_count)
            matched_feature_count = explicit_feature_count
        missing_feature_count = max(0, explicit_feature_count - matched_feature_count)
        if guest_only_catalog_match:
            # De gast is de enige Spotify-hoofdartiest; de vermelde
            # RadioBox-hoofdartiest ontbreekt. Dit is een zwakkere
            # match dan wanneer de volledige samenwerking aanwezig is.
            missing_feature_count = 0
        if missing_feature_count:
            # v210: de nieuwe v208-haakjesfeat is een expliciet gevraagde
            # volledige samenwerking, nooit een uitnodiging voor solo-fallback.
            if _v208_had_explicit_parenthesized_guest or _v211_had_confirmed_guest:
                v268.reject(matcher_state, item, "mandatory_guest_missing")
                continue
            if (not primary_artist_exact
                    or len(spotify_artists) != 1):
                v268.reject(matcher_state, item, "guest_credit_mismatch")
                continue
        feature_tier = 1 if explicit_feature_count and not missing_feature_count else 0
        if title_feature_artist and not missing_feature_count:
            feature_tier = 1
        # Spotify kan A & B ook als één gezamenlijke artiestnaam bewaren.
        # Deze exacte credit moet dan boven de A-solo-fallback staan.
        if (len(wanted_artists) == 1 and not missing_feature_count
                and len(re.split(r"\s+(?:&|and)\s+", wanted_artists[0])) == 2
                and primary_wanted_artist == spotify_primary_compact):
            feature_tier = 1
        # De volledige A & B-credit, verdeeld over twee Spotify-artists,
        # krijgt ook altijd voorrang op de soloversie.
        if len(spotify_artists) > 1 and primary_artist_exact and not missing_feature_count:
            if normalize(" & ".join(spotify_artists)) == normalize(wanted_artists[0]):
                feature_tier = 1

        # Bij een gecombineerde RadioBox-credit moet de solo-fallback
        # expliciet lager scoren dan dezelfde track met alle credits.
        if solo_collab_fallback:
            feature_tier = 0
            primary_artist_score = 1.0
            primary_artist_exact = True

        # =============================================
        # TITEL CONTROLEREN
        # =============================================

        # v38: een Lennon-solo-opname met extra koor-/orkestcredits is
        # niet de gewenste gewone Lennon-opname.
        if (alias_key(wanted_artists[0]) == "john lennon"
                and len(wanted_artists) == 1
                and len(spotify_artists) > 1):
            v268.reject(matcher_state, item, "specific_credit_guard")
            continue

        if trailing_feature_alias:
            # No solo/guest-only or fuzzy title rescue for this metadata form.
            if (not primary_artist_exact or missing_feature_count
                    or guest_only_catalog_match or solo_collab_fallback
                    or not all(alias_key(wanted) in {alias_key(actual) for actual in spotify_artists}
                               for wanted in wanted_artists)
                    or title_compact(item.get("name", "")) not in
                       {title_compact(core), title_compact(core + " (" + alias + ")")}):
                v268.reject(matcher_state, item, "trailing_credit_mismatch")
                continue

        spotify_title = normalize(
            item.get("name", "")
        )

        if not spotify_title:
            v268.reject(matcher_state, item, "missing_title")
            continue

        spotify_title_base = title_base(
            item.get("name", "")
        )

        spotify_version = spotify_candidate_version(item)
        if _v328_noise_core or v297.dec26_exact_studio(artist,title):
            if (not primary_artist_exact or missing_feature_count or guest_only_catalog_match
                    or solo_collab_fallback or len(spotify_artist_objects) != 1
                    or spotify_version not in (None,"ordinary","original version","album version","single version","remaster")
                    or not v328_exact_ordinary_core(title, item.get("name", ""))
                    or not v297.radio_album_context_matches(_v329_album_info,(item.get("album") or {}).get("name",""))
                    or re.search(r"\b(?:live|acoustic|unplugged|demos?|remixes?|karaoke|tribute|covers|instrumental|sessions?)\b",
                                 str((item.get("album") or {}).get("name","")),re.I)):
                v268.reject(matcher_state,item,"radio_delivery_exact_recording_guard")
                continue
        # A label-confirmed ordinary vocal counterpart to the Ardor instrumental
        # has a longer title. Recognize it only on the last existing attempt and
        # with exact artist/credits, album and ordinary recording identity.
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and v297.ardor_documented_original(
                    artist,title,item.get("name",""),(item.get("album") or {}).get("name",""),
                    spotify_version,search_variant)):
            spotify_title_base = title_base(title)
        # Exact independently documented December 25 studio/combined releases.
        # These corrections retrieve the whole requested recording; never let
        # the ordinary-version soft fallback substitute a live/demo/remix or
        # one half of a compound title. Other recordings retain their existing
        # version preferences.
        if v297.dec25_studio_retry_relevant(artist, title) and (
                spotify_version not in (None, "ordinary", "remaster", "original version",
                                        "album version", "single version", "bonus track")
                or title_compact(title_base(title)) != title_compact(spotify_title_base)):
            v268.reject(matcher_state, item, "reviewed_release_recording_identity")
            continue
        _v316_remaster_tier = None
        if v316.parts(title):
            _v316_remaster_tier = v316.preference(
                title, item.get("name", ""), spotify_version, search_variant,
                primary_artist_exact,
                not missing_feature_count and not guest_only_catalog_match and not solo_collab_fallback,
                bool(title_base(title)) and title_base(title) == spotify_title_base,
                (item.get("album") or {}).get("name", ""))
            if _v316_remaster_tier is None:
                v268.reject(matcher_state, item, "remaster_identity_or_performance")
                continue
        if v277_bonus and spotify_version is None:
            spotify_version = "bonus track"
        # Newly supported single joint catalog projects must not silently
        # substitute a live, demo, remix or acoustic take for an ordinary song.
        if _v238_complete_duo and wanted_version is None and spotify_version not in (None, "remaster"):
            v268.reject(matcher_state, item, "joint_duo_unrequested_version")
            continue
        _v243_featured_original = False
        if featured_bare_remix:
            candidate_remix_core = v265.featured_remix_core(item.get("name", ""))
            requested_remix_core = v265.featured_remix_core(title)
            full_features = (primary_artist_exact and not missing_feature_count
                             and not guest_only_catalog_match and not solo_collab_fallback
                             and all(alias_key(w) in {alias_key(a) for a in spotify_artists}
                                     for w in wanted_artists))
            _v243_featured_original = safe_remix_original_fallback(
                requested_version="remix", candidate_version=spotify_version,
                search_variant=search_variant, primary_artist_exact=primary_artist_exact,
                all_credits_present=full_features, requested_base=requested_remix_core,
                candidate_base=spotify_title_base, candidate_album=(item.get("album") or {}).get("name", ""),
                requested_title=(requested_remix_core or "")+" (Remix)", candidate_title=item.get("name", ""))
            if not _v243_featured_original:
                if (not candidate_remix_core or not requested_remix_core or not full_features
                        or title_compact(requested_remix_core) != title_compact(candidate_remix_core)):
                    v268.reject(matcher_state, item, "featured_remix_identity")
                    continue
                spotify_version = "remix"
                spotify_title_base = normalize(candidate_remix_core)

        # v215: een expliciet gevraagde uitvoering kan meerdere kenmerken
        # tegelijk dragen (bv. 'Live Acoustic'). Andere extra kenmerken
        # op een Spotify-kandidaat zijn NOOIT dezelfde opname. Vergelijk
        # vóór eventuele titel-/fuzzy-score of vaste mapping.
        if has_unrequested_performance_modifiers(title, item.get("name", "")):
            v268.reject(matcher_state, item, "performance_modifiers")
            continue

        # v327: explicit edition not recovered after the preceding searches:
        # only a full, exact ordinary recording by the same credited artist(s).
        # The previous artist, mandatory guest, region and recording safety
        # gates have already run. Rank below any valid requested version and
        # never accept a different performance, partially matched title or
        # catalog item from an alternate-edition album.
        if (not _v317_relevant and not v316.parts(title) and not v243_mix_parts(title)
                and not featured_bare_remix and not v297.is_ardor_instrumental(artist, title)
                and v327_version_parts(title)
                and v327_original_allowed(
                    requested_title=title, candidate_title=item.get("name", ""),
                    candidate_version=spotify_version, candidate_album=(item.get("album") or {}).get("name", ""),
                    search_variant=search_variant, primary_artist_exact=primary_artist_exact,
                    all_credits_present=(not missing_feature_count and not guest_only_catalog_match
                        and not solo_collab_fallback
                        and (not explicit_feature_count or all(
                            alias_key(w) in {alias_key(a) for a in spotify_artists}
                            for w in wanted_artists)))
                ) and str(item.get("uri", "")).startswith("spotify:track:")):
            candidate_isrc = str((item.get("external_ids") or {}).get("isrc", "")).strip().upper() or None
            candidates.append((
                -1 if spotify_version != "remaster" else -2, feature_tier, 5, 3.0, -len(candidates),
                item["uri"], candidate_isrc, v277_raw_name,
                ", ".join(a.get("name", "") for a in spotify_artist_objects),
                "v327 exact ordinary fallback", spotify_version or "ordinary",
            ))
            continue

        # v243: on an existing later search attempt, the user permits an
        # ordinary recording if the requested remix could not be matched.
        # Require exact primary artist, complete featuring credits, and exact
        # base title; never substitute a different mix, cover or live take.
        v243_remix_original = safe_remix_original_fallback(
            requested_version=("mix" if v272.named_mix_core(title) and wanted_version == "edit" else wanted_version),
            candidate_version=spotify_version,
            search_variant=search_variant,
            primary_artist_exact=primary_artist_exact,
            all_credits_present=(missing_feature_count == 0
                                 and not guest_only_catalog_match
                                 and not solo_collab_fallback),
            requested_base=title_base(title),
            candidate_base=spotify_title_base,
            candidate_album=(item.get("album") or {}).get("name", ""),
            requested_title=title, candidate_title=item.get("name", ""),
        )
        v243_remix_original = v243_remix_original or _v243_featured_original
        _v243_explicit_mix = v243_mix_parts(title)
        if (_v243_explicit_mix and spotify_version in (None, "original version", "album version", "single version", "remaster")
                and not v243_remix_original):
            v268.reject(matcher_state, item, "mix_original_full_title_guard")
            continue
        # A reviewed named remix may now fall back to the exact ordinary song
        # after a prior search. A reviewed plain edit (or another mix) cannot.
        if not v297.reviewed_version_matches(artist, title, item.get("name", "")) and not (
                _v243_explicit_mix and v243_remix_original):
            v268.reject(matcher_state, item, "reviewed_named_version_identity")
            continue
        if (_v243_explicit_mix and spotify_version in ("mix", "remix")
                and not v243_exact_mix_label(title, item.get("name", ""))):
            v268.reject(matcher_state, item, "explicit_mix_label_mismatch")
            continue

        # A missing instrumental or Original Mix may fall back only to
        # the ordinary recording, with exact artist, credits and core title.
        v261_ordinary_fallback = (
            v261_requested is not None
            and search_variant >= 1
            and spotify_version in (None, "original version", "album version", "single version", "remaster")
            and primary_artist_exact
            and missing_feature_count == 0
            and not guest_only_catalog_match
            and not solo_collab_fallback
            and bool(title_base(title))
            and title_base(title) == spotify_title_base
        )
        if v261_requested and spotify_version in (None, "original version", "album version", "single version", "remaster") and not v261_ordinary_fallback:
            v268.reject(matcher_state, item, "instrumental_original_fallback")
            continue
        if v261_requested == "mix" and spotify_version in ("mix", "remix"):
            if v261_version_parts(item.get("name", ""))[1] != "mix":
                v268.reject(matcher_state, item, "mix_label_mismatch")
                continue
        v263_fallback = v263.fallback_allowed(
            v263_family, spotify_version, search_variant, primary_artist_exact,
            missing_feature_count == 0 and not guest_only_catalog_match and not solo_collab_fallback,
            title_base(v263_core), spotify_title_base)
        if v263_family and spotify_version in v263.ORDINARY and not v263_fallback:
            v268.reject(matcher_state, item, "version_fallback_identity")
            continue
        if v263_family and spotify_version not in v263.ORDINARY:
            _, candidate_family_label, candidate_label = v263.version_parts(item.get("name", ""))
            if candidate_family_label != v263_family or (
                    v263_family == "mix" and candidate_label != v263_label):
                v268.reject(matcher_state, item, "version_family_mismatch")
                continue
        v243_remix_original = v243_remix_original or v261_ordinary_fallback or v263_fallback

        v_bare_live = v272.bare_live_fallback(title, spotify_version, search_variant, primary_artist_exact,
            missing_feature_count == 0 and not guest_only_catalog_match and not solo_collab_fallback, spotify_title_base)
        # v211: bij EXACT benoemde studio-/live-/remixwensen is een
        # cataloguskandidaat pas veilig als ook de SPECIFIEKE versie klopt.
        # 'Mr Brightside (Live Acoustic)' nooit een elektrisch live-item;
        # 'Portishead Mix' nooit de gewone Natalie Imbruglia opname.
        if (not v243_remix_original and not v211_version_guard(
                artist, title, item.get('name', ''),
                (item.get('album') or {}).get('name', ''), spotify_version) and not v_bare_live):
            v268.reject(matcher_state, item, "named_version_guard")
            continue

        # v210: één bewezen bronspelfout met expliciet '(live)' mag
        # NOOIT aan de gewone studioversie worden gekoppeld, ook als de
        # algemene matchervoorkeur anders een fallback zou toestaan.
        if (artist.strip().casefold() == "simon & garfunkel"
                and title.strip().casefold()
                    == "for emily, whenever i may find her (live)"
                and spotify_version != "live"):
            v268.reject(matcher_state, item, "protected_live_version")
            continue

        # v94: a radio title without an explicit live request must never
        # resolve to a bootleg concert recording (even as last-resort fallback).
        # An explicitly requested live recording keeps the established rules.
        candidate_name = str(item.get("name", "") or "")
        candidate_album = str((item.get("album") or {}).get("name", "") or "")
        if wanted_version != "live" and (
            re.search(r"\bbootleg\b", candidate_name, flags=re.IGNORECASE)
            or (spotify_version == "live" and re.search(
                r"\bbootleg\b", candidate_album, flags=re.IGNORECASE
            ))
        ):
            v268.reject(matcher_state, item, "bootleg_guard")
            continue

        # "Soccer Mommy Version" <-> "Soccer Mommy Cut":
        # alleen equivalent als de benoemde variantnaam exact gelijk is.
        def named_variant_label(value):
            raw_variant = str(value or "").strip()
            raw_variant = raw_variant.replace("–", "-").replace("—", "-")

            # v52.10: drie veilige metadata-varianten; de naam/jaargang
            # van een benoemde versie blijft identiek vereist, ook wanneer
            # Spotify er de onschuldige catalogustag From The Vault na zet.
            match = re.search(
                r"\(([^()]+?)\s+version\)(?:\s*\(from\s+the\s+vault\))?\s*$",
                raw_variant,
                flags=re.IGNORECASE
            )
            if not match:
                # Benoemde versie na een dash is dezelfde variant als
                # dezelfde naam in haakjes: '(1973 Version)' = '- 1973 version'.
                # De bestaande varianttoets vergelijkt de volledige naam;
                # verschillende jaren/benamingen blijven uitgesloten.
                match = re.search(
                    r"\s+-\s+([^()]+?)\s+version\s*$",
                    raw_variant,
                    flags=re.IGNORECASE
                )
            if not match:
                match = re.search(
                    r"\s+-\s+(.+?)\s+cut\s*$",
                    raw_variant,
                    flags=re.IGNORECASE
                )

            if not match:
                return None

            label = normalize(match.group(1))
            if label in {
                "album", "single", "original", "deluxe",
                "radio", "acoustic", "live",
            }:
                return None
            return label or None

        wanted_named_variant = named_variant_label(v271.single_label(title))
        spotify_named_variant = named_variant_label(
            v271.single_label(item.get("name", ""))
        )
        # Preserve the record size: a 7-inch and 12-inch are not interchangeable.
        if v272.inch_form(title) and v272.inch_form(title) == v272.inch_form(item.get("name","")):
            spotify_named_variant = wanted_named_variant
            spotify_version = wanted_version
            spotify_title_base = title_base(v271.single_label(item.get("name","")))

        v207_exact_castle = v207_castle_version(
            artist, title, spotify_primary_artist, item.get('name', '')
        )
        if v207_exact_castle:
            spotify_named_variant = wanted_named_variant
            spotify_version = wanted_version

        if (
            wanted_named_variant
            and not v263_fallback
            and spotify_named_variant != wanted_named_variant
            # Een onbenoemde EP-version mag aan een benoemde EP gekoppeld
            # worden; een gevraagde specifieke EP-naam nooit aan een andere.
            and not (wanted_named_variant == 'ep'
                     and spotify_named_variant
                     and spotify_named_variant.endswith(' ep'))
        ):
            v268.reject(matcher_state, item, "named_variant_mismatch")
            continue

        # Specifieke live-opname met locatie + jaar.
        # Als RadioBox dit expliciet vermeldt, moet Spotify
        # dezelfde locatie én hetzelfde jaar bevatten.
        requested_live_location = re.search(
            r"\blive\s+(?:op|at)\s+(.+?)\s+(\d{4})\s*\)?\s*$",
            str(title or ""),
            flags=re.IGNORECASE
        )

        if requested_live_location:
            requested_venue = normalize(
                requested_live_location.group(1)
            )
            requested_year = requested_live_location.group(2)

            spotify_live_text = normalize(
                item.get("name", "")
            )

            venue_words = [
                word
                for word in re.sub(
                    r"[^a-z0-9]+",
                    " ",
                    requested_venue
                ).split()
                if word
            ]

            spotify_live_words = set(
                re.sub(
                    r"[^a-z0-9]+",
                    " ",
                    spotify_live_text
                ).split()
            )

            if (
                requested_year not in spotify_live_text
                or not all(
                    word in spotify_live_words
                    for word in venue_words
                )
            ):
                v268.reject(matcher_state, item, "live_location_mismatch")
                continue

        # Featuring-vermeldingen in de RadioBox-titel horen
        # bij de artiestinformatie, niet bij de tracktitel.
        #
        # Bijvoorbeeld:
        # "Time Moves Slow (Feat Sam Herring)"
        # moet ook kunnen matchen met Spotify:
        # "Time Moves Slow"
        wanted_title_for_match, _ = split_title_feature(search_title)

        # RadioBox: ":) (smiley face)" -> echte titel ":)"
        wanted_title_for_match = re.sub(
            r"\s+smiley\s+face\s*$",
            "",
            wanted_title_for_match,
            flags=re.IGNORECASE
        ).strip()

        wanted_title_base_for_match = title_base(
            wanted_title_for_match
        )

        wanted_compact = title_compact(
            wanted_title_for_match
        )

        spotify_compact = title_compact(
            spotify_title
        )

        wanted_base_compact = title_compact(
            wanted_title_base_for_match
        )

        spotify_base_compact = title_compact(
            spotify_title_base
        )

        wanted_identity = title_identity(wanted_title_for_match)
        spotify_identity = title_identity(item.get("name", ""))
        wanted_base_identity = title_identity(wanted_title_base_for_match)
        spotify_base_identity = title_identity(spotify_title_base)

        # Sommige RadioBox-titels zijn door de bron zichtbaar ingekort,
        # bv. "Brushes (Never Going Back...)". Alleen wanneer de bron
        # letterlijk op een ellipsis eindigt en een lang, identiek
        # titelbegin aanwezig is, erkennen we de volledige Spotify-titel.
        # Geen fuzzy prefixmatch voor complete, niet-afgekorte titels.
        def explicit_ellipsis_match(radio_title, catalog_title):
            radio = str(radio_title or "").strip().casefold()
            catalog = str(catalog_title or "").strip().casefold()
            if not re.search(r"(?:\.{3}|…)[)\]\s]*$", radio):
                return False
            prefix = re.sub(r"(?:\.{3}|…)[)\]\s]*$", "", radio).rstrip()
            # Interpunctie verschillen normaliseren zonder woorden te verliezen.
            def words(text):
                return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", text))
            prefix_words = words(prefix)
            catalog_words = words(catalog)
            if len(prefix_words) < 4 or len("".join(prefix_words)) < 18:
                return False
            return catalog_words[:len(prefix_words)] == prefix_words

        truncated_title_match = (
            primary_artist_exact
            and not missing_feature_count and not guest_only_catalog_match
            and not solo_collab_fallback and wanted_version == spotify_version
            and (explicit_ellipsis_match(wanted_title_for_match, item.get("name", ""))
                 or (wanted_version is None and v297.slash_truncated_equal(wanted_title_for_match, item.get("name", ""))))
        )

        # v194: een ECHT onafgewerkte radiofrase mag het laatste
        # cataloguswoord missen. Alleen met exact dezelfde primaire artiest
        # en identieke uitvoeringsversie. Bijvoorbeeld:
        # Roberta Flack: 'The First Time Ever I Saw Your' -> '... Your Face'.
        incomplete_last_word = (
            primary_artist_exact
            and wanted_version == spotify_version
            and v194_truncated_final_word(
                wanted_title_base_for_match, spotify_title_base
            )
        )
        # v200: één gecontroleerde albumtitelcorrectie, uitsluitend met
        # exact dezelfde volledige hoofdartiest en uitvoeringsversie.
        # Bestaande remixen, covers en fuzzy matches worden niet versoepeld.
        verified_catalog_variant = (
            primary_artist_exact
            and wanted_version == spotify_version
            and v200_verified_catalog_title(
                spotify_primary_artist,
                wanted_title_base_for_match,
                spotify_title_base,
            )
        )
        v211_exact_mint = v211_mint_same_single(
            artist, title, spotify_primary_artist, item.get('name', ''),
            (item.get('album') or {}).get('name', '')
        )
        # v241: allow only a COMPLETE 3+-word title differing by the
        # final plural 's'. Full primary/featured artists and the exact
        # recorded version must already agree. No fuzzy/covers bypass.
        v241_plurals_match = v241_plural_equivalent(
            wanted_title_base_for_match, spotify_title_base,
            primary_artist_exact=primary_artist_exact,
            all_credits_present=(missing_feature_count == 0
                                 and not guest_only_catalog_match
                                 and not solo_collab_fallback),
            wanted_version=wanted_version,
            catalog_version=spotify_version,
        )
        structural_title_match = (
            v241_plurals_match
            or (primary_artist_exact and missing_feature_count == 0
                and not solo_collab_fallback and not guest_only_catalog_match
                and wanted_version == spotify_version
                and v264.title_equal(wanted_title_base_for_match, spotify_title_base))
            or v239_title_equivalent(
                wanted_title_for_match, item.get("name", ""),
                primary_artist_exact=primary_artist_exact,
                requested_version=wanted_version,
                candidate_version=spotify_version,
            )
            or v211_exact_mint
            or v207_exact_castle
            or verified_catalog_variant
            or truncated_title_match
            or incomplete_last_word
            or (bool(wanted_identity) and wanted_identity == spotify_identity)
            or (bool(wanted_base_identity)
                and wanted_base_identity == spotify_base_identity)
            or optional_the_equivalent(
                wanted_title_base_for_match,
                spotify_title_base
            )
            or initial_transliteration_equivalent(
                wanted_title_base_for_match,
                spotify_title_base
            )
            or aka_title_equivalent(
                wanted_title_base_for_match,
                spotify_title_base
            )
            or (
                primary_artist_exact
                and leading_preposition_equivalent(
                    wanted_title_base_for_match,
                    spotify_title_base
                )
            )
        )

        # Explicit source and catalog feature suffixes are equivalent only
        # when both name the identical complete guest credit and Spotify
        # independently credits that guest. This also handles one-word songs.
        if (title_feature_artist and primary_artist_exact and not missing_feature_count
                and not guest_only_catalog_match and not solo_collab_fallback
                and wanted_version == spotify_version):
            catalog_core, catalog_guest = split_title_feature(item.get("name", ""))
            if (catalog_guest
                    and v263.identity(catalog_guest) == v263.identity(title_feature_artist)
                    and complete_guest_credit(catalog_guest, [
                        a.get("name", "") for a in spotify_artist_objects[1:]])
                    and v263.identity(catalog_core)
                    and v263.identity(catalog_core) == v263.identity(wanted_title_for_match)):
                structural_title_match = True

        spotify_extension_compacts = {
            title_compact(base)
            for base in title_extension_bases(item.get("name", ""))
            if base
        }

        extension_title_match = (
            wanted_base_compact in spotify_extension_compacts
        )

        # v51: symmetrische verklarende bron-toevoeging. Alleen als de
        # Spotify-titel precies gelijk is aan het volledige hoofdtiteldeel.
        # NOOIT gewone artist/title-prefixmatching of versieaanduidingen.
        def v51_descriptive_parenthesis(long_title, short_title):
            raw = str(long_title or '').strip()
            m = re.fullmatch(r'(.{7,}?)\s*\(([^()]{{4,75}})\)'.replace('{{','{').replace('}}','}'), raw)
            if not m or requested_version(raw):
                return False
            core, description = m.groups()
            if re.search(r'(?i)\b(?:live|acoustic|remix|mix|demo|edit|version|instrumental|session|take)\b', description):
                return False
            return title_compact(core) == title_compact(short_title)

        v51_descriptive_title_match = (
            primary_artist_exact and
            (v51_descriptive_parenthesis(wanted_title_for_match, spotify_title)
             or v51_descriptive_parenthesis(spotify_title, wanted_title_for_match))
        )
        if v51_descriptive_title_match:
            structural_title_match = True

        # v101: Britse/Amerikaanse schrijfwijze + eindinterpunctie.
        # Geen substring- of fuzzy-ontheffing: volledige kerntitel moet gelijk
        # zijn EN de hoofdartiest moet al exact gevalideerd zijn.
        # v201: alleen gelijkwaardige, NIET-LEGE woorden zijn een match.
        # Anders zouden '??' en '!!' na het strippen beide leeg zijn.
        v201_spelling_left = v101_safe_title_spelling(wanted_title_base_for_match)
        v201_spelling_right = v101_safe_title_spelling(spotify_title_base)
        if (primary_artist_exact and v201_spelling_left
                and v201_spelling_left == v201_spelling_right):
            structural_title_match = True

        # v51: klassieke catalogi draaien werknaam en deel om en noemen
        # eventueel toonsoort/componist in de titel. Alleen dezelfde
        # instrumentale suite, hetzelfde nummer en exact dezelfde beweging.
        def v51_classical_equivalent(left, right):
            def identity(text):
                text = normalize(text)
                words = re.findall(r"[a-z0-9]+", text)
                if not ('cello' in words and 'suite' in words and 'prelude' in words):
                    return None
                n = re.search(r"(?:suite\s+(?:no\s*)?|suite\s*#\s*|suite\s*)([1-6])\b", text)
                if not n:
                    return None
                return ('cello suite', n.group(1), 'prelude')
            a, b = identity(left), identity(right)
            return a is not None and a == b

        v51_classical_title_match = (
            primary_artist_exact and
            v51_classical_equivalent(wanted_title_for_match, spotify_title)
        )
        if v51_classical_title_match:
            structural_title_match = True

        # v98: conservatieve klassieke muziek-metadata. Hetzelfde werk,
        # seizoen en deel zijn verplicht. Alleen als de volledige
        # opgegeven componist een Spotify-credit is. Welke uitvoering
        # RadioBox bedoelde, blijft zonder performer in bron onbekend.
        v98_classical_equivalent = (
            primary_artist_exact
            and v98_classical_movement_key(wanted_title_for_match) is not None
            and v98_classical_movement_key(wanted_title_for_match)
                == v98_classical_movement_key(spotify_title)
        )
        if v98_classical_equivalent:
            structural_title_match = True

        # v40: a catalog may prefix a FULL song title with "Theme from".
        # Only permit complete equality of the remaining title (at least
        # two words); never a partial title or an arbitrary soundtrack title.
        def full_theme_from_equivalent(left, right):
            def theme_words(value):
                words = normalize(value).split()
                return [re.sub(r"[^a-z0-9]", "", word) for word in words]

            lhs, rhs = theme_words(left), theme_words(right)
            for longer, shorter in ((lhs, rhs), (rhs, lhs)):
                if (len(shorter) >= 2
                        and longer[:2] == ["theme", "from"]
                        and longer[2:] == shorter):
                    return True
            return False

        theme_title_match = (
            primary_artist_exact
            and full_theme_from_equivalent(
                wanted_title_base_for_match, spotify_title_base
            )
        )

        # v71: beperkte catalogustitel-correctie; korte algemene titels
        # worden buiten dit bevestigde duo NOOIT prefixgewijs gekoppeld.
        if (primary_artist_exact and
                v71_same_song_title(wanted_title_for_match, item.get('name', ''), artist)
                and wanted_base_compact != spotify_base_compact):
            structural_title_match = True

        if (primary_artist_exact and not missing_feature_count
                and wanted_version == spotify_version
                and v265.optional_article_title(wanted_title_base_for_match, spotify_title_base)):
            structural_title_match = True
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version is None and spotify_version is None
                and v265.typo_title(wanted_title_base_for_match, spotify_title_base)):
            structural_title_match = True
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version is None and spotify_version is None
                and v271.exact_title_metadata(title, item.get("name", ""), [a.get("name", "") for a in spotify_artist_objects])):
            structural_title_match = True
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version is None and spotify_version is None
                and (v272.connector_title(title, item.get("name","")) or
                     (v272.numbered_duplicate(artist,title) and
                      v263.identity(v272.numbered_duplicate(artist,title)) == v263.identity(item.get("name",""))))):
            structural_title_match = True
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version is None and spotify_version in (None, "remaster")
                and v272.long_title_reordered(wanted_title_base_for_match, spotify_title_base)):
            structural_title_match = True
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version is None and spotify_version in (None, "remaster")
                and v293.number_equal(wanted_title_base_for_match, spotify_title_base)):
            structural_title_match = True
        if (primary_artist_exact and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version is None and spotify_version is None
                and v297.connector_spelling_equal(wanted_title_base_for_match, spotify_title_base)):
            structural_title_match = True
        if v267_semicolon_match and spotify_compact != wanted_compact and spotify_base_compact != wanted_base_compact:
            v268.reject(matcher_state, item, "semicolon_title_mismatch")
            continue
        if v265_collaboration and (missing_feature_count or guest_only_catalog_match
                or not (spotify_compact == wanted_compact or spotify_base_compact == wanted_base_compact
                        or structural_title_match)):
            v268.reject(matcher_state, item, "collaboration_title_mismatch")
            continue

        # Confidence-klassen zijn belangrijker dan een klein scoreverschil.
        # Een fuzzy kandidaat mag zo nooit een structureel exactere match
        # voorbijsteken door toevallige artiest-/featurebonussen.
        if spotify_compact == wanted_compact:
            title_score = 1.0
            title_confidence = 5

        # Veilige vormvarianten (separator/datum/quote/optioneel "the").
        elif structural_title_match or theme_title_match:
            title_score = 0.997
            title_confidence = 4

        # Exacte basistitel na bekende versie-aanduiding.
        elif spotify_base_compact == wanted_base_compact:
            title_score = 0.99
            title_confidence = 3

        # RadioBox kan een officiële verklarende suffix weglaten.
        elif extension_title_match:
            title_score = 0.985
            title_confidence = 2

        else:
            title_confidence = 1
            title_score = SequenceMatcher(
                None,
                wanted_base_compact,
                spotify_base_compact
            ).ratio()

            # Gecontroleerde rescue voor duidelijke RadioBox-metadatafouten:
            # minstens drie opeenvolgende beginwoorden moeten gelijk zijn.
            # Alleen bruikbaar samen met een zeer sterke artiestmatch.
            wanted_words = wanted_title_base_for_match.split()
            spotify_words = spotify_title_base.split()
            shared_prefix_words = 0
            for left, right in zip(wanted_words, spotify_words):
                if left != right:
                    break
                shared_prefix_words += 1

            if (
                shared_prefix_words >= 3
                and primary_artist_score >= 0.97
                and min(len(wanted_words), len(spotify_words)) >= 4
            ):
                title_score = max(title_score, 0.905)

        # v52.10: een enkele letterfout in een INTERNE titelterm mag
        # dezelfde opname zijn als hoofdartiest en volledige versie EXACT
        # kloppen. Eerste en laatste woord zijn identiek; minimaal 3 woorden,
        # minimaal 12 tekens; geen vrije fuzzy titel- of artiestmatch.
        if title_confidence == 1 and primary_artist_exact \
                and wanted_version == spotify_version:
            _ww = wanted_title_base_for_match.split()
            _sw = spotify_title_base.split()
            if (len(_ww) == len(_sw) and len(_ww) >= 3
                    and len(wanted_base_compact) >= 12
                    and _ww[0] == _sw[0] and _ww[-1] == _sw[-1]):
                _different = [(a, b) for a, b in zip(_ww, _sw) if a != b]
                if (len(_different) == 1
                        and len(_different[0][0]) == len(_different[0][1])
                        and sum(a != b for a, b in zip(*_different[0])) == 1):
                    structural_title_match = True
                    title_score = 0.997
                    title_confidence = 4

        # Adjacent letter transposition in a long title, with exact credits,
        # same recording family and all remaining characters equal.
        if (title_confidence == 1 and primary_artist_exact
                and not missing_feature_count and not guest_only_catalog_match
                and not solo_collab_fallback and wanted_version == spotify_version
                and not wanted_version):
            _left = re.sub(r"\s+", "", wanted_title_base_for_match.casefold())
            _right = re.sub(r"\s+", "", spotify_title_base.casefold())
            if len(_left) == len(_right) and len(_left) >= 12:
                _diff = [i for i, (a, b) in enumerate(zip(_left, _right)) if a != b]
                if (len(_diff) == 2 and _diff[1] == _diff[0] + 1
                        and _left[_diff[0]:_diff[1]+1].isalpha()
                        and _left[_diff[0]:_diff[1]+1] == _right[_diff[0]:_diff[1]+1][::-1]):
                    structural_title_match = True
                    title_score = 0.997
                    title_confidence = 4

        # v51.8: guest-only catalogusmatch uitsluitend bij dezelfde
        # COMPLETE kerntitel. Geen fuzzy overeenkomst en geen
        # gedeeltelijke/verkorte titel; dit voorkomt verkeerde covers.
        if guest_only_catalog_match and not (
            spotify_compact == wanted_compact
            or spotify_base_compact == wanted_base_compact
        ):
            v268.reject(matcher_state, item, "guest_only_title_mismatch")
            continue

        # v51: een artiest op een andere creditpositie is uitsluitend veilig
        # als de VOLLEDIGE hoofd- of kerntitel gelijk is; nooit fuzzy titels.
        if (v51_credit_rescue or v51_named_band_credit) and not (
            spotify_compact == wanted_compact
            or spotify_base_compact == wanted_base_compact
            or structural_title_match
            # Ook bij een extra officiële verklarende ondertitel blijft
            # de volledige hoofdtitel exact verplicht, geen substring.
            or (primary_artist_exact and extension_title_match)
        ):
            v268.reject(matcher_state, item, "title_identity_threshold")
            continue

        # Korte/generieke titels zijn het gevaarlijkst: "Home", "Stay",
        # "Run", "You" enz. mogen niet op een middelmatige fuzzy match landen.
        # Exacte/structurele matches vallen hier niet onder.
        wanted_word_count = len([w for w in normalize(wanted_title_base_for_match).split() if w])
        wanted_identity_len = len(wanted_base_identity)
        if title_confidence == 1:
            if wanted_word_count <= 2 or wanted_identity_len <= 8:
                if title_score < 0.97 or primary_artist_score < 0.97:
                    v268.reject(matcher_state, item, "short_title_threshold")
                    continue
            elif wanted_word_count == 3:
                if title_score < 0.945 or primary_artist_score < 0.94:
                    v268.reject(matcher_state, item, "three_word_title_threshold")
                    continue

        # Harde veiligheidsgrens voor vrije fuzzy matches.
        #
        # Exacte titels en exacte basistitels zijn hierboven al
        # afgehandeld. Een kandidaat met een zwakke titelovereenkomst
        # mag NOOIT worden gekozen alleen omdat de artiest klopt.
        #
        # Dit voorkomt bijvoorbeeld:
        # RadioBox: "Can't Stand Losing You"
        # Spotify:  een ander nummer van dezelfde artiest.
        #
        # 0.90 laat kleine schrijfverschillen toe, maar blokkeert
        # duidelijk andere titels.
        if (
            spotify_compact != wanted_compact
            and spotify_base_compact != wanted_base_compact
            and not structural_title_match
            and not extension_title_match
            and title_score < 0.93
        ):
            v268.reject(matcher_state, item, "title_score_threshold")
            continue

        # =============================================
        # GELDIGE SPOTIFY-MATCH OPSLAAN
        # =============================================
        #
        # Niet meteen het eerste geldige resultaat nemen.
        # Spotify kan een minder goede kandidaat vooraan
        # zetten terwijl een later resultaat beter overeenkomt.
        #
        # De kandidaten worden daarom hieronder beoordeeld
        # op titelkwaliteit. Bij gelijke kwaliteit blijft
        # Spotify's oorspronkelijke volgorde leidend.

        candidate_score = (
            title_score
            + (primary_artist_score * 0.50)
            + (matched_feature_count * 0.12)
        )

        if spotify_compact == wanted_compact:
            candidate_score += 1.00

        elif structural_title_match:
            candidate_score += 0.995

        elif spotify_base_compact == wanted_base_compact:
            candidate_score += 0.99

        elif extension_title_match:
            candidate_score += 0.97

        if album_as_artist_match:
            candidate_score += 0.20

        if primary_artist_contained and not primary_artist_exact:
            candidate_score += 0.08

        candidate_score -= missing_feature_count * 0.12
        if v277_bonus:
            candidate_score -= 0.05  # ordinary exact release wins a tie

        # =============================================
        # VERSIEVOORKEUR
        # =============================================
        #
        # Als RadioBox expliciet een versie vraagt,
        # krijgt dezelfde Spotify-versie voorrang.
        #
        # Voorbeeld:
        # RadioBox: Do I Wanna Know? (live)
        # Spotify:  Do I Wanna Know? - Live at the BBC
        #
        # requested_version() herkent "live" aan beide
        # kanten. De exacte versie krijgt daardoor extra
        # gewicht.
        #
        # v30: gevraagde versie eerst; overige betrouwbare uitvoeringen
        # alleen volgens de vastgelegde fallback-prioriteit.
        # Specifieke benoemde versies en concertlocaties blijven beschermd.
        hard_alternative_versions = {
            "live", "mix", "remix", "acoustic", "demo",
            "instrumental", "reprise", "alternate", "spotify singles",
            "unplugged", "stripped", "session", "take", "mono", "stereo",
            "extended", "piano version", "orchestral version",
            "re-recorded", "sped up", "slowed", "nightcore", "karaoke",
        }
        soft_fallback_versions = {
            "edit", "single version", "album version", "version",
            "bonus track",
        }

        same_core_title = (
            spotify_compact == wanted_compact
            or spotify_base_compact == wanted_base_compact
            or structural_title_match
            or extension_title_match
        )

        # v51.5: gevraagde familie eerst; vervolgens door de gebruiker
        # vastgelegde fallbackvolgorde. Eén Spotify Search blijft één call.
        # "acoustic"/"demo"/"instrumental" krijgen uitsluitend een
        # exacte match: die zijn niet gelijk aan gewone/live-opnames.
        if wanted_named_variant and spotify_named_variant != wanted_named_variant and not v263_fallback:
            # Alleen onbenoemde EP-versie mag matchen met benoemde EP.
            if not (wanted_named_variant == 'ep'
                    and spotify_named_variant
                    and spotify_named_variant.endswith(' ep')):
                v268.reject(matcher_state, item, "named_variant_ranking_guard")
                continue

        def preferred_family(family):
            if family in (None, "ordinary", "original version", "album version",
                          "single version", "version", "bonus track"):
                return "ordinary"
            if family == "remaster":
                return "remaster"
            if family == "live":
                return "live"
            if family in ("mix", "remix"):
                return "mix"
            return family

        wanted_family = preferred_family(wanted_version)
        if v243_remix_original and v272.named_mix_core(title) and wanted_version == "edit":
            wanted_family = "mix"
        candidate_family = preferred_family(spotify_version)
        preferred_order = {
            "ordinary": ["ordinary", "remaster", "ep version", "edit", "edition", "acoustic", "unplugged", "stripped", "spotify singles", "session", "live", "demo", "alternate", "take", "re-recorded", "piano version", "orchestral version", "instrumental", "extended", "mono", "stereo", "mix", "remix", "named version"],
        }
        # Catalogus-/sessieopnames zijn een laatste redmiddel, GEEN gewone
        # studioversies. Bijvoorbeeld "Flume - Spotify Singles" bij FINNEAS.
        # Alleen toelaten als de hoofdartiest en volledige kerntitel exact
        # overeenkomen; de vier bestaande opnamevoorkeuren blijven voorop.
        session_fallbacks = {"spotify singles", "session"}
        # v142d: expliciete Acoustic/Unplugged gaat vóór ordinary.
        # Op latere zoekrondes blijft ordinary een veilige fallback.
        # Andere versieaanvragen behouden hun oude gedrag.
        if _v316_remaster_tier is not None:
            preferred_order[wanted_family] = ["remaster", "ordinary"]
        elif v_bare_live:
            preferred_order[wanted_family] = ["ordinary", "remaster"]
        elif v263_family:
            preferred_order[wanted_family] = [wanted_family] + (["ordinary", "remaster"] if v263_fallback else [])
        elif wanted_family in ("acoustic", "unplugged"):
            preferred_order[wanted_family] = [wanted_family] + [
                x for x in preferred_order["ordinary"] if x != wanted_family
            ]
        elif wanted_family == "instrumental" and v261_requested == "instrumental":
            preferred_order[wanted_family] = ["instrumental"] + (
                ["ordinary", "remaster"] if v261_ordinary_fallback else []
            )
        elif wanted_family == "mix":
            # Exact mix first; only a verified ordinary recording on an
            # existing later attempt, never a different random remix.
            preferred_order[wanted_family] = ["mix"] + (
                ["ordinary", "remaster"] if v243_remix_original else []
            )
        elif wanted_family != "ordinary":
            preferred_order[wanted_family] = preferred_order["ordinary"]
        if wanted_family in preferred_order:
            order = preferred_order[wanted_family]
            if candidate_family in session_fallbacks:
                if not primary_artist_exact or not same_core_title or (
                    spotify_base_compact != wanted_base_compact
                ):
                    v268.reject(matcher_state, item, "session_identity")
                    continue
                version_tier = len(order)
            elif candidate_family in order:
                # v243: never accept original/remaster for a requested remix
                # unless all fallback identity gates were independently met.
                if wanted_family == "mix" and candidate_family != "mix" and not v243_remix_original:
                    v268.reject(matcher_state, item, "remix_fallback_guard")
                    continue
                # Onbekende benoemde versie alleen als de basis ECHT exact is.
                if candidate_family == "named version" and (
                    not primary_artist_exact or spotify_base_compact != wanted_base_compact
                ):
                    v268.reject(matcher_state, item, "named_version_identity")
                    continue
                version_tier = order.index(candidate_family)
            else:
                v268.reject(matcher_state, item, "version_not_allowed")
                continue
            # Gewenste familie gaat vóór credit-tier bij al veilig bevonden matches.
        else:
            # Specifieke uitvoeringen die de gebruiker niet als een van de vier
            # fallbackfamilies heeft beschreven strikt blijven matchen.
            if spotify_version != wanted_version:
                v268.reject(matcher_state, item, "explicit_version_mismatch")
                continue
            version_tier = 0

        if _v316_remaster_tier is not None:
            version_tier = _v316_remaster_tier
        elif (v327_version_parts(title) and not v243_mix_parts(title)
                and not featured_bare_remix and not v297.is_ardor_instrumental(artist, title)
                and primary_artist_exact and not missing_feature_count
                and not guest_only_catalog_match and not solo_collab_fallback
                and spotify_version == wanted_version
                and spotify_compact == wanted_compact):
            # A fully exact requested named edition ranks above the ordinary
            # fallback, even if its legacy family order favored normal songs.
            version_tier = 0
        if candidate_family == wanted_family:
            candidate_score += 0.60
        elif candidate_family == "ordinary":
            candidate_score += 0.30
        elif candidate_family == "remaster":
            candidate_score += 0.24
        elif candidate_family == "live":
            candidate_score -= 0.35
        elif candidate_family == "mix":
            candidate_score -= 0.50

        # Preserve v29's strong fallback checks: a loose title or artist
        # resemblance must never become valid only because of a version suffix.
        if version_tier and (not same_core_title or primary_artist_score < 0.98):
            v268.reject(matcher_state, item, "fallback_identity_threshold")
            continue
        if spotify_version == "arrangement" and not wanted_version:
            v268.reject(matcher_state, item, "arrangement_guard")
            continue
        if spotify_version in soft_fallback_versions and not wanted_version:
            if title_score < 0.985 or primary_artist_score < 0.95:
                v268.reject(matcher_state, item, "soft_version_threshold")
                continue
        if spotify_version == "original version" and not wanted_version:
            if not same_core_title or primary_artist_score < 0.95:
                v268.reject(matcher_state, item, "original_version_identity")
                continue
        if spotify_version == "named version" and not wanted_named_variant:
            # v75: alleen veilig als volledige kern én hoofdartiest exact zijn.
            if not primary_artist_exact or spotify_base_compact != wanted_base_compact:
                v268.reject(matcher_state, item, "named_version_threshold")
                continue
        # Een solo-collab fallback mag nooit een slecht passende titel redden.
        if (solo_collab_fallback or missing_feature_count) and (
            not same_core_title or spotify_base_compact != wanted_base_compact
        ):
            v268.reject(matcher_state, item, "solo_collaboration_title")
            continue

        candidate_isrc = str(
            (item.get("external_ids") or {}).get(
                "isrc",
                ""
            )
        ).strip().upper() or None

        match_reason = {
            5: "exact title",
            4: "structural title",
            3: "exact core title",
            2: "safe catalog suffix",
            1: "high-confidence fuzzy",
        }[title_confidence]

        candidates.append(
            (
                -version_tier,
                feature_tier,
                title_confidence,
                candidate_score,
                -len(candidates),
                item.get("uri"),
                candidate_isrc,
                v277_raw_name,
                ", ".join(a.get("name", "") for a in spotify_artist_objects),
                match_reason,
                spotify_version or "ordinary",
            )
        )

    # v142d: geen stille gewone-versie-fallback in de eerste zoekronde.
    # Alleen een passende Acoustic/Unplugged mag deze ronde door;
    # de gewone opname is toegestaan bij de volgende zoekstrategie.
    if v142_requested_acoustic and search_variant == 0:
        qualifier = v142_requested_acoustic.group(1).lower()
        candidates = [c for c in candidates if c[10] == qualifier]
        if not candidates:
            print("🎸 Akoestische match niet gevonden; gewone versie later proberen.")

    if candidates:
        candidates = v269.rank_candidates(candidates)
        if len(candidates) > 1:
            best, second = candidates[0], candidates[1]
            if v269.ambiguous(best, second, hard_alternative_versions,
                              lambda value: title_identity(title_base(value))):
                LAST_SPOTIFY_TRIAGE = v258_classify(artist, title, items)
                matcher_state["reason"] = "ambiguous_candidates"
                print("🧭 V263: meerdere gelijkwaardige kandidaten; geen willekeurige keuze.")
                return None

        matcher_state["reason"] = ("v317_owner_normal_title_fallback" if _v317_fallback
                                   else candidates[0][9])
        matcher_state["selected"] = next((x for x in items if x.get("uri") == candidates[0][5]), None)
        LAST_SPOTIFY_MATCH_METADATA = (candidates[0][8], candidates[0][7])
        LAST_SPOTIFY_MATCH_ISRC = candidates[0][6]
        print(
            "🎯 Spotify match gekozen: "
            f"{candidates[0][8]} — {candidates[0][7]} "
            f"| {candidates[0][9]} | versie: {candidates[0][10]}"
        )
        return candidates[0][5]

    # v258: diagnostic proximity only, never grants Spotify match approval.
    LAST_SPOTIFY_TRIAGE = v258_classify(artist, title, items)
    matcher_state["reason"] = v265.diagnostics(artist, title, items)
    print(f"🧭 V265 kandidaatbewijs: {matcher_state['reason']}")
    print("🧭 V268 afwijsredenen:", json.dumps(matcher_state.get("rejections", []), ensure_ascii=False))
    print(f"🧪 v258 matcher-triage: {LAST_SPOTIFY_TRIAGE[0]} | zoekstrategie={search_variant}")
    print(f"🧭 V263: {v263.diagnostic(items, artist, title)}")
    print(f"🧭 v80 matcher-diagnose: {v80_failure_reason(items, artist, title)} | zoekstrategie={search_variant}")
    print(f"🧭 v82 afwijsreden: {v82_match_diagnosis(items, artist, title)} | zoekstrategie={search_variant}")
    print(f"🧪 Spotify-query zonder veilige match: {query}")

    if items:
        preview = []
        for item in items[:5]:
            preview_artist = ", ".join(
                a.get("name", "") for a in item.get("artists", []) if a.get("name")
            )
            preview.append(f"{preview_artist} — {item.get('name', '')}")
        if preview:
            print("🧪 Spotify top-kandidaten afgewezen: " + " | ".join(preview))

    return None

def add_tracks(
    playlist_id,
    uris
):

    if not uris:
        return

    # Laatste beveiliging: ook cache/locator mag geblokkeerde opname niet toevoegen.
    blocked = [uri for uri in uris if is_blocked_german_spotify_uri(uri)]
    if blocked:
        raise RuntimeError("v102: geblokkeerde Duitstalige Spotify-opname; niet toegevoegd.")

    for i in range(
        0,
        len(uris),
        100
    ):

        batch = uris[
            i:i + 100
        ]

        # v247: no full playlist scan. Check only the most recent 100 items
        # when this exact URI had an ambiguous POST. Never blindly re-POST.
        current = load_cache()
        pending_map = current.get("__v247_uncertain_playlist_appends")
        if not isinstance(pending_map, dict):
            pending_map = {}
        legacy = current.get("__v242_uncertain_playlist_append")
        if isinstance(legacy, dict) and legacy.get("playlist_id") and legacy.get("uri"):
            pending_map.setdefault(
                str(legacy["playlist_id"]) + "|" + str(legacy["uri"]), legacy
            )
        pending_key = str(playlist_id) + "|" + str(batch[0]) if len(batch) == 1 else ""
        pending = pending_map.get(pending_key)
        # Refill routing can change the destination between attempts. Never
        # POST an unresolved URI into a different volume: the original POST
        # may already have succeeded. Retain the existing retry/cooldown path.
        if len(batch) == 1 and any(
            key != pending_key and isinstance(record, dict)
            and record.get("uri") == batch[0]
            for key, record in pending_map.items()
        ):
            print("v314: onzekere toevoeging in ander volume; geen dubbele POST.")
            return None
        if pending is not None:
            total = _get_playlist_total(playlist_id)
            tail = spotify_request(
                "GET", f"/playlists/{playlist_id}/items",
                params={"limit": 100, "offset": max(0, total - 100)},
            )
            items = tail.get("items") if isinstance(tail, dict) else None
            # A partial or unexpected response must not permit another POST.
            if not isinstance(items, list) or len(items) != min(total, 100):
                raise RuntimeError("Spotify 502-controle onvolledig; geen nieuwe POST.")
            exact_found = any(
                isinstance(entry, dict)
                and isinstance(entry.get("item") or entry.get("track"), dict)
                and (entry.get("item") or entry.get("track")).get("uri") == batch[0]
                for entry in items
            )
            if exact_found:
                fresh = load_cache()
                latest = fresh.get("__v247_uncertain_playlist_appends")
                if not isinstance(latest, dict):
                    latest = {}
                if isinstance(fresh.get("__v242_uncertain_playlist_append"), dict):
                    old = fresh["__v242_uncertain_playlist_append"]
                    latest.setdefault(str(old.get("playlist_id")) + "|" + str(old.get("uri")), old)
                latest.pop(pending_key, None)
                fresh["__v247_uncertain_playlist_appends"] = latest
                if fresh.get("__v242_uncertain_playlist_append") == pending:
                    fresh.pop("__v242_uncertain_playlist_append", None)
                save_cache(fresh)
                print("✅ v247: eerdere Spotify-toevoeging bevestigd in laatste 100; geen tweede POST.")
                return False
            # May have been manually added somewhere earlier. Do not risk
            # duplicates and do not block other sources or future additions.
            print("⏸️ v247: onzekere track niet in laatste 100; dit item uitgesteld, andere bronnen gaan door.")
            return None

        spotify_request(
            "POST",
            f"/playlists/"
            f"{playlist_id}/items",
            json={
                "uris": batch
            }
        )
    return True


def get_track_isrc_from_uri(uri):
    """
    Haal de ISRC van exact één Spotify-track op.

    Wordt alleen gebruikt als de ISRC niet al uit:
    - Spotify Search
    - playlist-cache
    bekend is.

    Dus GEEN bulk-fetch en GEEN extra playlistscan.
    """

    prefix = "spotify:track:"

    if not uri or not uri.startswith(prefix):
        return None

    track_id = uri[len(prefix):].strip()

    if not track_id:
        return None

    data = spotify_request(
        "GET",
        f"/tracks/{track_id}"
    )

    isrc = str(
        (data.get("external_ids") or {}).get(
            "isrc",
            ""
        )
    ).strip().upper()

    return isrc or None


def remove_tracks(
    playlist_id,
    uris
):
    """
    Verwijder alleen exact opgegeven Spotify-URI's.

    Wordt voor automatische dedup uitsluitend aangeroepen
    wanneer verschillende URI's exact dezelfde ISRC hebben.
    """

    uris = [
        uri
        for uri in dict.fromkeys(uris)
        if uri
    ]

    if not uris:
        return

    for i in range(0, len(uris), 100):
        batch = uris[i:i + 100]

        spotify_request(
            "DELETE",
            f"/playlists/"
            f"{playlist_id}/items",
            json={
                "items": [
                    {"uri": uri}
                    for uri in batch
                ]
            }
        )


# =========================
# SPOTIFY RATE-LIMIT RESET
# =========================

def reset_live_sync_after_rate_limit(
    live_queue_file,
    cache
):
    """
    Spotify is tijdelijk geblokkeerd.

    BELANGRIJK:
    - De live queue wordt NOOIT gewist.
    - Het radio-startpunt wordt NIET gereset.
    - De volgende run gaat verder waar deze run
      gebleven was.

    Een Spotify-rate-limit is dus alleen een
    tijdelijke pauze en veroorzaakt geen verlies
    van nummers uit de live queue.
    """

    save_cache(cache)

    print(
        "⏸️ Spotify-rate-limit: live queue blijft behouden."
    )

    print(
        "🛡️ Geen nummers uit de live queue verwijderd."
    )

    print(
        "📻 Radio-startpunt blijft behouden."
    )

    print(
        "▶️ Na de blokkade wordt de bestaande queue "
        "verder verwerkt."
    )


# =========================
# SYNC
# =========================

def normalize_match(value):
    """
    Centrale, veilige normalisatie voor artiest/titel-identiteit.

    Doet alleen schrijfwijze-normalisatie:
    - lowercase
    - accenten verwijderen
    - leestekens als spaties behandelen
    - meerdere spaties samenvoegen

    GEEN fuzzy matching.
    Verschillende nummers blijven dus verschillende nummers.
    """
    import unicodedata

    value = str(value or "").strip().lower()
    # Unicode-okina en modifier-apostrof zijn catalogus-schrijfvarianten.
    value = value.replace("ʻ", "'").replace("ʼ", "'").replace("’", "'")

    value = unicodedata.normalize(
        "NFKD",
        value
    )

    value = "".join(
        char
        for char in value
        if not unicodedata.combining(char)
    )

    for char in [
        ".", ",", "(", ")", "[", "]",
        "{", "}", "_", "+", "–", "—"
    ]:
        value = value.replace(char, " ")

    return " ".join(value.split())


def v71_credit_parts(value):
    """Volledige samenwerkingscredits, zonder een bandnaam zomaar te splitsen."""
    import re
    raw = str(value or '').strip()
    raw = re.sub(r'\s*\(\s*([^()]+?)\s*\)\s*$',
                 lambda m: ' & ' + m.group(1) if re.search(r'(?i)\b(?:and|&|with)\b', m.group(1)) else m.group(0), raw)
    raw = re.sub(r'(?i)\s+\b(?:feat\.?|ft\.?|featuring|with|w/)\s+', ' & ', raw)
    return [normalize_match(x) for x in re.split(r'\s+(?:&|and)\s+|\s*,\s*', raw) if normalize_match(x)]


def v71_core_song_title(value):
    """Alleen duidelijk afgescheiden uitvoeringslabels verwijderen."""
    import re
    raw = str(value or '').strip()
    raw = re.sub(r'(?i)\s*\((?:with|feat\.?|featuring|ft\.?)\s+[^()]+\)\s*$', '', raw)
    suffix = r'(?:\d{4}\s+)?(?:remaster(?:ed)?(?:\s+version)?|live(?:\s+(?:at|in|from)\s+.+)?|acoustic(?:\s+version)?|studio(?:\s+version)?|(?:radio|club|extended|album|single|original)\s+(?:mix|edit|version)|remix|mix|version)'
    old=None
    while old != raw:
        old=raw
        raw=re.sub(r'\s*(?:\(\s*'+suffix+r'\s*\)|\s+[-–—]\s+'+suffix+r')\s*$', '', raw, flags=re.I).strip()
    return normalize_match(raw)


def v71_same_song_title(a, b, artist=''):
    left, right = (v71_core_song_title(v271.bonus_core(x, artist) or v271.short_feature(x))
                   for x in (a, b))
    if left == right:
        return bool(left)
    # Eén expliciet bevestigde RadioBox-verkorting; niet generiek
    # 'Someone' aan 'Someone Else' gelijkstellen.
    known = {'eskobar & heather nova', 'eskobar and heather nova'}
    if normalize_match(artist) in known:
        return {left, right} == {'someone', 'someone new'}
    # v76: dezelfde bewezen RadioBox-correctie voor de duplicaatcontrole.
    # Enkel Jackson Browne; geen algemene For Everyman / To Me-fuzzy match.
    # v77: expliciet bevestigde catalogusverschillen, ook in de
    # duplicaatcontrole. Enkel dezelfde volledige artiest + titelpaar.
    confirmed = {
        'don williams': ({'till the rivers run dry', 'till the rivers all run dry'},),
        'prince': ({'affirmations way back home', 'way back home'},),
    }
    comparable = lambda x: normalize_match(x).replace("'", "").lstrip()
    artist_key = comparable(artist)
    title_pair = {comparable(left), comparable(right)}
    if any(title_pair == set(pair) for pair in confirmed.get(artist_key, ())):
        return True
    if normalize_match(artist) == 'jackson browne':
        if {left, right} == {'sing my songs for everyman', 'sing my songs to me'}:
            return True
    return False


def v71_same_artist_credit(requested, candidate):
    """Bandnaam exact OF volledige gedeelde samenwerking, geen substring."""
    a, b = normalize_match(requested), normalize_match(candidate)
    if a == b:
        return True
    parts_a = v71_credit_parts(requested)
    parts_b = v71_credit_parts(candidate)
    # Eén hoofdartiest plus extra Spotify-gasten is toegestaan;
    # omgekeerd alleen bij volledige expliciete samenwerking.
    return bool(parts_a and parts_b and (
        (len(parts_a) > 1 and set(parts_a).issubset(set(parts_b)))
        or (len(parts_a) == 1 and parts_a[0] == parts_b[0])
    ))


def make_playlist_keys(track):
    """
    Maak meerdere lokale sleutels voor één Spotify-track.

    Hierdoor herkennen we bijvoorbeeld:
    KINGFISHR feat. MATT CORBY - The blade

    ook wanneer Spotify de artiesten afzonderlijk teruggeeft.
    """
    import re

    title = track.get("name", "").strip().lower()

    if not title:
        return set()

    artists = []

    for artist in track.get("artists", []):
        name = normalize_match(
            artist.get("name", "")
        )

        if name:
            artists.append(name)

    keys = set()

    # Alleen de primaire Spotify-artiest krijgt een individuele key.
    # Gastartiesten blijven beschikbaar in de gecombineerde keys.
    if artists:
        keys.add(f"{artists[0]}|||{title}")

    # Gecombineerde vorm: alle Spotify-artiesten samen.
    if artists:
        combined = "|||".join(artists)
        keys.add(f"{combined}|||{title}")

    # Extra gecombineerde vorm met " & ".
    if artists:
        combined_amp = " & ".join(artists)
        keys.add(f"{combined_amp}|||{title}")

    # v71: een nummer mag maar één versie in de playlist hebben.
    # De bestaande volledige metadata-keys blijven behouden.
    raw_title = track.get('name', '')
    primary = (track.get('artists') or [{}])[0].get('name', '')
    core_title = v71_core_song_title(v271.bonus_core(raw_title, primary) or v271.short_feature(raw_title))
    if core_title and artists:
        keys.add(f"{artists[0]}|||{core_title}")
    return keys


def normalize_radio_artists(artist_text):
    """
    Zet Vuurland-artiesten zoals:

    KINGFISHR feat. MATT CORBY

    om naar losse artiestnamen.
    """
    import re

    text = normalize_match(artist_text)

    # &, "and" en komma's kunnen deel uitmaken van één
    # officiële artiestennaam. Alleen echte feature-markers
    # worden hier opgesplitst.
    parts = re.split(
        r"\s+(?:feat\.?|ft\.?|featuring|w/)\s+",
        text
    )

    return [
        part.strip()
        for part in parts
        if part.strip()
    ]


class V323PlaylistKeys(set):
    """Ephemeral, exact candidate index. Never saved to disk or used as new matching rules."""

    def __init__(self, values=()):
        super().__init__(values)
        self._v323_index = None

    def _index(self):
        if self._v323_index is None:
            artists, exact, first, member, titles = {}, {}, {}, {}, {}
            for key in self:
                if "|||" not in key:
                    continue
                artist, title = key.split("|||", 1)
                artists.setdefault(artist, []).append(key)
                titles.setdefault(title, []).append(key)
            for artist in artists:
                exact.setdefault(normalize_match(artist), set()).add(artist)
                parts = v71_credit_parts(artist)
                if parts:
                    first.setdefault(parts[0], set()).add(artist)
                    for part in set(parts):
                        member.setdefault(part, set()).add(artist)
            self._v323_index = artists, exact, first, member, titles
        return self._v323_index

    def artist_candidates(self, requested):
        artists, exact, first, member, _ = self._index()
        matched = set()
        for value in requested:
            matched.update(exact.get(normalize_match(value), ()))
            parts = v71_credit_parts(value)
            if len(parts) == 1:
                matched.update(first.get(parts[0], ()))
            elif len(parts) > 1:
                # The original rule requires the full requested collaboration
                # to be a subset of the saved credit (not a fuzzy match).
                buckets = [member.get(part, set()) for part in set(parts)]
                matched.update(set.intersection(*buckets))
        return (key for artist in matched for key in artists[artist])

    def title_candidates(self, title):
        return self._index()[4].get(title, ())

    # All mutating set operations invalidate the ephemeral index. The
    # historical set remains the single source of truth.
    def add(self, value):
        self._v323_index = None
        return super().add(value)

    def update(self, *values):
        self._v323_index = None
        return super().update(*values)

    def discard(self, value):
        self._v323_index = None
        return super().discard(value)

    def remove(self, value):
        self._v323_index = None
        return super().remove(value)

    def pop(self):
        self._v323_index = None
        return super().pop()

    def clear(self):
        self._v323_index = None
        return super().clear()

    def difference_update(self, *values):
        self._v323_index = None
        return super().difference_update(*values)

    def intersection_update(self, *values):
        self._v323_index = None
        return super().intersection_update(*values)

    def symmetric_difference_update(self, value):
        self._v323_index = None
        return super().symmetric_difference_update(value)

    def __ior__(self, value):
        self._v323_index = None
        return super().__ior__(value)

    def __iand__(self, value):
        self._v323_index = None
        return super().__iand__(value)

    def __isub__(self, value):
        self._v323_index = None
        return super().__isub__(value)

    def __ixor__(self, value):
        self._v323_index = None
        return super().__ixor__(value)


def v323_readonly_matcher():
    """Reuse an index within a helper whose playlist set is read-only."""
    previous = None
    indexed = None

    def matches(artist, title, keys):
        nonlocal previous, indexed
        if isinstance(keys, V323PlaylistKeys):
            return radio_matches_playlist(artist, title, keys)
        if keys is not previous:
            previous = keys
            indexed = V323PlaylistKeys(keys)
        return radio_matches_playlist(artist, title, indexed)
    return matches


def radio_matches_playlist(
    artist_text,
    title,
    playlist_keys
):
    """
    Controleer lokaal of een Vuurland-track
    al in de Spotify-playlist voorkomt.
    """

    import re

    def compact_artist(value):
        normalized = normalize_match(value)

        # Bekende artiestalias:
        # RadioBox: DELVIS
        # Spotify:  Delv!s
        #
        # normalize_match() kan leestekens/spaties anders
        # representeren, daarom vangen we alleen deze expliciet
        # bekende schrijfwijzen op. Dit is GEEN algemene
        # punctuation-insensitive artiestenmatch.
        if normalized in {
            "delvis",
            "delv!s",
            "delv s",
        }:
            return "delvis"

        return "".join(
            normalized.split()
        )

    title = v271.short_feature(v280_verified_radio_title(artist_text, title))
    artist_text = v271.short_feature(artist_text)
    title_feature_match = re.search(
        r"\s*\(?(?:feat\.?|ft\.?|featuring|w/)\s+"
        r"([^\(\)\[\]]+?)\)?\s*$",
        str(title or ""),
        flags=re.IGNORECASE
    )

    playlist_feature_artist = (
        title_feature_match.group(1).strip()
        if title_feature_match
        else None
    )

    playlist_match_title = re.sub(
        r"\s*\(?(?:feat\.?|ft\.?|featuring|w/)\s+"
        r"[^\(\)\[\]]+?\)?\s*$",
        "",
        str(title or ""),
        flags=re.IGNORECASE
    ).strip()

    title_key = normalize_match(
        playlist_match_title
    )

    # Kleine RadioBox/Spotify-schrijfvariant:
    # "Waltz nø2" = "Waltz No. 2"
    #
    # Alleen voor de playlist-dedupcontrole.
    # De algemene Spotify-matcher blijft onaangeraakt.
    title_key = title_key.replace("nø", "no ")

    radio_artists = normalize_radio_artists(
        artist_text
    )

    radio_artists = [
        normalize_match(artist)
        for artist in radio_artists
        if normalize_match(artist)
    ]

    if playlist_feature_artist:
        normalized_playlist_feature = normalize_match(
            playlist_feature_artist
        )

        if (
            normalized_playlist_feature
            and normalized_playlist_feature
            not in radio_artists
        ):
            radio_artists.append(
                normalized_playlist_feature
            )

    if not radio_artists or not title_key:
        return False

    # v71: deel dezelfde lied-identiteit over gewone, live-, remaster-
    # en mixversies. Een Spotify-song met een andere ISRC is geen reden
    # om hetzelfde lied opnieuw toe te voegen.
    candidate_lookup = getattr(playlist_keys, "artist_candidates", None)
    candidates = (candidate_lookup([*radio_artists, artist_text])
                  if candidate_lookup else playlist_keys)
    for key in candidates:
        if '|||' not in key:
            continue
        saved_artist, saved_title = key.split('|||', 1)
        # Re-evaluate the exact legacy predicates; only enumeration is faster.
        # The cheap artist check comes before the version-aware title check.
        if (any(v71_same_artist_credit(a, saved_artist) for a in radio_artists)
                or v71_same_artist_credit(artist_text, saved_artist)) and (
                v71_same_song_title(playlist_match_title, saved_title, artist_text)):
            return True

    # Elke afzonderlijke artiest controleren.
    for artist in radio_artists:

        if f"{artist}|||{title_key}" in playlist_keys:
            return True

        # Ook schrijfwijzen met/zonder spaties.
        compact_key = compact_artist(artist)

        title_lookup = getattr(playlist_keys, "title_candidates", None)
        for playlist_key in (title_lookup(title_key) if title_lookup else playlist_keys):

            if "|||" not in playlist_key:
                continue

            playlist_artist, playlist_title = (
                playlist_key.split("|||", 1)
            )

            if playlist_title != title_key:
                continue

            if compact_artist(
                playlist_artist
            ) == compact_key:
                return True

    # Gecombineerde artiesten vergelijken.
    combined = "|||".join(radio_artists)

    if f"{combined}|||{title_key}" in playlist_keys:
        return True

    combined_amp = " & ".join(radio_artists)

    if f"{combined_amp}|||{title_key}" in playlist_keys:
        return True

    return False




# v48: Alleen duidelijke interview-fragmenten blokkeren. Geen gewone
# muziektitels met het woord "interview" midden in de titel uitsluiten.
def is_interview_fragment(title):
    title = str(title or "").strip()
    title = re.sub(r"^[\s\[\(]*", "", title)
    # v52.2: duidelijke archief-placeholders filteren vóór de Spotify Search.
    if re.fullmatch(
        r"(?i)\s*(?:unknown[ -]+(?:song|track|title)|(?:song|track|title)[ -]+unknown|"
        r"onbekend[ -]+nummer|nummer[ -]+onbekend|onbekende[ -]+titel|"
        r"(?:no|geen)[ -]+(?:song[ -]+)?title)\s*",
        title,
    ):
        return True
    if re.fullmatch(r"(?i)\s*(?:sessie|session|interview\s*[+&]\s*sessie)\s*", title):
        return True
    return bool(re.match(
        r"(?i)^interview(?:\s*(?:\(|\[|:|[-–—]|with\b|met\b|w/\b|\d{1,3}\b)|\s*$)",
        title,
    ))


# v47: RadioBox-ingestie en herprobeerbare missers zonder extra Spotify Search.
def _v47_key(artist, title):
    return f"{normalize_match(artist)}|||{normalize_match(title)}"


def v47_collect_radio_history(radio_sources, cache, seen, live_queue, matching_version=34):
    """Ingest every visible unique RadioBox track, without spending Spotify Search.

    Persistently register each observed title, so repeats do not use extra work.
    Never mark an unsuccessful search as completed: failed items live in a
    separate retry register until they can be retried.
    """
    discovered = cache.setdefault("__v47_radio_discovered", {})
    # v69: bij nieuwe start: markeer bestaande zichtbare RadioBox-historiek
    # als reeds gezien. Enkel het nú gespeelde nummer per bron is nieuw.
    # v93: scan na bootstrap de volledige zichtbare historiek zodat ook
    # tussen twee controles uitgezonden nummers geregistreerd worden.
    if cache.get("__v69_radio_only_fresh_start") and not cache.get("__v69_bootstrap_complete"):
        # Bij tijdelijke RadioBox-storing geen lege beginmeting vastleggen.
        if any(not src.get("tracks") for src in radio_sources):
            print("⏳ v69: eerste RadioBox-meting onvolledig; wacht op beide zenders.")
            return 0
        for src in radio_sources:
            tracks = src.get("tracks", [])
            existing = {_v47_key(a, t) for a, t in tracks[1:] if a and t}
            discovered[src["id"]] = sorted(existing)
        cache["__v69_bootstrap_complete"] = True
        print("🆕 v69: historische RadioBox-titels genegeerd; start bij de nieuwste radio-uitzendingen.")
    failed = cache.setdefault("__v47_failed_tracks", {})
    known_queue = {_v47_key(x.get("artist", ""), x.get("title", ""))
                   for x in live_queue if isinstance(x, dict)}
    newly_queued = 0
    for source in radio_sources:
        sid = source["id"]
        source_seen = set(discovered.get(sid, []))
        to_prepend = []
        scanned = 0
        # v93: ALLE zichtbare radioplays inlezen, niet slechts twaalf.
        visible_tracks = source["tracks"]
        for artist, title in visible_tracks:
            artist, title = artist.strip(), title.strip()
            if not artist or not title:
                continue
            key = _v47_key(artist, title)
            if (skip_unavailable_radio_x_recording(sid, artist, title)
                    or skip_unavailable_dkfm_edge_recording(sid, artist, title)):
                source_seen.add(key)
                continue
            if is_interview_fragment(title):
                source_seen.add(key)
                continue
            if key in source_seen:
                continue
            scanned += 1
            source_seen.add(key)
            if key in seen or key in known_queue:
                continue
            cached_failed = cache.get(f"__not_found_v{matching_version}__" + key)
            if cached_failed is not None:
                # Ook historische missers uit v46 blijven terugkomen.
                failed.setdefault(key, {"artist": artist, "title": title, "source": sid,
                                        "failed_at": cached_failed})
                continue
            to_prepend.append({"artist": artist, "title": title, "source": sid})
            known_queue.add(key)
        # v95: RadioBox levert nieuwste eerst; zet ontdekte nummers
        # chronologisch (oudste eerst) ACHTERAAN in de blijvende queue.
        live_queue.extend(reversed(to_prepend))
        newly_queued += len(to_prepend)
        discovered[sid] = sorted(source_seen)
        print(f"📚 {source['name']}: {scanned} nog niet eerder gescande titels; "
              f"{len(to_prepend)} toegevoegd aan wachtrij (hele zichtbare historiek).")
    return newly_queued


# v96: Detecteer nieuwe uitzendingen via de VORIGE RadioBox-meting,
# niet via het levenslange ontdekkingsgeheugen van v47.
def v96_collect_live_plays(radio_sources, cache, seen, live_queue,
                           matching_version=35, playlist_keys_factory=set):
    snapshots = cache.setdefault("__v96_radio_snapshots", {})
    snapshot_times = cache.setdefault("__v174_radio_snapshot_times", {})
    scan_complete = cache.get("__v159_rebuild_scanned") == "vuurland-live-only-rescan-v172-2026-10-29"
    playlist_keys = playlist_keys_factory(cache.get("__playlist_keys", [])) if scan_complete else playlist_keys_factory()
    known_queue = {_v47_key(x.get("artist", ""), x.get("title", ""))
                   for x in live_queue if isinstance(x, dict)}
    discovered = cache.setdefault("__v47_radio_discovered", {})
    added = 0
    health = cache.setdefault("__v277_source_health", {})
    for source in radio_sources:
        sid = source["id"]
        station_health = health.setdefault(sid, {})
        station_health.update(last_attempt=source.get("polled_at", time.time()),
                              poll_seconds=source.get("poll_seconds"))
        tracks = [(str(v110_correct_radio_artist(a, sid)).strip(), str(t).strip())
                  for a, t in source.get("tracks", []) if a and t]
        if not tracks:
            station_health.update(status="empty_or_unavailable", visible=0, arrivals=0, accepted=0, rejected=0)
            print(f"⏳ v96 {source['name']}: lege bronmeting; vorige stand behouden.")
            continue
        current = [(_v47_key(a, t), a, t) for a, t in tracks]
        old = snapshots.get(sid)
        if sid == "post_rock_nation":
            arrivals = v275.new_arrivals(source["tracks"], current, cache)
        elif sid == "caprice_post_metal":
            arrivals = v282.new_arrivals(source["tracks"], current, cache)
        elif sid == "caprice_indie_folk":
            from v290_caprice_indie_folk import new_arrivals as folk_arrivals
            arrivals = folk_arrivals(source["tracks"], current, cache)
        elif sid in ("caprice_dream_pop", "caprice_shoegaze", "caprice_post_rock", "caprice_post_punk", "caprice_trip_hop", "caprice_chillwave", "caprice_indie_rock", "caprice_indie_electronic", "caprice_darkwave", "caprice_math_rock", "caprice_psychedelic_rock", "caprice_space_rock", "caprice_britpop", "caprice_new_wave", "caprice_chamber_pop", "caprice_idm_ambient", "caprice_downtempo", "caprice_art_rock", "caprice_gothic_rock", "caprice_synthpop", "caprice_slowcore", "caprice_indie_twee"):
            arrivals = v318.new_arrivals(sid, source["tracks"], current, cache)
        elif sid == "wa3_psyrock":
            arrivals = v301.new_arrivals(source["tracks"], current, cache)
        elif sid == "kexp_astral_plane":
            arrivals = v302.new_arrivals(source["tracks"], current, cache)
        elif sid == "kexp_mechanical_breakdown":
            arrivals = v302.mechanical_arrivals(source["tracks"], current, cache)
        elif sid == "kexp_pacific_notions":
            arrivals = v302.pacific_arrivals(source["tracks"], current, cache)
        elif sid == "pinguin_indie":
            arrivals = v287.new_arrivals(current, old, snapshot_times.get(sid), source.get("polled_at", time.time()))
        elif not isinstance(old, list):
            if sid in RADIO_SOURCE_ORDER:
                arrivals = []
                print(f"🕒 {source['name']}: live-nulmeting; bestaande RadioBox-historiek niet ingehaald.")
            elif sid in ("radio_x_chilled", "radio_x_main", "indie_select", "championship_vinyl", "dark_edge",
                       "dreampop_radio", "radio_indie_alternative", "dkfm_edge", "dkfm_shoegaze", "dkfm_classic"):
                # Nieuwe bronnen: eerste meting is uitsluitend een nulmeting.
                arrivals = []
                print(f"🕒 v96 {source['name']}: nulmeting; geen oude uitzendingen ingehaald.")
            else:
                # Bestaande bronnen: oorspronkelijk v98.1-gedrag behouden.
                arrivals = current[:12]
                print(f"🕒 v96 {source['name']}: recente 12 nummers bij start nagekeken.")
        else:
            previous = set(old)
            # De eerste gemeenschappelijke titel is de grens tussen de vorige
            # en de nieuwe meting; niets van vóór die grens inhalen.
            # v182: vergelijk de VOLGORDE van opeenvolgende plays, niet
            # alleen het eerste bekende liedje. Een herhaling die al in de
            # vorige 100 stond is geen betrouwbaar grenspunt en kon verse
            # Vuurland-plays ten onrechte verbergen.
            current_keys = [key for key, _, _ in current]
            best_overlap = (0, None)
            for i in range(len(current_keys)):
                for j in range(len(old)):
                    n = 0
                    while (i + n < len(current_keys) and j + n < len(old)
                           and current_keys[i + n] == old[j + n]):
                        n += 1
                    if n >= 2 and (n > best_overlap[0]
                                   or (n == best_overlap[0]
                                       and (best_overlap[1] is None or i < best_overlap[1]))):
                        best_overlap = (n, i)
            boundary = best_overlap[1]
            # Een pas gestarte bron heeft soms nog maar één ankertrack.
            if boundary is None and len(old) == 1:
                boundary = next((i for i, key in enumerate(current_keys)
                                 if key == old[0]), None)
            if boundary is None:
                # A brief feed refresh can replace every visible row. Recover
                # only the newest few plays when our previous scan was recent;
                # after a long outage, reset rather than import old history.
                previous_at = float(snapshot_times.get(sid, 0) or 0)
                elapsed = time.time() - previous_at if previous_at else float("inf")
                if sid in RADIO_SOURCE_ORDER and 0 <= elapsed <= 240:
                    arrivals = current[:3]
                    print(f"⚠️ v174 {source['name']}: geen overlap na {elapsed:.0f}s; maximaal 3 nieuwste plays hersteld.")
                else:
                    arrivals = []
                    print(f"⚠️ v96 {source['name']}: geen overlap na lange/onbekende pauze; nieuwe nulmeting.")
            else:
                arrivals = current[:boundary]
        # v114: verklaar elke nieuwe uitzending en controleer FIFO-append.
        accepted = 0
        queue_length_before = len(live_queue)
        queue_prefix_before = list(live_queue)
        reasons = {}
        seen_this_scan = set()
        for key, artist, title in reversed(arrivals):
            if v276_non_music(sid, artist, title):
                reason = "v276: jingle/reclame/spraakfragment"
            elif (skip_unavailable_radio_x_recording(sid, artist, title)
                    or skip_unavailable_dkfm_edge_recording(sid, artist, title)):
                reason = "v253: door gebruiker bevestigd niet beschikbaar op Spotify"
            elif v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS:
                reason = "expliciet uitgesloten nummer (alle bronnen)"
            elif sid != "dark_edge" and global_music_reject_reason(artist, title):
                reason = "globaal uitgesloten muziek: " + global_music_reject_reason(artist, title)
            elif sid == "dark_edge" and not dark_edge_track_allowed(artist, title):
                reason = "Dark Edge: Roemeense titel of Avicii geweerd"
            elif key in seen_this_scan:
                reason = "herhaling binnen deze bronmeting"
            else:
                seen_this_scan.add(key)
                if sid == "indie_select" and indie_select_blocks_german(artist, title):
                    reason = "Indie Select: Duitstalig geblokkeerd"
                elif sid != "dark_edge" and is_confirmed_german_vocal(artist, title):
                    reason = "bevestigde Duitse zang"
                elif is_interview_fragment(title):
                    reason = "interviewfragment"
                elif key in known_queue:
                    reason = "staat al in live queue"
                elif key in seen and sid not in RADIO_SOURCE_ORDER:
                    # Oude seen-state van voor v169 mag de vier nieuwe radiofeeds
                    # niet blokkeren. Spotify-dedupe en FIFO-dedupe blijven actief.
                    reason = "al eerder verwerkt (seen-geheugen)"
                elif key in playlist_keys or radio_matches_playlist(artist, title, playlist_keys):
                    reason = "staat al in Spotify-playlist (cache)"
                elif key in cache.get("__v51_radio_unmatched", {}):
                    # v195: uitsluitend een ECHT nieuw waargenomen radio-play,
                    # met bestaande filters en FIFO-/playlist-dedupe al toegepast.
                    # Geparkeerde missers krijgen hoogstens 1 poging per 30 dagen,
                    # en globaal maximaal 1 nieuwe release per 24 uur.
                    if v195_release_parked_replay(cache, key, artist, title, sid):
                        live_queue.append({"artist": artist, "title": title, "source": sid,
                                           "_v34_search_variant": 0, "_v270_retry": True})
                        known_queue.add(key)
                        accepted += 1
                        reason = f"v195 opnieuw uitgezonden: veilige FIFO-herkansing (positie {len(live_queue)})"
                    else:
                        reason = "geparkeerd: v195-herkansing nog niet toegestaan"
                elif cache.get(f"__not_found_v{matching_version}__" + key) is not None:
                    reason = "bestaande niet-gevondenregistratie"
                else:
                    live_queue.append({"artist": artist, "title": title, "source": sid})
                    known_queue.add(key)
                    accepted += 1
                    reason = f"ACHTERAAN toegevoegd (positie {len(live_queue)})"
            reasons[reason] = reasons.get(reason, 0) + 1
            print(f"🔍 v114 {source['name']}: {artist} — {title} → {reason}")
        # Append mag nooit bestaande queue-items verplaatsen of verwijderen.
        if (len(live_queue) != queue_length_before + accepted
                or live_queue[:queue_length_before] != queue_prefix_before):
            raise RuntimeError(f"v114 FIFO-integriteitscontrole mislukt: {sid}")
        if arrivals:
            print(f"🧾 v114 {source['name']}: " + "; ".join(
                f"{reason}={count}" for reason, count in reasons.items()))
        print(f"📥 v114 {source['name']}: bestaande {queue_length_before} queue-items "
              f"behouden; {accepted} achteraan toegevoegd; nu {len(live_queue)}.")
        added += accepted
        discovered[sid] = sorted(set(discovered.get(sid, [])) | {k for k, _, _ in current})
        snapshots[sid] = [k for k, _, _ in current[:100]]
        snapshot_times[sid] = time.time()
        station_health.update(status="ok", last_ok=source.get("polled_at", snapshot_times[sid]),
                              visible=len(tracks), arrivals=len(arrivals), accepted=accepted,
                              rejected=len(arrivals) - accepted)
        print(f"📚 v96 {source['name']}: {len(arrivals)} recente uitzending(en) sinds vorige meting; "
              f"{accepted} toegevoegd aan live queue.")
    return added


def v167_restore_four_radio_histories(cache, live_queue, playlist_keys):
    """After a fresh Spotify scan, replay previously observed tracks from four active sources.

    Never replay an inactive radio. Keep FIFO, skip playlist matches, and
    preserve existing queue and Spotify 429 safety gates.
    """
    token = "four-radio-histories-after-fresh-playlist-scan-2026-10-28"
    if cache.get("__v167_four_histories_restored") == token:
        return 0
    discovered = cache.get("__v47_radio_discovered", {})
    if not isinstance(discovered, dict):
        discovered = {}
    queued = {_v47_key(row.get("artist", ""), row.get("title", ""))
              for row in live_queue if isinstance(row, dict)}
    added = 0
    for sid in RADIO_SOURCE_ORDER:
        history = discovered.get(sid, [])
        if not isinstance(history, list):
            continue
        for key in history:
            if not isinstance(key, str) or "|||" not in key:
                continue
            artist, title = key.split("|||", 1)
            if not artist or not title or key in queued or key in playlist_keys:
                continue
            if radio_matches_playlist(artist, title, playlist_keys):
                continue
            if is_interview_fragment(title) or is_confirmed_german_vocal(artist, title):
                continue
            if v140_is_unwanted_language_title(title, artist):
                continue
            if v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS:
                continue
            if sid == "radio_britannia" and normalize_match(artist) in (
                    "daniel roggiano", "radio britannia"):
                continue
            live_queue.append({"artist": artist, "title": title, "source": sid})
            queued.add(key)
            added += 1
    v116_stamp_fifo(live_queue, cache)
    atomic_save_json(os.path.join(DATA_DIR, "vuurland_live_queue.json"),
                     live_queue, indent=2, ensure_ascii=False)
    cache["__v167_four_histories_restored"] = token
    save_cache(cache)
    print(f"♻️ v167: {added} eerder gedraaide ontbrekende nummers uit vier bronnen terug in FIFO.")
    return added


def v160_restore_vuurland_history(cache, live_queue, playlist_keys):
    """Herstel eerder ECHT waargenomen Vuurland-uitzendingen na playlist-rebuild.

    De overige elf bronnen blijven ongewijzigd. Niets uit queue of Spotify
    verwijderen; volledige Spotify-playlistscan moet al afgerond zijn.
    """
    token = "vuurland-history-after-manual-rebuild-2026-10-28"
    if cache.get("__v160_vuurland_history_restored") == token:
        return 0
    discovered = cache.get("__v47_radio_discovered", {})
    previous = discovered.get("vuurland", []) if isinstance(discovered, dict) else []
    archived = cache.get("__v95_archived_pre_live_queue", [])
    keys = set()
    for raw in previous if isinstance(previous, list) else []:
        if isinstance(raw, str) and "|||" in raw:
            keys.add(raw)
    for row in archived if isinstance(archived, list) else []:
        if isinstance(row, dict) and row.get("source") == "vuurland":
            keys.add(_v47_key(row.get("artist", ""), row.get("title", "")))

    queued = {_v47_key(row.get("artist", ""), row.get("title", ""))
              for row in live_queue if isinstance(row, dict)}
    appended = 0
    for key in sorted(keys):
        parts = key.split("|||", 1)
        if len(parts) != 2 or not all(parts):
            continue
        artist, title = parts
        if (key in queued or key in playlist_keys
                or radio_matches_playlist(artist, title, playlist_keys)):
            continue
        if is_confirmed_german_vocal(artist, title):
            continue
        if v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS:
            continue
        live_queue.append({"artist": artist, "title": title, "source": "vuurland"})
        queued.add(key)
        appended += 1
    v116_stamp_fifo(live_queue, cache)
    # Pas als de queue opnieuw duurzaam is opgeslagen, is de herstart compleet.
    atomic_save_json("vuurland_live_queue.json", live_queue, indent=2, ensure_ascii=False)
    cache["__v160_vuurland_history_restored"] = token
    save_cache(cache)
    print(f"♻️ v160: {appended} eerder gedraaide Vuurland-nummers "
          "hersteld naar gedeelde FIFO (andere bronnen behouden).")
    return appended


# v50: Duyster-missers verdwijnen na de volledige set zoekstrategieën
# uit de shuffle. Bewaar ze afzonderlijk zodat we ze bij een latere
# algemene matcherverbetering gecontroleerd opnieuw kunnen beoordelen.
def v50_archive_duyster_miss(cache, artist, title, now=None):
    now = time.time() if now is None else now
    key = _v47_key(artist, title)
    cache.setdefault("__v50_duyster_unmatched", {}).setdefault(key, {
        "artist": artist, "title": title, "failed_at": int(now),
        "matching_version": 34,
    })
    cache.setdefault("__v47_failed_tracks", {}).pop(key, None)
    return key


def v50_clean_duyster_retries(cache, live_queue):
    """Migrate old exhausted Duyster retries and remove their queued copies."""
    blocked = cache.setdefault("__v50_duyster_unmatched", {})
    failed = cache.setdefault("__v47_failed_tracks", {})
    newly_blocked = 0
    for key, entry in list(failed.items()):
        if not isinstance(entry, dict) or entry.get("source") != "duyster":
            continue
        if key not in blocked:
            v50_archive_duyster_miss(cache, entry.get("artist", ""),
                                    entry.get("title", ""), entry.get("failed_at"))
            newly_blocked += 1
        failed.pop(key, None)
    before = len(live_queue)
    live_queue[:] = [item for item in live_queue if not (
        isinstance(item, dict) and item.get("source") == "duyster" and
        _v47_key(item.get("artist", ""), item.get("title", "")) in blocked
    )]
    return newly_blocked, before - len(live_queue)


# Geef nieuwe Duyster-archiefnummers voorrang op oude, mislukte matches.
# Het historisch archief zelf blijft volledig onaangeraakt.
DUYSTER_OLD_MISS_RECHECK_INTERVAL = 6 * 3600


def v51_revisit_archived(cache, seen, live_queue, matching_version=35, batch=1):
    """Herbekijk oude Duyster-missers zonder de gewone shuffle te verdringen.

    Per oude misser maximaal één herstelreeks in deze matcher-versie.
    Hoogstens één nieuwe oude-misser-hercontrole per zes uur. De laatst
    ingeplande tijd wordt in de bestaande persistente cache bewaard.
    """
    now = int(time.time())
    last = cache.get("__duyster_old_miss_last_recheck_at", 0)
    try:
        last = int(last)
    except (ValueError, TypeError):
        last = 0
    if last > now or (last and now - last < DUYSTER_OLD_MISS_RECHECK_INTERVAL):
        return 0

    archive = cache.setdefault("__v50_duyster_unmatched", {})
    inspected = cache.setdefault("__v51_archived_inspected", [])
    inspected_keys = set(inspected)
    active = {_v47_key(x.get('artist',''), x.get('title',''))
              for x in live_queue if isinstance(x,dict)}
    # Hoogstens één oude hercontrole tegelijk, naast de gewone Duyster-shuffle.
    already_rechecking = sum(bool(isinstance(x,dict) and x.get('_v51_archive_recheck')) for x in live_queue)
    if already_rechecking >= 1:
        return 0
    batch = min(batch, 1)
    issued = 0
    for key, entry in list(archive.items()):
        if issued >= batch:
            break
        if key in inspected_keys or key in active or key in seen:
            continue
        if not isinstance(entry,dict) or is_interview_fragment(entry.get('title','')):
            inspected.append(key)
            continue
        artist, title = entry.get('artist',''), entry.get('title','')
        if not artist or not title:
            inspected.append(key)
            continue
        inspected.append(key)  # vóór zoeken persistente markering
        archive.pop(key,None)  # Duyster mag opnieuw één keer zoeken
        cache.pop(f'__not_found_v{matching_version}__'+key,None)
        live_queue.append({'artist':artist,'title':title,'source':'duyster',
                           '_v51_archive_recheck': True, '_v34_search_variant': 0})
        issued += 1
        cache["__duyster_old_miss_last_recheck_at"] = now
    return issued


RADIO_FAILED_SEARCH_LIMIT = 5


def v51_radio_failure_key(artist, title):
    return _v47_key(artist, title)


def v51_radio_failed_count(cache, artist, title):
    return int(cache.get('__v51_radio_failed_searches', {}).get(
        v51_radio_failure_key(artist, title), 0) or 0)


def v51_radio_park(cache, artist, title, source, attempts):
    key = v51_radio_failure_key(artist, title)
    cache.setdefault('__v51_radio_unmatched', {})[key] = {
        'artist': artist, 'title': title, 'source': source,
        'failed_at': int(time.time()), 'matching_version': 35,
        'failed_searches': attempts,
    }
    cache.setdefault('__v47_failed_tracks', {}).pop(key, None)


def v51_release_old_radio_failures(cache, limit=1):
    """Gefaseerde herstelronde voor radio-missers van vóór matcher v51.

    Verlaagt alleen hun wachttijd; de bestaande v47-retryfunctie bewaakt
    queue-duplicaten en bronverdeling. Geen nieuwe Spotify Search op zich.
    """
    failed = cache.setdefault('__v47_failed_tracks', {})
    if '__v51_radio_release_pending' not in cache:
        cache['__v51_radio_release_pending'] = [
            key for key, entry in failed.items()
            if isinstance(entry,dict) and entry.get('source') in ('vuurland','mellow_mix','big_sonic_heaven')
        ]
    pending = cache['__v51_radio_release_pending']
    released = 0
    while pending and released < limit:
        key = pending.pop(0)
        if key not in failed:
            continue
        if key in cache.get('__v51_radio_unmatched', {}):
            continue
        # Een oude misser met vijf geregistreerde mislukte searches niet vrijgeven.
        if int(cache.get('__v51_radio_failed_searches', {}).get(key, 0) or 0) >= RADIO_FAILED_SEARCH_LIMIT:
            entry = failed.get(key, {})
            v51_radio_park(cache, entry.get('artist', ''), entry.get('title', ''),
                           entry.get('source', 'vuurland'), RADIO_FAILED_SEARCH_LIMIT)
            continue
        failed[key]['failed_at'] = 0
        cache.pop('__not_found_v35__'+key,None)
        cache.pop('__not_found_v34__'+key,None)
        released += 1
    return released


def v47_restore_retries(cache, seen, live_queue, now=None, cooldown=86400, max_per_run=4):
    """Restore failed songs after their cooldown, no perpetual silent loss."""
    now = time.time() if now is None else now
    failed = cache.setdefault("__v47_failed_tracks", {})
    known = {_v47_key(x.get("artist", ""), x.get("title", ""))
             for x in live_queue if isinstance(x, dict)}
    count = 0
    for key, entry in list(failed.items()):
        if isinstance(entry, dict) and entry.get("source") == "duyster":
            v50_archive_duyster_miss(cache, entry.get("artist", ""),
                                    entry.get("title", ""), entry.get("failed_at"))
            failed.pop(key, None)
            continue
        if is_interview_fragment(entry.get("title", "")):
            del failed[key]
            continue
        if key in cache.get('__v51_radio_unmatched', {}):
            del failed[key]
            continue
        if key in seen:
            del failed[key]
            continue
        if key in known:
            del failed[key]
            continue
        try:
            last_failed = float(entry.get("failed_at", 0))
        except (TypeError, ValueError):
            last_failed = now
        if now < last_failed + cooldown or count >= max_per_run:
            continue
        live_queue.append({"artist": entry["artist"], "title": entry["title"],
                           "source": entry.get("source", "duyster"), "_v270_retry": True})
        known.add(key)
        del failed[key]
        count += 1
    return count


def v47_remember_failed(cache, artist, title, source, now=None):
    if is_interview_fragment(title):
        return
    if source == "duyster":
        v50_archive_duyster_miss(cache, artist, title, now)
        return
    now = time.time() if now is None else now
    key = _v47_key(artist, title)
    if v51_radio_failed_count(cache, artist, title) >= RADIO_FAILED_SEARCH_LIMIT:
        v51_radio_park(cache, artist, title, source,
                       v51_radio_failed_count(cache, artist, title))
        return
    # Niet elke dag dezelfde radio-misser opnieuw: twee VOLLEDIGE reeksen
    # van drie zoekstrategieën, daarna in controleerbaar archief parkeren.
    cycles = cache.setdefault('__v51_radio_failed_cycles', {})
    cycle_count = int(cycles.get(key,0)) + 1
    cycles[key] = cycle_count
    if cycle_count >= 2:
        cache.setdefault('__v51_radio_unmatched', {})[key] = {
            'artist': artist, 'title': title, 'source': source,
            'failed_at': int(now), 'matching_version': 35,
            'full_search_cycles': cycle_count,
        }
        cache.setdefault('__v47_failed_tracks', {}).pop(key,None)
        return
    cache.setdefault("__v47_failed_tracks", {})[key] = {
        "artist": artist, "title": title, "source": source, "failed_at": int(now)}

def load_duyster_confirmed_links(csv_path):
    """Read-only. Only exact archive identities from the audited strict proposal CSV.

    Ambiguous identities are excluded rather than arbitrarily picking a recording.
    The file must be deployed explicitly next to vuurland_sync.py.
    """
    import pathlib
    path = pathlib.Path(csv_path)
    if not path.is_file():
        print('ℹ️ Duyster-koppeltabel ontbreekt: normale matcher blijft actief.')
        return {}
    links, ambiguous = {}, set()
    try:
        with path.open('r', newline='', encoding='utf-8-sig') as handle:
            for row in csv.DictReader(handle):
                if row.get('controle_status') != 'strikt_koppelvoorstel':
                    continue
                if str(row.get('is_playable_api', '')).lower() != 'true':
                    continue
                tid = str(row.get('spotify_track_id') or '').strip()
                isrc = str(row.get('isrc') or '').strip().upper()
                if not re.fullmatch(r'[a-zA-Z0-9]{22}', tid):
                    continue
                if not re.fullmatch(r'[a-zA-Z0-9]{12}', isrc):
                    continue
                if str(row.get('spotify_url') or '').strip() != 'https://open.spotify.com/track/' + tid:
                    continue
                artist, title = str(row.get('artist') or ''), str(row.get('title') or '')
                if (normalize_match(artist) != normalize_match(row.get('spotify_artiest')) or
                        normalize_match(title) != normalize_match(row.get('spotify_titel'))):
                    continue
                key = f'{normalize_match(artist)}|||{normalize_match(title)}'
                proposed = ('spotify:track:' + tid, isrc)
                if key in links and links[key] != proposed:
                    ambiguous.add(key)
                else:
                    links[key] = proposed
    except (OSError, UnicodeError, csv.Error) as error:
        print(f'⚠️ Duyster-koppeltabel onleesbaar ({error}); normale matcher blijft actief.')
        return {}
    for key in ambiguous:
        links.pop(key, None)
    print(f'🔗 Duyster: {len(links)} gecontroleerde archiefkoppelingen geladen; '
          f'{len(ambiguous)} conflicten geweerd. Geen Spotify Search.')
    return links


# v78: eenmalige inhaalprioriteit voor gecontroleerde v77-matcherherstellingen.
# Geen directe Spotify-toevoegingen: alle gewone playlist-, duplicaat-,
# afspeelbaarheids- en API-controles blijven actief.
V78_RECOVERY_TRACKS = (
    ("BON IVER", "Speyside"),
    ("Don Williams", "'Till The Rivers Run Dry"),
    ("Prince", "affirmations Way Back Home"),
    ("The Gabby Pahinui Hawaiian Band", "Wahine uʻi"),
    ("NOVASTAR & PIET GODDAER", "Never back down"),
)


def v78_recover_and_prioritize(cache, live_queue, radio_sources):
    """Herstel alleen aantoonbaar bestaande radiosongs; houd hun volgorde vast.

    Bron moet blijken uit radiohistoriek of bewaarde state, nooit gegokt.
    De migratie loopt slechts eenmaal; opnieuw starten dupliceert niets.
    """
    target_keys = [_v47_key(a, t) for a, t in V78_RECOVERY_TRACKS]
    if not cache.get('__v78_recovery_initialized'):
        source_for = {}
        for source in radio_sources:
            for artist, title in source.get('tracks', []):
                source_for.setdefault(_v47_key(artist, title), source['id'])
        for store_name in ('__v47_failed_tracks', '__v51_radio_unmatched'):
            for key, entry in cache.get(store_name, {}).items():
                if isinstance(entry, dict) and entry.get('source') in ('vuurland', 'mellow_mix', 'big_sonic_heaven'):
                    source_for.setdefault(key, entry['source'])
        for item in live_queue:
            if isinstance(item, dict) and item.get('source') in ('vuurland', 'mellow_mix', 'big_sonic_heaven'):
                source_for.setdefault(_v47_key(item.get('artist',''), item.get('title','')), item['source'])
        existing = {_v47_key(x.get('artist',''), x.get('title',''))
                    for x in live_queue if isinstance(x, dict)}
        restored = 0
        for artist, title in V78_RECOVERY_TRACKS:
            key = _v47_key(artist, title)
            if key not in source_for:
                print(f'ℹ️ v78: bron niet bevestigd; geen kunstmatige queue-entry: {artist} — {title}')
                continue
            cache.setdefault('__v47_failed_tracks', {}).pop(key, None)
            cache.setdefault('__v51_radio_unmatched', {}).pop(key, None)
            cache.setdefault('__v51_radio_failed_searches', {}).pop(key, None)
            cache.setdefault('__v51_radio_failed_cycles', {}).pop(key, None)
            for prefix in ('__not_found_v35__', '__match_v35__'):
                cache.pop(prefix + key, None)
            if key not in existing:
                live_queue.append({'artist': artist, 'title': title,
                                   'source': source_for[key], '_v34_search_variant': 0})
                existing.add(key)
                restored += 1
            for item in live_queue:
                if isinstance(item, dict) and _v47_key(item.get('artist',''), item.get('title','')) == key:
                    item.pop('_v34_retry_at', None)
                    item['_v34_search_variant'] = 0
        cache['__v78_recovery_initialized'] = True
        print(f'🎯 v78: {restored} geparkeerde matcher-items hersteld; prioriteit alleen voor bestaande radiobronnen.')
    active = {_v47_key(x.get('artist',''), x.get('title',''))
              for x in live_queue if isinstance(x, dict)}
    return {key: pos for pos, key in enumerate(target_keys) if key in active}


# v81: eenmalige veilige herkansing zodra de cataloguslocator beschikbaar is.
# Alleen een eerder werkelijk gezien radioliedje; geen nieuwe bron verzinnen.
def v81_requeue_confirmed_catalog(cache, live_queue, radio_sources):
    if cache.get('__v81_catalog_retry_initialized'):
        return 0
    sources = {}
    for source in radio_sources:
        for artist, title in source.get('tracks', []):
            key = _v47_key(artist, title)
            sources.setdefault(key, source['id'])
    for store_name in ('__v47_failed_tracks', '__v51_radio_unmatched'):
        for key, entry in cache.get(store_name, {}).items():
            if isinstance(entry, dict) and entry.get('source') in ('vuurland','mellow_mix','big_sonic_heaven'):
                sources.setdefault(key, entry['source'])
    active = {_v47_key(x.get('artist',''), x.get('title','')) for x in live_queue
              if isinstance(x, dict)}
    released = 0
    for (artist, title), locator in V81_VERIFIED_CATALOG_TRACKS.items():
        key = _v47_key(artist, title)
        source = sources.get(key)
        if not source:
            print(f'ℹ️ v81: radiobron niet bevestigd; geen nieuwe queue-entry: {artist} — {title}')
            continue
        cache.get('__v47_failed_tracks', {}).pop(key, None)
        cache.get('__v51_radio_unmatched', {}).pop(key, None)
        cache.get('__v51_radio_failed_searches', {}).pop(key, None)
        cache.get('__v51_radio_failed_cycles', {}).pop(key, None)
        for name in list(cache):
            if name.startswith('__not_found_v') and name.endswith(key):
                cache.pop(name, None)
        if key not in active:
            live_queue.insert(0, {'artist':artist, 'title':title, 'source':source,
                                  '_v34_search_variant':0})
            active.add(key)
            released += 1
        for item in live_queue:
            if isinstance(item, dict) and _v47_key(item.get('artist',''),item.get('title','')) == key:
                item.pop('_v34_retry_at', None)
                item['_v34_search_variant'] = 0
    cache['__v81_catalog_retry_initialized'] = True
    print(f'📀 v81: {released} bevestigd(e) catalogusnummer(s) opnieuw ingepland.')
    return released


# v83: wis uitsluitend foutregistraties nadat een nummer aantoonbaar is
# verwerkt (gevonden, al aanwezig of als duplicaat geweigerd).
# Geen bulkopschoning van oude mislukkingen; geen Spotify-verzoeken.
def v83_clear_resolved_failures(cache, artist, title):
    key = _v47_key(artist, title)
    cache.get('__v270_attempted_misses', {}).pop(key, None)
    removed = 0
    for name in (
        '__v47_failed_tracks',
        '__v51_radio_unmatched',
        '__v51_radio_failed_searches',
        '__v51_radio_failed_cycles',
    ):
        store = cache.get(name)
        if isinstance(store, dict) and key in store:
            del store[key]
            removed += 1
    for name in list(cache):
        if name.startswith('__not_found_v') and name.endswith('__' + key):
            cache.pop(name, None)
            removed += 1
    if removed:
        print(f"🧹 v83: {removed} oude foutregistratie(s) opgelost: {artist} — {title}")
    return removed


# v116: stabiele FIFO-volgorde per bron, ook na retries.
# De bestaande queue wordt bij de eerste run éénmalig in zijn huidige volgorde
# genummerd. Daarna krijgen ALLEEN nieuwe items een hoger volgnummer.
# Niets wissen, hersorteren of uit de queue verplaatsen.
def v116_stamp_fifo(live_queue, cache):
    raw = cache.get("__v116_fifo_next_sequence", 1)
    try:
        next_seq = max(1, int(raw))
    except (TypeError, ValueError, OverflowError):
        next_seq = 1
    used = set()
    # Ook na een oudere state-restore nooit bestaande nummers hergebruiken.
    for item in live_queue:
        if not isinstance(item, dict):
            continue
        seq = item.get("_v116_fifo_seq")
        if type(seq) is int and seq > 0 and seq not in used:
            used.add(seq)
            next_seq = max(next_seq, seq + 1)
    stamped = 0
    seen_here = set()
    for item in live_queue:
        if not isinstance(item, dict):
            continue
        seq = item.get("_v116_fifo_seq")
        if type(seq) is int and seq > 0 and seq not in seen_here:
            seen_here.add(seq)
            continue
        while next_seq in used:
            next_seq += 1
        item["_v116_fifo_seq"] = next_seq
        used.add(next_seq)
        seen_here.add(next_seq)
        next_seq += 1
        stamped += 1
    cache["__v116_fifo_next_sequence"] = next_seq
    return stamped



# v131: expliciete gebruikersvoorkeur; alleen CJK-schrift herkennen, geen taalgok.
def v131_block_nonlatin_east_asian(artist, title):
    if v190_is_language_exempt_artist(artist):
        return False
    import unicodedata
    # NFKC normalizes half-width/full-width compatibility characters.
    value = unicodedata.normalize("NFKC", str(artist or "") + " " + str(title or ""))
    ranges = (
        (0x2E80, 0x2EFF), (0x2F00, 0x2FDF), (0x2FF0, 0x2FFF),
        (0x3005, 0x3007), (0x3038, 0x303B),
        (0x3040, 0x30FF), (0x31F0, 0x31FF),
        (0x3100, 0x312F), (0x31A0, 0x31BF),
        (0x3400, 0x9FFF), (0xF900, 0xFAFF),
        (0x1100, 0x11FF), (0x3130, 0x318F),
        (0xA960, 0xA97F), (0xAC00, 0xD7AF), (0xD7B0, 0xD7FF),
        (0x20000, 0x2FA1F), (0x30000, 0x323AF),
    )
    return any(lo <= ord(ch) <= hi for ch in value for lo, hi in ranges)


# Big Sonic: bewust beperkte positieve match, andere artiesten naar beoordeling.
BIG_SONIC_MAIN_ARTISTS = {
    "the cure", "slowdive", "beach house", "the haunted youth",
    "still corners", "hatchie", "sigur ros", "sigur rós", "newdad",
    "the sundays", "mazzy star", "mojave 3", "the national",
    "the xx", "portishead", "m83", "the war on drugs",
    "ben howard", "jeff buckley", "camera obscura", "the smiths",
    "the verve", "wolf alice", "alvvays", "the japanese house",
    "phoebe bridgers",
}
BIG_SONIC_REVIEW_PLAYLIST_ID = "3nUiilxNpNehxCOnlCwOQM"


def big_sonic_destination(artist):
    """All Big Sonic Heaven artists follow the normal Vuurland queue."""
    return "main"


# Conservatieve DKFM-discovery: alleen artiesten met een sterke
# dreampop/melodic-indie aansluiting. Onbekende/zwaardere acts worden
# niet automatisch naar de hoofdplaylist gestuurd.
# Dit is een eerste allowlist, geen claim dat alle tracks zijn beluisterd.
DKFM_VUURLAND_ARTISTS = {
    "newdad", "softcult", "slowdive", "ride", "lush", "cocteau twins",
    "hazel english", "sea lemon", "fazerdaze", "wisp", "whitelands",
    "wishy", "blushing", "alvvays", "the japanese house",
    "the joy formidable", "the sundays", "diiv", "pale saints",
    "airiel", "the daysleepers", "japanese heart software",
    "lucid express", "the suncharms", "tanukichan", "panda riot",
    "winter", "no vacation", "beach vacation", "deary",
    "the raveonettes", "cigarettes for breakfast", "star horse",
    "the veldt", "the verve", "the war on drugs", "the national",
    "galaxie 500", "auburn lull", "the innocence mission",
    "my bloody valentine", "the chameleons", "the charlottes",
    "adore", "tallies", "cruush", "sungaze", "day aches",
    "phantom handshakes", "the ocean blue", "bedridden",
    "doused", "mo dotti", "bodywash", "blush", "sobs",
}
DKFM_VUURLAND_ARTIST_KEYS = {normalize_match(a) for a in DKFM_VUURLAND_ARTISTS}


def dkfm_vuurland_filter(tracks, station):
    kept = [(artist, title) for artist, title in tracks
            if normalize_match(artist) in DKFM_VUURLAND_ARTIST_KEYS]
    print(f"🎧 {station}: {len(kept)}/{len(tracks)} passende plays geselecteerd.")
    return kept


def v255_search_server_failure(error):
    """A Spotify Search outage is retryable, not proof of a missing song."""
    message = str(error)
    return any(
        message.startswith(f"Spotify Search HTTP {status}: tijdelijke serverfout")
        for status in (500, 502, 503, 504)
    )


def v277_fetch_sources(source_catalog, source_order):
    """Bounded parallel network reads; only the main thread touches persistent state.

    Keep configured source order and original track-list objects (including play IDs).
    An unavailable station must not prevent other stations or Spotify from progressing.
    """
    from concurrent.futures import ThreadPoolExecutor

    def fetch(sid):
        name, getter, cache_key = source_catalog[sid]
        start = time.monotonic()
        _v277_live_poll.active = True
        try:
            try:
                tracks = getter()
            except requests.RequestException as error:
                print(f"⚠️ {name}: bron niet beschikbaar ({type(error).__name__}); vorige stand behouden.")
                tracks = []
            return {"id": sid, "name": name, "tracks": tracks, "cache_key": cache_key,
                    "poll_seconds": round(time.monotonic() - start, 2), "polled_at": time.time()}
        finally:
            _v277_live_poll.active = False

    started = time.monotonic()
    # Limit concurrent requests to avoid a burst of twenty requests to RadioBox.
    with ThreadPoolExecutor(max_workers=5) as pool:
        sources = list(pool.map(fetch, source_order))
    print(f"⏱️ v277: {len(sources)} bronnen parallel opgehaald in {time.monotonic() - started:.1f}s.")
    return sources


def sync():
    # Tijdelijke veilige stop: geen radio-/Spotify-aanvragen of state-wijzigingen.
    # Laat playlists, likes, wachtrijen en caches intact tot de nieuwe bronnen gekozen zijn.
    if not RADIO_SOURCE_ORDER:
        print('⏸️ Alle radiobronnen uitgeschakeld. Geen Spotify-sync; bestaande muziek en state behouden.')
        return
    global LAST_SPOTIFY_MATCH_ISRC

    # =================================
    # VUURLAND LIVE SYNC
    # =================================

    # Alleen ingeschakelde radiobronnen ophalen; andere bronnen niet contacteren.
    source_catalog = {
        "vuurland": ("Studio Brussel Vuurland", get_vuurland_tracks, "__last_radio_key_vuurland"),
        "mellow_mix": ("Radio Paradise Mellow Mix", get_mellow_mix_tracks, "__last_radio_key_mellow_mix"),
        "egofm_rnb": ("egoFM R&B", get_egofm_rnb_tracks, "__last_radio_key_egofm_rnb"),
        "egofm_chillout": ("egoFM Chillout", get_egofm_chillout_tracks, "__last_radio_key_egofm_chillout"),
        "dj_neihtul": ("DJ Neihtul", get_dj_neihtul_tracks, "__last_radio_key_dj_neihtul"),
        "gri_balkon": ("Gri Balkon", get_gri_balkon_tracks, "__last_radio_key_gri_balkon"),
        "ignoreradio_shoegaze": ("Ignoreradio Shoegaze", get_ignoreradio_shoegaze_tracks, "__last_radio_key_ignoreradio_shoegaze"),
        "radio_britannia": ("Radio Britannia", get_radio_britannia_tracks, "__last_radio_key_radio_britannia"),
        "wbru": ("WBRU", get_wbru_tracks, "__last_radio_key_wbru"),
        "indie_x_fm": ("INDIE X FM", get_indie_x_fm_tracks, "__last_radio_key_indie_x_fm"),
        "big_sonic_heaven": ("Big Sonic Heaven Radio", get_big_sonic_heaven_tracks, "__last_radio_key_big_sonic_heaven"),
        "radio_x_chilled": ("Radio X Chilled", get_radio_x_chilled_tracks, "__last_radio_key_radio_x_chilled"),
        "radio_x_main": ("Radio X", get_radio_x_main_tracks, "__last_radio_key_radio_x_main"),
        "dreampop_radio": ("Dreampop Radio", get_dreampop_radio_tracks, "__last_radio_key_dreampop_radio"),
        "indie_select": ("Indie Select", get_indie_select_tracks, "__last_radio_key_indie_select"),
        "dkfm_edge": ("DKFM Edge", get_dkfm_edge_tracks, "__last_radio_key_dkfm_edge"),
        "dark_edge": ("Dark Edge Radio", get_dark_edge_tracks, "__last_radio_key_dark_edge"),
        "dkfm_shoegaze": ("DKFM Shoegaze Radio", get_dkfm_shoegaze_tracks, "__last_radio_key_dkfm_shoegaze"),
        "dkfm_classic": ("DKFM Classic", get_dkfm_classic_tracks, "__last_radio_key_dkfm_classic"),
        "post_rock_nation": ("Post-Rock Nation Radio", v275.fetch_tracks, "__last_radio_key_post_rock_nation"),
        "laut_fm_post_rock": ("laut.fm Post Rock", get_laut_fm_post_rock_tracks, "__last_radio_key_laut_fm_post_rock"),
        "laut_fm_diiv": ("laut.fm DIIV Radio", get_laut_fm_diiv_tracks, "__last_radio_key_laut_fm_diiv"),
        "laut_fm_beach_house_radio": ("laut.fm Beach House Radio", lambda: get_laut_fm_station_tracks("beach-house-radio", "laut.fm Beach House Radio"), "__last_radio_key_laut_fm_beach_house_radio"),
        "laut_fm_slowdive_radio": ("laut.fm Slowdive Radio", lambda: get_laut_fm_station_tracks("slowdive-radio", "laut.fm Slowdive Radio"), "__last_radio_key_laut_fm_slowdive_radio"),
        "laut_fm_cocteau_twins_radio": ("laut.fm Cocteau Twins Radio", lambda: get_laut_fm_station_tracks("cocteau-twins-radio", "laut.fm Cocteau Twins Radio"), "__last_radio_key_laut_fm_cocteau_twins_radio"),
        "laut_fm_current_joys_radio": ("laut.fm Current Joys Radio", lambda: get_laut_fm_station_tracks("current-joys-radio", "laut.fm Current Joys Radio"), "__last_radio_key_laut_fm_current_joys_radio"),
        "laut_fm_mazzy_star_radio": ("laut.fm Mazzy Star Radio", lambda: get_laut_fm_station_tracks("mazzy-star-radio", "laut.fm Mazzy Star Radio"), "__last_radio_key_laut_fm_mazzy_star_radio"),
        "laut_fm_cigarettes_after_sex_radio": ("laut.fm Cigarettes After Sex Radio", lambda: get_laut_fm_station_tracks("cigarettes-after-sex-radio", "laut.fm Cigarettes After Sex Radio"), "__last_radio_key_laut_fm_cigarettes_after_sex_radio"),
        "laut_fm_m83_radio": ("laut.fm M83 Radio", lambda: get_laut_fm_station_tracks("m83-radio", "laut.fm M83 Radio"), "__last_radio_key_laut_fm_m83_radio"),
        "laut_fm_beabadoobee_radio": ("laut.fm Beabadoobee Radio", lambda: get_laut_fm_station_tracks("beabadoobee-radio", "laut.fm Beabadoobee Radio"), "__last_radio_key_laut_fm_beabadoobee_radio"),
        "laut_fm_alex_g_radio": ("laut.fm Alex G Radio", lambda: get_laut_fm_station_tracks("alex-g-radio", "laut.fm Alex G Radio"), "__last_radio_key_laut_fm_alex_g_radio"),
        "laut_fm_mac_demarco_radio": ("laut.fm Mac Demarco Radio", lambda: get_laut_fm_station_tracks("mac-demarco-radio", "laut.fm Mac Demarco Radio"), "__last_radio_key_laut_fm_mac_demarco_radio"),
        "laut_fm_editors_radio": ("laut.fm Editors Radio", lambda: get_laut_fm_station_tracks("editors-radio", "laut.fm Editors Radio"), "__last_radio_key_laut_fm_editors_radio"),
        "laut_fm_interpol_radio": ("laut.fm Interpol Radio", lambda: get_laut_fm_station_tracks("interpol-radio", "laut.fm Interpol Radio"), "__last_radio_key_laut_fm_interpol_radio"),
        "laut_fm_fontaines_d_c_radio": ("laut.fm Fontaines D C Radio", lambda: get_laut_fm_station_tracks("fontaines-d-c-radio", "laut.fm Fontaines D C Radio"), "__last_radio_key_laut_fm_fontaines_d_c_radio"),
        "laut_fm_placebo_radio": ("laut.fm Placebo Radio", lambda: get_laut_fm_station_tracks("placebo-radio", "laut.fm Placebo Radio"), "__last_radio_key_laut_fm_placebo_radio"),
        "laut_fm_joy_division_radio": ("laut.fm Joy Division Radio", lambda: get_laut_fm_station_tracks("joy-division-radio", "laut.fm Joy Division Radio"), "__last_radio_key_laut_fm_joy_division_radio"),
        "laut_fm_new_order_radio": ("laut.fm New Order Radio", lambda: get_laut_fm_station_tracks("new-order-radio", "laut.fm New Order Radio"), "__last_radio_key_laut_fm_new_order_radio"),
        "laut_fm_nothing_but_thieves_radio": ("laut.fm Nothing But Thieves Radio", lambda: get_laut_fm_station_tracks("nothing-but-thieves-radio", "laut.fm Nothing But Thieves Radio"), "__last_radio_key_laut_fm_nothing_but_thieves_radio"),
        "laut_fm_depeche_mode_radio": ("laut.fm Depeche Mode Radio", lambda: get_laut_fm_station_tracks("depeche-mode-radio", "laut.fm Depeche Mode Radio"), "__last_radio_key_laut_fm_depeche_mode_radio"),
        "laut_fm_black_country_new_road_radio": ("laut.fm Black Country New Road Radio", lambda: get_laut_fm_station_tracks("black-country-new-road-radio", "laut.fm Black Country New Road Radio"), "__last_radio_key_laut_fm_black_country_new_road_radio"),
        "laut_fm_bon_iver_radio": ("laut.fm Bon Iver Radio", lambda: get_laut_fm_station_tracks("bon-iver-radio", "laut.fm Bon Iver Radio"), "__last_radio_key_laut_fm_bon_iver_radio"),
        "laut_fm_big_thief_radio": ("laut.fm Big Thief Radio", lambda: get_laut_fm_station_tracks("big-thief-radio", "laut.fm Big Thief Radio"), "__last_radio_key_laut_fm_big_thief_radio"),
        "laut_fm_phoebe_bridgers_radio": ("laut.fm Phoebe Bridgers Radio", lambda: get_laut_fm_station_tracks("phoebe-bridgers-radio", "laut.fm Phoebe Bridgers Radio"), "__last_radio_key_laut_fm_phoebe_bridgers_radio"),
        "laut_fm_boygenius_radio": ("laut.fm Boygenius Radio", lambda: get_laut_fm_station_tracks("boygenius-radio", "laut.fm Boygenius Radio"), "__last_radio_key_laut_fm_boygenius_radio"),
        "laut_fm_sufjan_stevens_radio": ("laut.fm Sufjan Stevens Radio", lambda: get_laut_fm_station_tracks("sufjan-stevens-radio", "laut.fm Sufjan Stevens Radio"), "__last_radio_key_laut_fm_sufjan_stevens_radio"),
        "laut_fm_elliott_smith_radio": ("laut.fm Elliott Smith Radio", lambda: get_laut_fm_station_tracks("elliott-smith-radio", "laut.fm Elliott Smith Radio"), "__last_radio_key_laut_fm_elliott_smith_radio"),
        "laut_fm_jeff_buckley_radio": ("laut.fm Jeff Buckley Radio", lambda: get_laut_fm_station_tracks("jeff-buckley-radio", "laut.fm Jeff Buckley Radio"), "__last_radio_key_laut_fm_jeff_buckley_radio"),
        "laut_fm_mitski_radio": ("laut.fm Mitski Radio", lambda: get_laut_fm_station_tracks("mitski-radio", "laut.fm Mitski Radio"), "__last_radio_key_laut_fm_mitski_radio"),
        "laut_fm_hozier_radio": ("laut.fm Hozier Radio", lambda: get_laut_fm_station_tracks("hozier-radio", "laut.fm Hozier Radio"), "__last_radio_key_laut_fm_hozier_radio"),
        "laut_fm_michael_kiwanuka_radio": ("laut.fm Michael Kiwanuka Radio", lambda: get_laut_fm_station_tracks("michael-kiwanuka-radio", "laut.fm Michael Kiwanuka Radio"), "__last_radio_key_laut_fm_michael_kiwanuka_radio"),
        "laut_fm_massive_attack_radio": ("laut.fm Massive Attack Radio", lambda: get_laut_fm_station_tracks("massive-attack-radio", "laut.fm Massive Attack Radio"), "__last_radio_key_laut_fm_massive_attack_radio"),
        "laut_fm_portishead_radio": ("laut.fm Portishead Radio", lambda: get_laut_fm_station_tracks("portishead-radio", "laut.fm Portishead Radio"), "__last_radio_key_laut_fm_portishead_radio"),
        "laut_fm_blood_orange_radio": ("laut.fm Blood Orange Radio", lambda: get_laut_fm_station_tracks("blood-orange-radio", "laut.fm Blood Orange Radio"), "__last_radio_key_laut_fm_blood_orange_radio"),
        "laut_fm_boards_of_canada_radio": ("laut.fm Boards Of Canada Radio", lambda: get_laut_fm_station_tracks("boards-of-canada-radio", "laut.fm Boards Of Canada Radio"), "__last_radio_key_laut_fm_boards_of_canada_radio"),
        "laut_fm_alt_j_radio": ("laut.fm Alt J Radio", lambda: get_laut_fm_station_tracks("alt-j-radio", "laut.fm Alt J Radio"), "__last_radio_key_laut_fm_alt_j_radio"),
        "laut_fm_clairo_radio": ("laut.fm Clairo Radio", lambda: get_laut_fm_station_tracks("clairo-radio", "laut.fm Clairo Radio"), "__last_radio_key_laut_fm_clairo_radio"),
        "laut_fm_mgmt_radio": ("laut.fm Mgmt Radio", lambda: get_laut_fm_station_tracks("mgmt-radio", "laut.fm Mgmt Radio"), "__last_radio_key_laut_fm_mgmt_radio"),
        "laut_fm_popklub": ("laut.fm Popklub", lambda: get_laut_fm_station_tracks("popklub", "laut.fm Popklub"), "__last_radio_key_laut_fm_popklub"),
        "laut_fm_a_passing_feeling": ("laut.fm A Passing Feeling", lambda: get_laut_fm_station_tracks("a_passing_feeling", "laut.fm A Passing Feeling"), "__last_radio_key_laut_fm_a_passing_feeling"),
        "laut_fm_indieandmore": ("laut.fm Indieandmore", lambda: get_laut_fm_station_tracks("indieandmore", "laut.fm Indieandmore"), "__last_radio_key_laut_fm_indieandmore"),
        "laut_fm_schallgrenzen": ("laut.fm Schallgrenzen", lambda: get_laut_fm_station_tracks("schallgrenzen", "laut.fm Schallgrenzen"), "__last_radio_key_laut_fm_schallgrenzen"),
        "laut_fm_radioaktiv": ("laut.fm Radioaktiv", lambda: get_laut_fm_station_tracks("radioaktiv", "laut.fm Radioaktiv"), "__last_radio_key_laut_fm_radioaktiv"),
        "laut_fm_herzrasenfm": ("laut.fm Herzrasenfm", lambda: get_laut_fm_station_tracks("herzrasenfm", "laut.fm Herzrasenfm"), "__last_radio_key_laut_fm_herzrasenfm"),
        "laut_fm_the_cure_radio": ("laut.fm The Cure Radio", lambda: get_laut_fm_station_tracks("the-cure-radio", "laut.fm The Cure Radio"), "__last_radio_key_laut_fm_the_cure_radio"),
        "laut_fm_radiohead_radio": ("laut.fm Radiohead Radio", lambda: get_laut_fm_station_tracks("radiohead-radio", "laut.fm Radiohead Radio"), "__last_radio_key_laut_fm_radiohead_radio"),
        "laut_fm_my_bloody_valentine_radio": ("laut.fm My Bloody Valentine Radio", lambda: get_laut_fm_station_tracks("my-bloody-valentine-radio", "laut.fm My Bloody Valentine Radio"), "__last_radio_key_laut_fm_my_bloody_valentine_radio"),
        "laut_fm_the_smiths_radio": ("laut.fm The Smiths Radio", lambda: get_laut_fm_station_tracks("the-smiths-radio", "laut.fm The Smiths Radio"), "__last_radio_key_laut_fm_the_smiths_radio"),
        "laut_fm_death_cab_for_cutie_radio": ("laut.fm Death Cab For Cutie Radio", lambda: get_laut_fm_station_tracks("death-cab-for-cutie-radio", "laut.fm Death Cab For Cutie Radio"), "__last_radio_key_laut_fm_death_cab_for_cutie_radio"),
        "laut_fm_tame_impala_radio": ("laut.fm Tame Impala Radio", lambda: get_laut_fm_station_tracks("tame-impala-radio", "laut.fm Tame Impala Radio"), "__last_radio_key_laut_fm_tame_impala_radio"),
        "laut_fm_a_motionradio": ("laut.fm A Motion Radio", lambda: get_laut_fm_station_tracks("a-motionradio", "laut.fm A Motion Radio"), "__last_radio_key_laut_fm_a_motionradio"),
        "laut_fm_the_clash_of_music": ("laut.fm The Clash of Music", lambda: get_laut_fm_station_tracks("the_clash_of_music", "laut.fm The Clash of Music"), "__last_radio_key_laut_fm_the_clash_of_music"),
        "laut_fm_schneeweissfm": ("laut.fm Schneeweiss FM", lambda: get_laut_fm_station_tracks("schneeweissfm", "laut.fm Schneeweiss FM"), "__last_radio_key_laut_fm_schneeweissfm"),
        "rosa_scotia_radio": ("Rosa Scotia Radio", lambda: get_radiobox_tracks("https://onlineradiobox.com/us/rosascotia/playlist/?lang=en", "Rosa Scotia Radio"), "__last_radio_key_rosa_scotia_radio"),
        "laut_fm_rockthefolk": ("laut.fm Rock The Folk", lambda: get_radiobox_tracks("https://onlineradiobox.com/de/rockthefolk/playlist/?lang=en", "laut.fm Rock The Folk"), "__last_radio_key_laut_fm_rockthefolk"),
        "oui_fm_acoustic": ("OUI FM Acoustic", lambda: get_radiobox_tracks("https://onlineradiobox.com/fr/ouifmacoustic/playlist/?lang=en", "OUI FM Acoustic", title_first=True), "__last_radio_key_oui_fm_acoustic"),
        "caprice_post_metal": ("Radio Caprice - Post Metal", v282.fetch_tracks, "__last_radio_key_caprice_post_metal"),
        "pinguin_indie": ("Pinguin Indie", v287.fetch_tracks, "__last_radio_key_pinguin_indie"),
        "radio_phenix": ("Radio Phenix", get_radio_phenix_tracks, "__last_radio_key_radio_phenix"),
        "flux_lounge": ("FluxLounge", get_flux_lounge_tracks, "__last_radio_key_flux_lounge"),
        "soma_folkfwd": ("SomaFM Folk Forward", get_soma_folkfwd_tracks, "__last_radio_key_soma_folkfwd"),
        "caprice_indie_folk": ("Radio Caprice - Indie Folk", get_caprice_indie_folk_tracks, "__last_radio_key_caprice_indie_folk"),
        "soma_n5md": ("SomaFM n5MD", get_soma_n5md_tracks, "__last_radio_key_soma_n5md"),
        "rtbf_jam": ("RTBF JAM", get_rtbf_jam_tracks, "__last_radio_key_rtbf_jam"),
        "radio_robotic": ("Radio Robotic", get_radio_robotic_tracks, "__last_radio_key_radio_robotic"),
        "eight_radio": ("8Radio", get_eight_radio_tracks, "__last_radio_key_eight_radio"),
        "wa3_psyrock": ("Wa3 Psyrock", v301.fetch_tracks, "__last_radio_key_wa3_psyrock"),
        "kexp_astral_plane": ("KEXP Astral Plane", v302.fetch_tracks, "__last_radio_key_kexp_astral_plane"),
        "morow_fm": ("Morow FM", get_morow_fm_tracks, "__last_radio_key_morow_fm"),
        "laut_fm_prog_fm": ("laut.fm Prog FM", get_laut_fm_prog_fm_tracks, "__last_radio_key_laut_fm_prog_fm"),
        "soma_fluid": ("SomaFM Fluid", get_soma_fluid_tracks, "__last_radio_key_soma_fluid"),
        "kexp_mechanical_breakdown": ("KEXP Mechanical Breakdown", v302.fetch_mechanical_tracks, "__last_radio_key_kexp_mechanical_breakdown"),
        "caprice_dream_pop": ("Radio Caprice - Dream Pop", lambda: v318.fetch_tracks("caprice_dream_pop"), "__last_radio_key_caprice_dream_pop"),
        "caprice_shoegaze": ("Radio Caprice - Shoegazing", lambda: v318.fetch_tracks("caprice_shoegaze"), "__last_radio_key_caprice_shoegaze"),
        "caprice_post_rock": ("Radio Caprice - Post Rock", lambda: v318.fetch_tracks("caprice_post_rock"), "__last_radio_key_caprice_post_rock"),
        "caprice_post_punk": ("Radio Caprice - Post Punk", lambda: v318.fetch_tracks("caprice_post_punk"), "__last_radio_key_caprice_post_punk"),
        "caprice_trip_hop": ("Radio Caprice - Trip-Hop", lambda: v318.fetch_tracks("caprice_trip_hop"), "__last_radio_key_caprice_trip_hop"),
        "caprice_chillwave": ("Radio Caprice - Chillwave / Vaporwave", lambda: v318.fetch_tracks("caprice_chillwave"), "__last_radio_key_caprice_chillwave"),
        "caprice_indie_rock": ("Radio Caprice - Indie Rock", lambda: v318.fetch_tracks("caprice_indie_rock"), "__last_radio_key_caprice_indie_rock"),
        "caprice_indie_electronic": ("Radio Caprice - Indie Electronic", lambda: v318.fetch_tracks("caprice_indie_electronic"), "__last_radio_key_caprice_indie_electronic"),
        "caprice_darkwave": ("Radio Caprice - Dark Wave", lambda: v318.fetch_tracks("caprice_darkwave"), "__last_radio_key_caprice_darkwave"),
        "caprice_math_rock": ("Radio Caprice - Math Rock", lambda: v318.fetch_tracks("caprice_math_rock"), "__last_radio_key_caprice_math_rock"),
        "caprice_psychedelic_rock": ("Radio Caprice - Psychedelic Rock", lambda: v318.fetch_tracks("caprice_psychedelic_rock"), "__last_radio_key_caprice_psychedelic_rock"),
        "caprice_space_rock": ("Radio Caprice - Space Rock", lambda: v318.fetch_tracks("caprice_space_rock"), "__last_radio_key_caprice_space_rock"),
        "black_corvette": ("Black Corvette", get_black_corvette_tracks, "__last_radio_key_black_corvette"),
        "soma_digitalis": ("SomaFM Digitalis", get_soma_digitalis_tracks, "__last_radio_key_soma_digitalis"),
        "kexp_pacific_notions": ("KEXP Pacific Notions", v302.fetch_pacific_tracks, "__last_radio_key_kexp_pacific_notions"),
        "soma_lush": ("SomaFM Lush", get_soma_lush_tracks, "__last_radio_key_soma_lush"),
        "soma_indiepop": ("SomaFM Indie Pop Rocks!", get_soma_indiepop_tracks, "__last_radio_key_soma_indiepop"),
        "flux_elektro": ("FluxFM ElektroFlux", lambda: get_electronic_radiobox_tracks("flux_elektro", "FluxFM ElektroFlux", "https://onlineradiobox.com/de/fluxelektroflux/playlist/?lang=en"), "__last_radio_key_flux_elektro"),
        "flux_finest": ("FluxFM Finest", lambda: get_electronic_radiobox_tracks("flux_finest", "FluxFM Finest", "https://onlineradiobox.com/de/fluxkompensator/playlist/?lang=en"), "__last_radio_key_flux_finest"),
        "onefm_underground": ("1.FM Underground", lambda: get_electronic_radiobox_tracks("onefm_underground", "1.FM Underground", "https://onlineradiobox.com/ch/1fmgorillafmradio/playlist/?lang=en"), "__last_radio_key_onefm_underground"),
        "laut_fm_royalfm": ("laut.fm Royal FM", lambda: get_laut_fm_station_tracks("royalfm", "laut.fm Royal FM"), "__last_radio_key_laut_fm_royalfm"),
        "laut_fm_1000_e": ("laut.fm 1000 E", lambda: get_laut_fm_station_tracks("1000e", "laut.fm 1000 E"), "__last_radio_key_laut_fm_1000_e"),
        "laut_fm_alternative_radio": ("laut.fm Alternative Radio", lambda: get_laut_fm_station_tracks("alternative-radio", "laut.fm Alternative Radio"), "__last_radio_key_laut_fm_alternative_radio"),
        "dirty_radio": ("Dirty Radio", get_dirty_radio_tracks, "__last_radio_key_dirty_radio"),
        "george_chillsville": ("George FM Chillsville", get_george_chillsville_tracks, "__last_radio_key_george_chillsville"),
        "loudrift": ("Loudrift", lambda: get_v326_radiobox_tracks("loudrift", "Loudrift", "https://onlineradiobox.com/nl/loudrift/playlist/?lang=en"), "__last_radio_key_loudrift"),
        "rb_modern": ("R&B Modern", lambda: get_v326_radiobox_tracks("rb_modern", "R&B Modern", "https://onlineradiobox.com/dk/rbmodern/playlist/?lang=en", title_first=True), "__last_radio_key_rb_modern"),
        "laut_fm_sza_radio": ("laut.fm SZA Radio", lambda: get_v326_laut_tracks("laut_fm_sza_radio", "laut.fm SZA Radio", "sza-radio"), "__last_radio_key_laut_fm_sza_radio"),
        "laut_fm_mac_miller_radio": ("laut.fm Mac Miller Radio", lambda: get_v326_laut_tracks("laut_fm_mac_miller_radio", "laut.fm Mac Miller Radio", "mac-miller-radio"), "__last_radio_key_laut_fm_mac_miller_radio"),
        "laut_fm_daniel_caesar_radio": ("laut.fm Daniel Caesar Radio", lambda: get_v326_laut_tracks("laut_fm_daniel_caesar_radio", "laut.fm Daniel Caesar Radio", "daniel-caesar-radio"), "__last_radio_key_laut_fm_daniel_caesar_radio"),
        "laut_fm_pink_floyd_radio": ("laut.fm Pink Floyd Radio", lambda: get_v326_laut_tracks("laut_fm_pink_floyd_radio", "laut.fm Pink Floyd Radio", "pink-floyd-radio"), "__last_radio_key_laut_fm_pink_floyd_radio"),
        "laut_fm_led_zeppelin_radio": ("laut.fm Led Zeppelin Radio", lambda: get_v326_laut_tracks("laut_fm_led_zeppelin_radio", "laut.fm Led Zeppelin Radio", "led-zeppelin-radio"), "__last_radio_key_laut_fm_led_zeppelin_radio"),
        "urban_hit_love": ("Urban Hit Love (selectie)", lambda: get_v326_radiobox_tracks("urban_hit_love", "Urban Hit Love", "https://onlineradiobox.com/fr/urbanhitlove/playlist/?lang=en"), "__last_radio_key_urban_hit_love"),
        "laut_fm_don_toliver_radio": ("laut.fm Don Toliver Radio", lambda: get_v326_laut_tracks("laut_fm_don_toliver_radio", "laut.fm Don Toliver Radio", "don-toliver-radio"), "__last_radio_key_laut_fm_don_toliver_radio"),
        "laut_fm_phantogram_radio": ("laut.fm Phantogram Radio", lambda: get_v326_laut_tracks("laut_fm_phantogram_radio", "laut.fm Phantogram Radio", "phantogram-radio"), "__last_radio_key_laut_fm_phantogram_radio"),
        "laut_fm_trentemoller_radio": ("laut.fm Trentemøller Radio", lambda: get_v326_laut_tracks("laut_fm_trentemoller_radio", "laut.fm Trentemøller Radio", "trentemoller-radio"), "__last_radio_key_laut_fm_trentemoller_radio"),
        "soma_groove_salad": ("SomaFM Groove Salad", lambda: v326_source_hygiene("soma_groove_salad", "SomaFM Groove Salad", get_somafm_tracks("groovesalad", "SomaFM Groove Salad")), "__last_radio_key_soma_groove_salad"),
        "dreamscape_radio": ("Dreamscape Radio", lambda: get_v326_radiobox_tracks("dreamscape_radio", "Dreamscape Radio", "https://onlineradiobox.com/nl/dreamscape/playlist/?lang=en"), "__last_radio_key_dreamscape_radio"),
        "soma_poptron": ("SomaFM PopTron", lambda: v326_source_hygiene("soma_poptron", "SomaFM PopTron", get_somafm_tracks("poptron", "SomaFM PopTron")), "__last_radio_key_soma_poptron"),
        "laut_fm_planet80s": ("laut.fm Planet 80s", lambda: get_v326_laut_tracks("laut_fm_planet80s", "laut.fm Planet 80s", "planet80s"), "__last_radio_key_laut_fm_planet80s"),
        "laut_fm_077radio": ("laut.fm 077 Radio", lambda: get_v326_laut_tracks("laut_fm_077radio", "laut.fm 077 Radio", "077radio"), "__last_radio_key_laut_fm_077radio"),
        "soma_groove_salad_classic": ("SomaFM Groove Salad Classic", lambda: v326_source_hygiene("soma_groove_salad_classic", "SomaFM Groove Salad Classic", get_somafm_tracks("gsclassic", "SomaFM Groove Salad Classic")), "__last_radio_key_soma_groove_salad_classic"),
        "soma_space_station": ("SomaFM Space Station Soma", lambda: v326_source_hygiene("soma_space_station", "SomaFM Space Station Soma", get_somafm_tracks("spacestation", "SomaFM Space Station Soma")), "__last_radio_key_soma_space_station"),
        "soma_deep_space_one": ("SomaFM Deep Space One", lambda: v326_source_hygiene("soma_deep_space_one", "SomaFM Deep Space One", get_somafm_tracks("deepspaceone", "SomaFM Deep Space One")), "__last_radio_key_soma_deep_space_one"),
        "caprice_britpop": ("Radio Caprice - Britpop", lambda: v318.fetch_tracks("caprice_britpop"), "__last_radio_key_caprice_britpop"),
        "caprice_new_wave": ("Radio Caprice - New Wave / Cold Wave", lambda: v318.fetch_tracks("caprice_new_wave"), "__last_radio_key_caprice_new_wave"),
        "caprice_chamber_pop": ("Radio Caprice - Chamber Pop", lambda: v318.fetch_tracks("caprice_chamber_pop"), "__last_radio_key_caprice_chamber_pop"),
        "caprice_idm_ambient": ("Radio Caprice - IDM Ambient", lambda: v318.fetch_tracks("caprice_idm_ambient"), "__last_radio_key_caprice_idm_ambient"),
        "caprice_downtempo": ("Radio Caprice - Downtempo", lambda: v318.fetch_tracks("caprice_downtempo"), "__last_radio_key_caprice_downtempo"),
        "caprice_art_rock": ("Radio Caprice - Art Rock", lambda: v318.fetch_tracks("caprice_art_rock"), "__last_radio_key_caprice_art_rock"),
        "caprice_gothic_rock": ("Radio Caprice - Gothic Rock", lambda: v318.fetch_tracks("caprice_gothic_rock"), "__last_radio_key_caprice_gothic_rock"),
        "caprice_synthpop": ("Radio Caprice - Synthpop", lambda: v318.fetch_tracks("caprice_synthpop"), "__last_radio_key_caprice_synthpop"),
        "sunshine_peaceful_beats": ("Sunshine Live - Peaceful Beats", lambda: get_v326_radiobox_tracks("sunshine_peaceful_beats", "Sunshine Live - Peaceful Beats", "https://onlineradiobox.com/de/peacefulbeats/playlist/?lang=en"), "__last_radio_key_sunshine_peaceful_beats"),
        "laut_fm_trip_hop": ("laut.fm Trip Hop", lambda: get_v326_laut_tracks("laut_fm_trip_hop", "laut.fm Trip Hop", "trip-hop"), "__last_radio_key_laut_fm_trip_hop"),
        "laut_fm_downtempo": ("laut.fm Downtempo", lambda: get_v326_laut_tracks("laut_fm_downtempo", "laut.fm Downtempo", "downtempo"), "__last_radio_key_laut_fm_downtempo"),
        "laut_fm_tallest_man_on_earth": ("laut.fm Tallest Man On Earth Radio", lambda: get_v326_laut_tracks("laut_fm_tallest_man_on_earth", "laut.fm Tallest Man On Earth Radio", "tallest-man-on-earth-radio"), "__last_radio_key_laut_fm_tallest_man_on_earth"),
        "laut_fm_tool_radio": ("laut.fm Tool Radio", lambda: get_v326_laut_tracks("laut_fm_tool_radio", "laut.fm Tool Radio", "tool-radio"), "__last_radio_key_laut_fm_tool_radio"),
        "laut_fm_a_perfect_circle_radio": ("laut.fm A Perfect Circle Radio", lambda: get_v326_laut_tracks("laut_fm_a_perfect_circle_radio", "laut.fm A Perfect Circle Radio", "a-perfect-circle-radio"), "__last_radio_key_laut_fm_a_perfect_circle_radio"),
        "laut_fm_puscifer_radio": ("laut.fm Puscifer Radio", lambda: get_v326_laut_tracks("laut_fm_puscifer_radio", "laut.fm Puscifer Radio", "puscifer-radio"), "__last_radio_key_laut_fm_puscifer_radio"),
        "laut_fm_stone_prog": ("laut.fm Stone Prog", lambda: get_v326_laut_tracks("laut_fm_stone_prog", "laut.fm Stone Prog", "stone-prog"), "__last_radio_key_laut_fm_stone_prog"),
        "soma_synphaera": ("SomaFM Synphaera Radio", lambda: v326_source_hygiene("soma_synphaera", "SomaFM Synphaera Radio", get_somafm_tracks("synphaera", "SomaFM Synphaera Radio")), "__last_radio_key_soma_synphaera"),
        "soma_groove_salad_2": ("SomaFM Groove Salad 2", lambda: v326_source_hygiene("soma_groove_salad_2", "SomaFM Groove Salad 2", get_somafm_tracks("groovesalad2", "SomaFM Groove Salad 2")), "__last_radio_key_soma_groove_salad_2"),
        "nicecream_green": ("Nicecream.fm Green", lambda: get_v326_radiobox_tracks("nicecream_green", "Nicecream.fm Green", "https://onlineradiobox.com/uk/nicecreamgreen/playlist/?lang=en"), "__last_radio_key_nicecream_green"),
        "caprice_slowcore": ("Radio Caprice - Slowcore / Sadcore", lambda: v318.fetch_tracks("caprice_slowcore"), "__last_radio_key_caprice_slowcore"),
        "caprice_indie_twee": ("Radio Caprice - Indie / Twee Pop", lambda: v318.fetch_tracks("caprice_indie_twee"), "__last_radio_key_caprice_indie_twee"),
        "radio_80s80s_darkwave": ("80s80s Dark Wave", lambda: get_v326_radiobox_tracks("radio_80s80s_darkwave", "80s80s Dark Wave", "https://onlineradiobox.com/de/80s80sdarkwave/playlist/?lang=en"), "__last_radio_key_radio_80s80s_darkwave"),
        "laut_fm_feist_radio": ("laut.fm Feist Radio", lambda: get_v326_laut_tracks("laut_fm_feist_radio", "laut.fm Feist Radio", "feist-radio"), "__last_radio_key_laut_fm_feist_radio"),
        "laut_fm_faye_webster_radio": ("laut.fm Faye Webster Radio", lambda: get_v326_laut_tracks("laut_fm_faye_webster_radio", "laut.fm Faye Webster Radio", "faye-webster-radio"), "__last_radio_key_laut_fm_faye_webster_radio"),
        "laut_fm_neutral_milk_hotel_radio": ("laut.fm Neutral Milk Hotel Radio", lambda: get_v326_laut_tracks("laut_fm_neutral_milk_hotel_radio", "laut.fm Neutral Milk Hotel Radio", "neutral-milk-hotel-radio"), "__last_radio_key_laut_fm_neutral_milk_hotel_radio"),
        "laut_fm_moby_radio": ("laut.fm Moby Radio", lambda: get_v326_laut_tracks("laut_fm_moby_radio", "laut.fm Moby Radio", "moby-radio"), "__last_radio_key_laut_fm_moby_radio"),
        "laut_fm_brent_faiyaz_radio": ("laut.fm Brent Faiyaz Radio", lambda: get_v326_laut_tracks("laut_fm_brent_faiyaz_radio", "laut.fm Brent Faiyaz Radio", "brent-faiyaz-radio"), "__last_radio_key_laut_fm_brent_faiyaz_radio"),
        "laut_fm_partynextdoor_radio": ("laut.fm PARTYNEXTDOOR Radio", lambda: get_v326_laut_tracks("laut_fm_partynextdoor_radio", "laut.fm PARTYNEXTDOOR Radio", "partynextdoor-radio"), "__last_radio_key_laut_fm_partynextdoor_radio"),
        "duyster": ("Duyster archief", lambda: [], "__last_radio_key_duyster"),
    }
    _v311_start = time.monotonic()
    radio_sources = v277_fetch_sources(source_catalog, RADIO_SOURCE_ORDER)
    _v315_variants = v315.refresh(radio_sources)
    print(f"v315: {_v315_variants} alternatieve bronspellingen beschikbaar (alleen zoekhints).")
    _v311_radio_seconds = time.monotonic() - _v311_start

    print()

    for source in radio_sources:
        print(
            f"   {source['name']}: "
            f"{len(source['tracks'])} nummers gevonden."
        )

    # ---------------------------------
    # LIVE QUEUE
    #
    # Persistente wachtrij, inclusief eerder opgebouwde radio-achterstand.
    # Geen bestaande nummers wissen bij een code-update.
    # ---------------------------------

    live_queue_file = os.path.join(
        DATA_DIR,
        "vuurland_live_queue.json"
    )

    try:
        with open(live_queue_file, "r") as f:
            live_queue = json.load(f)
    except FileNotFoundError:
        live_queue = []

    if not isinstance(live_queue, list):
        raise ValueError("Live queue is geen JSON-lijst; niet overschrijven")

    # De acht livebronnen én het Duyster-archief mogen in deze FIFO blijven.
    # Andere uitgeschakelde radiozenders blijven geweerd.
    before_source_filter = len(live_queue)
    live_queue = [item for item in live_queue if (
        isinstance(item, dict) and (v274.direct_uri(item) or (
        str(item.get("source") or "vuurland").strip() in FIFO_SOURCE_ORDER
        and not skip_unavailable_radio_x_recording(
            item.get("source"), item.get("artist"), item.get("title"))
        and not skip_unavailable_dkfm_edge_recording(
            item.get("source"), item.get("artist"), item.get("title"))
        and (item.get("source") == "dark_edge" or not global_music_reject_reason(
            item.get("artist", ""), item.get("title", "")))
        and (item.get("source") != "dark_edge" or dark_edge_track_allowed(
            item.get("artist", ""), item.get("title", "")))
        ))
    )]
    if len(live_queue) != before_source_filter:
        removed_count = before_source_filter - len(live_queue)
        print(f"🧹 {removed_count} wachtende nummers van uitgeschakelde bronnen verwijderd.")
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

    # v276: purge the entire existing radio FIFO before any Spotify request.
    if v276_clean_radio_queue(live_queue):
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

    # v48: interviews uit reeds bestaande wachtrij filteren vóór de scheduler.
    interviews_in_queue = sum(
        isinstance(x, dict) and not v274.direct_uri(x) and is_interview_fragment(x.get("title", ""))
        for x in live_queue
    )
    if interviews_in_queue:
        live_queue = [x for x in live_queue if not (
            isinstance(x, dict) and not v274.direct_uri(x) and is_interview_fragment(x.get("title", ""))
        )]
        print(f"⏭️ {interviews_in_queue} interviewfragment(en) uit wachtrij gehaald zonder Spotify Search.")

    # ---------------------------------
    # CACHE / GEZIEN
    # ---------------------------------

    seen = load_seen()
    cache = load_cache()

    # One-time recovery of legacy laut.fm language-review deferrals.
    # Do not reset Spotify retry/candidate strategy cooldowns.
    if not cache.get("__laut_fm_shared_language_filter_v1"):
        recovered = 0
        for item in live_queue:
            if (isinstance(item, dict) and item.get("source") == "laut_fm_post_rock"
                    and item.get("_v34_retry_at") and not item.get("_v34_search_variant")
                    and not item.get("_v270_retry")
                    and v106_language_decision(item.get("artist", ""), item.get("title", "")) == "review"):
                item.pop("_v34_retry_at", None)
                recovered += 1
        if recovered:
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        cache["__laut_fm_shared_language_filter_v1"] = True
        save_cache(cache)
        print(f"laut.fm: {recovered} oude taalwachttijden verwijderd.")

    # Nieuwe start november 2026: bewaar Spotify playlist-volume-ID's en API
    # cooldowns, maar vergeet oude radioplays, FIFO en oude playlistinventaris.
    # De bestaande Spotify-playlists en likes worden NOOIT verwijderd.
    reset_token = "2026-11-01-three-radio-fresh-start"
    if cache.get("__three_radio_reset_token") != reset_token:
        live_queue.clear()
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_seen(set())
        seen.clear()
        preserved = {k: v for k, v in cache.items() if (
            k in ("__vuurland_volume_playlists", "__spotify_api_blocked_until",
                  "__spotify_search_blocked_until", "__spotify_server_error_until",
                  "__v150_next_spotify_round_at", v305.KEY)
        )}
        cache.clear()
        cache.update(preserved)
        cache["__three_radio_reset_token"] = reset_token
        cache["__v69_radio_only_fresh_start"] = False
        cache["__v69_bootstrap_complete"] = True
        cache["__v172_live_only_reset"] = "2026-10-29-live-only"
        cache["__v173_radio_reset"] = "2026-10-29-four-live"
        cache["__v160_vuurland_history_restored"] = "vuurland-history-after-manual-rebuild-2026-10-28"
        cache["__v167_four_histories_restored"] = "four-radio-histories-after-fresh-playlist-scan-2026-10-28"
        cache["__v159_rebuild_scanned"] = None
        cache["__v165_existing_playlist_imported"] = None
        save_cache(cache)
        print("🆕 Drie bronnen vanaf nul: oude FIFO/cache gewist; Spotify-playlist wordt volledig opnieuw ingelezen.")
    # v185: eenmalige, blokkerende Spotify-herscan na handmatige BSH-import.
    # Behoud FIFO, radiogeheugen, Spotify-playlist en alle likes.
    # Zolang de scan niet volledig klaar is, geen nieuwe Spotify-toevoegingen.
    v185_token = "2026-11-01-bsh-manual-import-full-scan"
    if cache.get("__v185_manual_import_scan") != v185_token:
        cache["__v185_manual_import_scan"] = v185_token
        cache["__v159_rebuild_scanned"] = None
        cache["__v165_existing_playlist_imported"] = None
        cache["__playlist_isrc_cache_ready"] = False
        cache.pop("__v166_playlist_scan", None)
        cache.pop("__v177_playlist_delta", None)
        save_cache(cache)
        print("📋 v185: volledige Spotify-herscan gestart vóór nieuwe FIFO-toevoegingen.")
    # Radio X Chilled opnieuw live activeren met een verse nulmeting.
    # Behoud bestaande FIFO, playlistinventaris, likes en Spotify-cooldowns.
    if not cache.get("__radio_x_chilled_reactivated_20261102"):
        cache.setdefault("__v96_radio_snapshots", {}).pop("radio_x_chilled", None)
        cache.setdefault("__v174_radio_snapshot_times", {}).pop("radio_x_chilled", None)
        cache["__radio_x_chilled_reactivated_20261102"] = True
        save_cache(cache)
    # v256: Radio Britannia reactivation + new WBRU. Fresh baseline ONLY,
    # never replay any of the seven-day RadioBox histories on first poll.
    # Other sources, queues, playlist inventory, likes, cooldowns unchanged.
    if not cache.get("__v256_new_radio_baseline_20261117"):
        for sid in ("radio_britannia", "wbru"):
            cache.setdefault("__v96_radio_snapshots", {}).pop(sid, None)
            cache.setdefault("__v174_radio_snapshot_times", {}).pop(sid, None)
            cache.setdefault("__v47_radio_discovered", {}).pop(sid, None)
        cache["__v256_new_radio_baseline_20261117"] = True
        save_cache(cache)
    if not cache.get("__new_indie_pinguin_baseline_20261124"):
        for sid in ("indie_x_fm", "pinguin_radio"):
            for key in ("__v96_radio_snapshots", "__v174_radio_snapshot_times", "__v47_radio_discovered"):
                cache.setdefault(key, {}).pop(sid, None)
        cache["__new_indie_pinguin_baseline_20261124"] = True
        save_cache(cache)
    # DKFM Edge bij eerste activering nulmeten, zodat oude RadioBox-historiek
    # niet in één keer de bestaande FIFO vult. Alle andere state blijft intact.
    if not cache.get("__v186_dkfm_edge_four_source_baseline"):
        cache.setdefault("__v96_radio_snapshots", {}).pop("dkfm_edge", None)
        cache.setdefault("__v174_radio_snapshot_times", {}).pop("dkfm_edge", None)
        cache.setdefault("__v47_radio_discovered", {}).pop("dkfm_edge", None)
        cache["__v186_dkfm_edge_four_source_baseline"] = True
        save_cache(cache)
    # Radio X-hoofdstation: nieuwe bron start met een actuele nulmeting,
    # zonder eerdere 7 dagen radiogeschiedenis in de FIFO in te halen.
    if not cache.get("__v188_radio_x_main_baseline_20261105"):
        cache.setdefault("__v96_radio_snapshots", {}).pop("radio_x_main", None)
        cache.setdefault("__v174_radio_snapshot_times", {}).pop("radio_x_main", None)
        cache["__v188_radio_x_main_baseline_20261105"] = True
        save_cache(cache)
    # DKFM-reactivatie 2026-11-05: voor alle drie een verse nulmeting,
    # zonder oude uitzendingen ineens aan de FIFO toe te voegen.
    # Bestaande FIFO, historische Spotify-cache en likes intact laten.
    if not cache.get("__v187_dkfm_three_reactivated_20261105"):
        for dkfm_sid in ("dkfm_edge", "dkfm_shoegaze", "dkfm_classic"):
            cache.setdefault("__v96_radio_snapshots", {}).pop(dkfm_sid, None)
            cache.setdefault("__v174_radio_snapshot_times", {}).pop(dkfm_sid, None)
        cache["__v187_dkfm_three_reactivated_20261105"] = True
        save_cache(cache)
    # 2026-11-09: de twee extra DKFM-feeds pas vanaf de eerste actuele
    # radiometing verzamelen. Nooit zeven dagen oude RadioBox-uitzendingen
    # of eerder ontdekte nummers in de bestaande FIFO importeren.
    # Deze marker geldt uitsluitend voor Shoegaze/Classic; Edge, Duyster,
    # Spotify-cache, likes en alle overige snapshots blijven ongewijzigd.
    if not cache.get("__v213_dkfm_shoegaze_classic_baseline_20261109"):
        for dkfm_sid in ("dkfm_shoegaze", "dkfm_classic"):
            cache.setdefault("__v96_radio_snapshots", {}).pop(dkfm_sid, None)
            cache.setdefault("__v174_radio_snapshot_times", {}).pop(dkfm_sid, None)
            cache.setdefault("__v47_radio_discovered", {}).pop(dkfm_sid, None)
        cache["__v213_dkfm_shoegaze_classic_baseline_20261109"] = True
        save_cache(cache)
    # Nieuwe bron alleen vanaf de eerste live meting, nooit oude historie.
    # Alleen Dark Edge snapshots opschonen; playlist, likes, FIFO en andere
    # radiobronnen blijven intact.
    if not cache.get("__dark_edge_strict_baseline_20261105"):
        cache.setdefault("__v96_radio_snapshots", {}).pop("dark_edge", None)
        cache.setdefault("__v174_radio_snapshot_times", {}).pop("dark_edge", None)
        cache["__dark_edge_strict_baseline_20261105"] = True
        save_cache(cache)
    # Bij heractivering van Big Sonic Heaven eerst een verse nulmeting doen.
    # Laat bestaande FIFO, andere radiobronnen, playlist-cache en cooldowns intact.
    if not cache.get("__v185_big_sonic_three_source_baseline"):
        cache.setdefault("__v96_radio_snapshots", {}).pop("big_sonic_heaven", None)
        cache.setdefault("__v174_radio_snapshot_times", {}).pop("big_sonic_heaven", None)
        cache.setdefault("__v47_radio_discovered", {}).pop("big_sonic_heaven", None)
        cache["__v185_big_sonic_three_source_baseline"] = True
        save_cache(cache)
    # v180: alleen de heringeschakelde Big Sonic Heaven-bron nulmeten.
    # Oude snapshots mogen geen historische plays opnieuw importeren.
    # Behoud de volledige FIFO, Spotify-cache, matcher en API-cooldowns.
    if not cache.get("__v180_big_sonic_fresh_start"):
        cache.setdefault("__v96_radio_snapshots", {}).pop("big_sonic_heaven", None)
        cache.setdefault("__v174_radio_snapshot_times", {}).pop("big_sonic_heaven", None)
        cache["__v180_big_sonic_fresh_start"] = True
        save_cache(cache)
    # v172: fresh LIVE start (not RadioBox history import); keep Spotify safety.
    # v169: start once with fresh radio history from all four sources.
    # Keep Spotify playlist dedupe, pending likes, and rate-limit timestamps.
    if cache.get("__v172_live_only_reset") != "2026-10-29-live-only":
        live_queue.clear()
        cache["__v95_live_fifo_initialized"] = True
        cache["__v71_six_matcher_retries_released"] = True
        cache["__v160_vuurland_history_restored"] = "vuurland-history-after-manual-rebuild-2026-10-28"
        cache["__v167_four_histories_restored"] = "four-radio-histories-after-fresh-playlist-scan-2026-10-28"
        snapshots = cache.setdefault("__v96_radio_snapshots", {})
        discovered = cache.setdefault("__v47_radio_discovered", {})
        for sid in RADIO_SOURCE_ORDER:
            snapshots.pop(sid, None)
            discovered[sid] = []
        cache["__v47_failed_tracks"] = {}
        # Reset old negative radio matching decisions, never the API cooldown.
        for key in list(cache):
            if key.startswith("__not_found_v35__"):
                cache.pop(key, None)
        cache["__v172_live_only_reset"] = "2026-10-29-live-only"
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print("🆕 v172: oude radio-FIFO gereset; alle vier bronnen eerst nulmeten, daarna alleen nieuwe plays.")

    # v173: eenmalige reset van uitsluitend oude radiogegevens.
    # Behoud de huidige live FIFO, Spotify-inventaris en alle API-cooldowns.
    if cache.get("__v173_radio_reset") != "2026-10-29-four-live":
        cache["__v96_radio_snapshots"] = {}
        cache["__v47_radio_discovered"] = {}
        cache["__v47_failed_tracks"] = {}
        for key in ("__v51_radio_unmatched", "__v51_radio_failed_searches",
                    "__v51_radio_failed_cycles"):
            cache[key] = {}
        for key in list(cache):
            if key.startswith("__not_found_v35__"):
                cache.pop(key, None)
        for sid in RADIO_SOURCE_ORDER:
            cache.pop(f"__last_radio_key_{sid}", None)
        save_seen(set())
        seen.clear()
        cache["__v173_radio_reset"] = "2026-10-29-four-live"
        save_cache(cache)
        print("🧹 v173: oude radiocache gereset; FIFO en Spotify-veiligheidsgegevens behouden.")

    # =================================
    # MATCHING CACHE MIGRATIE
    # =================================
    #
    # Een eerdere matcher kon bij:
    # Sufjan Stevens - Love Yourself
    # de verkeerde versie (Short Reprise) cachen.
    #
    # Alleen deze bekende foutieve search-cache wordt
    # eenmalig verwijderd. De grote playlist-cache blijft
    # volledig behouden.

    MATCHING_RULES_VERSION = 35
    if cache.get(
        "__matching_rules_version"
    ) != MATCHING_RULES_VERSION:

        bad_positive_cache_keys = {
            "sufjan stevens|||love yourself",
            "pinback|||loro",
            "ise|||ik reis door de nacht (live)",
            "the flaming lips|||do you realise",
            "taylor swift feat bon iver|||exile",
            "the beatles|||dear prudence",
            "led zeppelin|||the rain song",
            "santana|||flor d'luna (moonflower)",
            "robert plant|||song to the siren",
            "sasami & angie mcmahon|||honeycrash",
            "sam fender & holly humberstone|||seventeen going under",
            "doc watson & david grisman|||summertime",
            "sam roberts|||hard road",
            "liz cooper & the stampede|||the night",
            "lyle lovett|||friend of the devil",
            "robert plant|||killing the blues",
            "kids with buns|||nothing",
        }

        removed_bad_cache_keys = []

        for bad_key in bad_positive_cache_keys:
            if bad_key in cache:
                cache.pop(bad_key, None)
                removed_bad_cache_keys.append(bad_key)

        cache[
            "__matching_rules_version"
        ] = MATCHING_RULES_VERSION

        save_cache(cache)

        if removed_bad_cache_keys:
            print(
                "🧹 Oude foutieve matching-cache verwijderd: "
                + ", ".join(sorted(removed_bad_cache_keys))
            )

    # v49: twee door de gebruiker exact gelinkte Spotify-tracks hoeven
    # niet langer een oude 24-uurs 'niet gevonden'-cooldown af te wachten.
    # Houd bestaande geschiedenis, seen, queue en andere cache-items intact.
    if not cache.get("__v49_confirmed_links_released"):
        for exact_artist, exact_title in (
            ("father john misty", "to r."),
            ("iso68", "est plus"),
        ):
            exact_key = _v47_key(exact_artist, exact_title)
            cache.pop(f"__not_found_v{MATCHING_RULES_VERSION}__" + exact_key, None)
            cache.pop(f"__match_v{MATCHING_RULES_VERSION}__" + exact_key, None)
            failed_item = cache.get("__v47_failed_tracks", {}).get(exact_key)
            if isinstance(failed_item, dict):
                failed_item["failed_at"] = 0
            for queued_item in live_queue:
                if isinstance(queued_item, dict) and _v47_key(
                    queued_item.get("artist", ""), queued_item.get("title", "")
                ) == exact_key:
                    queued_item.pop("_v34_retry_at", None)
                    queued_item["_v34_search_variant"] = 0
        cache["__v49_confirmed_links_released"] = True
        print("🎯 v49: bevestigde Spotify-links voor To R. en Est Plus vrijgegeven.")

    # v71: alleen de zes door de gebruiker nagekeken afwijzingen éénmalig
    # opnieuw proberen. Neem de ECHTE bron uit de bestaande cache over;
    # maak geen radio-uitzending of artiest-/titelvariant uit het niets.
    if not cache.get('__v71_six_matcher_retries_released'):
        reviewed = {
            (normalize_match(a), normalize_match(t))
            for a, t in (
                ('THE ANXIETY (WILLOW & TYLER COLE)', 'Meet me at our spot'),
                ('Meshell Ndegeocello', 'Don’t You Want Me (with Cat Power)'),
                ('ESKOBAR & HEATHER NOVA', 'Someone'),
                ('Mark Knopfler and Emmylou Harris', 'Beachcombing'),
                ('Vince Guaraldi', 'Charlie Brown Theme'),
                ('Eurythmics', 'Here Comes the Rain Again (acoustic)'),
            )
        }
        active = {_v47_key(x.get('artist',''), x.get('title',''))
                  for x in live_queue if isinstance(x,dict)}
        released = 0
        old_failed = cache.setdefault('__v47_failed_tracks', {})
        parked = cache.setdefault('__v51_radio_unmatched', {})
        all_keys = set(old_failed) | set(parked)
        for key in sorted(all_keys):
            entry = parked.get(key) or old_failed.get(key)
            if not isinstance(entry, dict):
                continue
            artist, title = entry.get('artist',''), entry.get('title','')
            if (normalize_match(artist), normalize_match(title)) not in reviewed:
                continue
            source = entry.get('source')
            if source not in ('vuurland', 'mellow_mix', 'big_sonic_heaven'):
                continue
            old_failed.pop(key,None)
            parked.pop(key,None)
            cache.get('__v51_radio_failed_searches', {}).pop(key,None)
            cache.get('__v51_radio_failed_cycles', {}).pop(key,None)
            cache.pop(f'__not_found_v{MATCHING_RULES_VERSION}__'+key,None)
            cache.pop(f'__match_v{MATCHING_RULES_VERSION}__'+key,None)
            if key not in active:
                live_queue.append({'artist':artist, 'title':title, 'source':source,
                                   '_v34_search_variant':0})
                active.add(key)
            released += 1
        for item in live_queue:
            if not isinstance(item, dict):
                continue
            if (normalize_match(item.get('artist','')),
                normalize_match(item.get('title',''))) in reviewed:
                item.pop('_v34_retry_at',None)
                item['_v34_search_variant']=0
        cache['__v71_six_matcher_retries_released'] = True
        if released:
            print(f'♻️ v71: {released} eerder geparkeerde nummers opnieuw ingepland.')

    # v95: eenmalige overgang naar uitsluitend uitzendingen VANAF de omschakeling.
    # Bewaar de oude wachtrij als archief in de bestaande cache: geen verlies
    # van informatie, maar geen historische Spotify-zoekopdrachten meer.
    # Vereis drie geslaagde RadioBox-metingen voordat de nulmeting plaatsvindt.
    if not cache.get("__v95_live_fifo_initialized"):
        if any(not src.get("tracks") for src in radio_sources
               if src["id"] in RADIO_SOURCE_ORDER[:3]):
            print("⏳ v95: wacht op drie volledige bronmetingen vóór live-start; "
                  "bestaande wachtrij blijft bewaard.")
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_cache(cache)
            return
        archived = cache.setdefault("__v95_archived_pre_live_queue", [])
        archived.extend(x for x in live_queue if isinstance(x, dict))
        removed = len(live_queue)
        live_queue.clear()
        discovered = cache.setdefault("__v47_radio_discovered", {})
        for src in radio_sources:
            previous = set(discovered.get(src["id"], []))
            previous.update(_v47_key(a, t) for a, t in src["tracks"] if a and t)
            discovered[src["id"]] = sorted(previous)
        # Oude mislukte matches blijven in het archief, niet actief als retries.
        old_failed = cache.get("__v47_failed_tracks", {})
        if isinstance(old_failed, dict):
            cache["__v95_archived_pre_live_failures"] = dict(old_failed)
            cache["__v47_failed_tracks"] = {}
        cache["__v95_live_fifo_initialized"] = True
        # Behoud de beurtrolcursor van de bestaande state.
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print(f"🕒 v95: live-start vanaf huidige RadioBox-meting; "
              f"{removed} oude wachtitems veilig gearchiveerd, niet meer actief.")

    # Geen historische herstel-injecties in de nieuwe live FIFO.
    # De bestaande matcher- en playlist-cache blijven behouden.

    queued_keys = {
        f"{normalize_match(item.get('artist', ''))}|||"
        f"{normalize_match(item.get('title', ''))}"
        for item in live_queue
        if isinstance(item, dict)
    }

    # v47: registreer ALLE zichtbare RadioBox-titels; niet alleen de
    # nummers vóór de vorige cursor. Dit gebruikt geen Spotify Search.
    for source in radio_sources:
        if source["tracks"]:
            artist, title = source["tracks"][0]
            cache[source["cache_key"]] = _v47_key(artist, title)

    added_to_live_queue = v96_collect_live_plays(
        radio_sources, cache, seen, live_queue, MATCHING_RULES_VERSION,
        playlist_keys_factory=V323PlaylistKeys)
    if added_to_live_queue:
        print(f"🆕 {added_to_live_queue} beschikbare RadioBox-titels in wachtrij.")
    else:
        print("ℹ️ Geen nieuwe, nog niet gescande RadioBox-titels.")

    # v194: alleen tien bewezen metadata-false-negatives uit 12 rapporten
    # eenmalig opnieuw testen. Bron uitsluitend uit bewaarde radiostate,
    # geen extra Spotify-call, geen reset en bestaande queue-volgorde intact.
    def _v194_eligible(artist, title):
        return not (
            v276_non_music(None, artist, title)
            or v191_is_german_vocal_risk(artist, title)
            or v140_is_unwanted_language_title(title, artist)
            or v131_block_nonlatin_east_asian(artist, title)
            or is_confirmed_german_vocal(artist, title)
            or v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS
        )

    v194_release_reports(
        cache, live_queue, seen,
        active_sources=RADIO_SOURCE_ORDER,
        make_key=_v47_key,
        in_playlist=v323_readonly_matcher(),
        eligible=_v194_eligible,
    )

    # Owner-requested retry of all observed Lorelei misses.
    # Keep their original source, FIFO sequence and all Spotify rate limits.
    # Only existing failed queue items are unlocked; never invent radio plays.
    if not cache.get("__lorelei_salone_alias_retry"):
        _v279_refreshed = 0
        _v279_playlist = V323PlaylistKeys(cache.get("__playlist_keys", []) or [])
        for _v279_item in live_queue:
            if not isinstance(_v279_item, dict) or v274.direct_uri(_v279_item):
                continue
            _v279_artist = _v279_item.get("artist", "")
            _v279_song = _v279_item.get("title", "")
            if (v101_radio_key(_v279_artist, _v279_song)[0] != "lorelei"
                    or not _v194_eligible(_v279_artist, _v279_song)
                    or global_music_reject_reason(_v279_artist, _v279_song)):
                continue
            _v279_key = _v47_key(_v279_artist, _v279_song)
            if (_v279_key in seen or _v279_key in _v279_playlist
                    or radio_matches_playlist(_v279_artist, _v279_song, _v279_playlist)):
                continue
            if not (_v279_item.get("_v270_retry") or _v279_item.get("_v34_search_variant")
                    or any(_v279_key in cache.get(store, {}) for store in (
                        "__v51_radio_failed_searches", "__v47_failed_tracks", "__v51_radio_unmatched",
                        "__v270_attempted_misses"))):
                continue
            _v279_item.pop("_v34_retry_at", None)
            _v279_item.pop("_v264_matcher", None)
            _v279_item["_v34_search_variant"] = 0
            _v279_item["_v270_retry"] = True
            for _v279_store in ("__v51_radio_failed_searches", "__v51_radio_failed_cycles",
                                "__v47_failed_tracks", "__v51_radio_unmatched"):
                _v279_mapping = cache.get(_v279_store)
                if isinstance(_v279_mapping, dict):
                    _v279_mapping.pop(_v279_key, None)
            for _v279_version in (34, 35):
                cache.pop(f"__not_found_v{_v279_version}__" + _v279_key, None)
            _v279_refreshed += 1
        if _v279_refreshed:
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        cache["__lorelei_salone_alias_retry"] = True
        save_cache(cache)
        print(f"♻️ v279: {_v279_refreshed} Lorelei-missers opnieuw vrijgegeven op hun eigen FIFO-positie.")

    # v203: geteste matcherwijzigingen geven alleen relevante ECHTE missers
    # gefaseerd een nieuwe kans, ook zonder nieuwe radio-uitzending.
    # Maximaal 1 track / 6 uur, achteraan FIFO; reguliere Spotify-validatie,
    # uitsluitingen en 120s-budget blijven volledig verplicht.
    v203_release_matcher_upgrade(
        cache, live_queue, seen,
        active_sources=RADIO_SOURCE_ORDER,
        make_key=_v47_key,
        in_playlist=v323_readonly_matcher(),
        eligible=_v194_eligible,
    )

    # v193: één Duyster-archiefnummer per 120 seconden (hoogstens) ACHTER
    # de bestaande live radio-items. Geen Spotify Search of playlist-scan.
    # Willekeurige, herstartbestendige selectie uit alle archiefafleveringen,
    # inclusief aflevering 833. De bestaande FIFO blijft strikt intact.
    def _duyster_song_allowed(artist, title):
        if (is_interview_fragment(title)
                or global_music_reject_reason(artist, title)
                or v191_is_german_vocal_risk(artist, title)
                or v140_is_unwanted_language_title(title, artist)
                or v131_block_nonlatin_east_asian(artist, title)
                or is_confirmed_german_vocal(artist, title)
                or v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS):
            return False
        reason = dark_edge_reject_reason(artist, title)
        # Gerichte EDM-/punk-/metal- en persoonlijke uitsluitingen behouden.
        # Geen extra Spaans verbod: atmosfeer boven het land van herkomst.
        return reason not in (
            "geblokkeerde dance-/EDM-, punk-/metalartiest of persoonlijke uitzondering",
            "expliciet uitgesloten opname",
        )

    duyster_added = v274.enqueue_recent(cache, live_queue, seen, data_dir=DATA_DIR, key_func=_v47_key, allowed=_duyster_song_allowed, in_playlist=v323_readonly_matcher())
    if duyster_added:
        print("🎵 Duyster-archief toegevoegd aan de gewone Spotify-FIFO.")
    # Bewaar archiefcursor en FIFO vóór elke Spotify-cooldown/early return.
    v116_stamp_fifo(live_queue, cache)
    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
    save_cache(cache)

    # v181: herstel uitsluitend twee bewezen ontbrekende Vuurland-plays.
    # Geen volledige historie-import; FIFO, cache en 120s-tempo blijven intact.
    if not cache.get("__v181_vuurland_two_missing_recovered"):
        discovered_vuurland = set(cache.get("__v47_radio_discovered", {}).get("vuurland", []))
        queued_now = {_v47_key(x.get("artist", ""), x.get("title", ""))
                      for x in live_queue if isinstance(x, dict)}
        existing_keys = V323PlaylistKeys(cache.get("__playlist_keys", []))
        existing_uris = set(cache.get("__playlist_uris", []))
        for artist, title in (("Noah Kahan", "Porch Light"),
                              ("AURORA", "The Flood")):
            key = _v47_key(artist, title)
            cached_uri = cache.get(f"__match_v{MATCHING_RULES_VERSION}__" + key)
            if (key in discovered_vuurland and key not in queued_now
                    and key not in existing_keys and cached_uri
                    and cached_uri not in existing_uris
                    and not radio_matches_playlist(artist, title, existing_keys)):
                live_queue.append({"artist": artist, "title": title, "source": "vuurland"})
                queued_now.add(key)
                print(f"♻️ v181 ontbrekende Vuurland-play veilig hersteld: {artist} — {title}")
        cache["__v181_vuurland_two_missing_recovered"] = True
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)

    _v116_new = v116_stamp_fifo(live_queue, cache)
    if _v116_new:
        print(f"📥 v116: {_v116_new} queue-item(s) een vaste FIFO-positie gegeven.")

    # v237: eenmalige, door eigenaar gevraagde vervroegde Spotify-403 retry.
    # Bestaande 429-cooldowns blijven onaangeroerd. Na een nieuwe 403
    # blijft de normale lange cooldown gelden; dit is geen retry-lus.
    last_403 = cache.get("__v236_last_spotify_403")
    if (isinstance(last_403, dict)
            and not last_403.get("recovered_at")
            and not cache.get("__v237_manual_403_retry_attempted")
            and float(cache.get("__spotify_server_error_until", 0) or 0) > time.time()):
        cache["__v237_manual_403_retry_attempted"] = int(time.time())
        cache["__spotify_server_error_until"] = 0
        atomic_save_json(CACHE_FILE, cache, indent=2, ensure_ascii=False)
        print("🔄 v237: eenmalige vervroegde Spotify-403 hercontrole; "
              "bij nieuwe 403 blijft de normale pauze gelden.")

    # v67: blijf RadioBox volgen tijdens de Spotify-cooldown. De ingestie
    # hierboven gebruikt geen Spotify API; verdere matcher-/playliststappen
    # zouden dat wel kunnen doen. Daarom hier bewust vroeg terugkeren.
    if v305.blocked(cache):
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print("⏸️ " + v305.notice(cache))
        return
    blocked_until = float(cache.get("__spotify_api_blocked_until", 0) or 0)
    server_until = float(cache.get("__spotify_server_error_until", 0) or 0)
    if max(blocked_until, server_until) > time.time():
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        pause_until = max(blocked_until, server_until)
        kind = "Spotify 429-cooldown" if blocked_until >= server_until else "tijdelijke Spotify-serverpauze"
        print(f"⏸️ v70 RADIO-ONLY ({kind}) tot "
              f"{time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(pause_until))}.")
        print(f"📻 Nieuwe RadioBox-titels veilig bewaard; "
              f"{len(live_queue)} nummers in wachtrij; 0 Spotify-verzoeken.")
        return

    # v150: Development Mode gebruikt ook een gedeelde, niet-gepubliceerde
    # accountquota. Tijdens de pauze blijven de twaalf radiosources actief.
    # v151: interval 120 s, met gebundelde library-verzoeken.
    next_spotify_at = float(cache.get('__v150_next_spotify_round_at', 0) or 0)
    if time.time() < next_spotify_at:
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print(f"⏳ v150 SPOTIFY-BUDGET: nog {int(next_spotify_at - time.time())} s; radio blijft lopen; "
              f"{len(live_queue)} nummers veilig in FIFO; 0 Spotify-calls.")
        return
    # Leg het volgende tijdslot vast VOOR enige Spotify-call.
    cache['__v150_next_spotify_round_at'] = time.time() + 120
    save_cache(cache)

    blocked_now, removed_from_queue = (0, 0)
    if blocked_now or removed_from_queue:
        print(f"🧹 v50: {blocked_now} oude Duyster-missers uitgesloten; "
              f"{removed_from_queue} herhaalde wachtrij-items verwijderd.")
    rechecks = 0  # v54: geen ongefilterde Duyster-revivals
    if rechecks:
        print(f"♻️ v51: {rechecks} vroegere Duyster-misser opnieuw ingepland met nieuwe matcher.")
    released_radio = 0  # v95: oude radio-fouten niet opnieuw activeren
    if released_radio:
        print(f'♻️ v51: {released_radio} radio-misser opnieuw beoordeeld na matcherupdate.')
    restored = v47_restore_retries(cache, seen, live_queue)
    if restored:
        print(f"🔁 {restored} eerdere onbetrouwbare match(es) opnieuw ingepland.")

    # v119: verwijder Duitse TITELS uit de bestaande wachtrij; geen Spotify-mutatie.
    # Duitse artiesten met niet-Duitse titels blijven behouden.
    # v131: bestaande en nieuw toegevoegde FIFO-items vóór Spotify opschonen.
    _v131_before = len(live_queue)
    live_queue = [x for x in live_queue if not (
        isinstance(x, dict) and not v274.direct_uri(x) and x.get("source") != "dark_edge"
        and v131_block_nonlatin_east_asian(
            x.get("artist", ""), x.get("title", "")))]
    if len(live_queue) != _v131_before:
        print(f"⏭️ v131: {_v131_before - len(live_queue)} CJK-titel(s)/artiest(en) uit FIFO geweerd.")
    _v119_before = len(live_queue)
    live_queue = [x for x in live_queue if isinstance(x, dict) and
                  x.get("source") in FIFO_SOURCE_ORDER and
                  (v274.direct_uri(x) or x.get("source") == "dark_edge" or
                    (not v140_is_unwanted_language_title(x.get("title", ""), x.get("artist", ""))
                     and not is_confirmed_german_vocal(x.get("artist", ""), x.get("title", "")))) and
                  not (x.get("source") == "indie_select" and indie_select_blocks_german(x.get("artist", ""), x.get("title", "")))]
    _v119_removed = _v119_before - len(live_queue)
    if _v119_removed:
        print(f"🧹 v119: {_v119_removed} Duitstalige titel(s)/bevestigde Duitse zang uit live queue verwijderd.")
    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
    save_cache(cache)

    if v276_clean_radio_queue(live_queue):
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

    _v116_restored = v116_stamp_fifo(live_queue, cache)
    if _v116_restored:
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print(f"📥 v116: {_v116_restored} herstelde queue-item(s) achteraan genummerd.")

    # ---------------------------------
    # ALS ER GEEN NUMMER TE VERWERKEN IS
    # ---------------------------------

    if v274.retire_personal_source(cache):
        save_cache(cache)
        print("Volume 3: eenmalige herinventaris na handmatig kopieren; persoonlijke bron uitgeschakeld.")
    if not live_queue and cache.get("__v274_vol3_complete"):
        # v120: geen bronbeurtrol, ook niet wanneer de wachtrij leeg is.
        atomic_save_json(live_queue_file, [], indent=2, ensure_ascii=False)
        save_cache(cache)
        print("ℹ️ v120: gezamenlijke live queue is leeg.")
        return

    # v146: tijdslot vóór alle Spotify API-werkzaamheden, niet vóór radio-ingestie.
    # Bewaar slot duurzaam: nieuwe runner kan de ontwikkelaarsquota niet omzeilen.
    V146_SPOTIFY_INTERVAL_SECONDS = 60
    v146_now = time.time()
    v146_last = float(cache.get("__v146_spotify_budget_slot", 0) or 0)
    if 0 <= v146_now - v146_last < V146_SPOTIFY_INTERVAL_SECONDS:
        remaining = int(V146_SPOTIFY_INTERVAL_SECONDS - (v146_now - v146_last)) + 1
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print(f"🌱 v146 RADIO-ONLY: volgend Spotify-slot over {remaining}s; "
              f"{len(live_queue)} FIFO-items veilig bewaard; 0 Spotify-API-aanvragen.")
        return
    cache["__v146_spotify_budget_slot"] = v146_now
    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
    save_cache(cache)
    print("📊 v146: Spotify-slot gestart (max. één toevoeging, één Search; overige API-aanvragen gemeten).")

    # v159: gebruiker heeft de Vuurland-playlist handmatig heropgebouwd.
    # Eenmalig live Spotify-count + complete playlistscan verplichten.
    # Token wordt pas na een geslaagde volledige scan gemarkeerd.
    V159_REBUILD_TOKEN = "vuurland-live-only-rescan-v172-2026-10-29"
    if cache.get("__v159_rebuild_scanned") != V159_REBUILD_TOKEN:
        cache["__vuurland_active_playlist_count"] = None

    # ---------------------------------
    # PLAYLIST
    # ---------------------------------

    try:
        v274.register_volume(cache)
        # Owner confirmed Vol 3 full and supplied the existing Vol 4 URL.
        # Index manual additions before any writes to the new playlist.
        if not v298.prepare(cache, spotify_request, make_playlist_keys, save_cache):
            return
        (
            playlist_id,
            active_volume_number,
            active_playlist_count,
        ) = get_active_volume_playlist(cache)

        if active_volume_number >= 1:
            _retry_one_pending_library_like(cache)

    except RuntimeError as error:
        if "Spotify rate-limit actief" in str(error):
            reset_live_sync_after_rate_limit(
                live_queue_file,
                cache
            )
        raise

    # ---------------------------------
    # SPOTIFY SEARCH LIMIET
    # ---------------------------------

    global SPOTIFY_SEARCH_HTTP_USED
    SPOTIFY_SEARCH_HTTP_USED = 0
    searches_used = 0
    MAX_SEARCHES_PER_RUN = 1  # v66: één gedeelde Spotify Search per 120 seconden
    NOT_FOUND_COOLDOWN_SECONDS = 86400  # 24 uur

    if not v274.inventory(cache, spotify_request, make_playlist_keys, save_cache):
        return
    v274.retire_old_duyster(live_queue, cache)
    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
    save_cache(cache)
    v116_stamp_fifo(live_queue, cache)
    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
    save_cache(cache)
    if AUTOMATIC_PLAYLIST_INVENTORY_ENABLED:
        v129_restore_volume_dedupe(cache, active_volume_number)
    # ---------------------------------
    # SPOTIFY PLAYLIST CACHE
    # ---------------------------------

    playlist_keys = V323PlaylistKeys(
        cache.get("__playlist_keys", [])
    )

    playlist_uris = set(
        cache.get("__playlist_uris", [])
    )

    playlist_isrcs = set(
        cache.get("__playlist_isrcs", [])
    )

    spotify_uri_isrc = dict(
        cache.get("__spotify_uri_isrc", {})
    )

    playlist_isrc_cache_ready = bool(
        cache.get("__playlist_isrc_cache_ready", False)
    )

    playlist_cache_time = cache.get(
        "__playlist_cache_time",
        0
    )

    # v185: gebruiker beheert playlist en dubbels handmatig met JMPerez.
    # Volledige scans blijven uit; de historische cache mag NOOIT door een
    # kortere actuele playlist vervangen worden (anders keren verwijderde
    # nummers terug). Bewaar URI, ISRC en artiest/titel ook na verwijdering.
    if not playlist_isrc_cache_ready:
        print('🛑 Geen betrouwbare historische playlist-cache: geen automatische import of Spotify-toevoegingen.')
        return

    # v163: grote playlists niet dagelijks volledig herlezen.
    # De dagelijkse scan veroorzaakte honderden Spotify GET-verzoeken en 429.
    # Laat de conservatieve URI/ISRC-dedupe-cache intact en controleer nog
    # steeds elke ronde het playlisttotaal (nieuwe externe toevoegingen
    # activeren de volledige scan). Periodiek maximaal eenmaal per 7 dagen.
    # Bij verwijderingen blijft de cache bewust conservatief tot de scan.
    PLAYLIST_CACHE_SECONDS = 7 * 86400
    # v165: eenmalige import na handmatige heropbouw (2524 bestaande
    # nummers). Geen toevoeging/like tot de actuele playlist is gelezen.
    # Marker wordt pas na volledige succesvolle scan opgeslagen.
    EXISTING_PLAYLIST_IMPORT_TOKEN = "vuurland-live-only-import-v172-2026-10-29"
    # v162: een verwijdering vereist geen dure volledige playlistscan.
    # De bestaande duplicaatcache blijft conservatief (kan verwijderde
    # nummers tijdelijk blijven herkennen), zodat geen dubbele opnames
    # worden toegevoegd. De normale periodieke refresh blijft bestaan.
    # v164: het totaal niet in elke Spotify-ronde via GET opvragen.
    # v184: hoogstens om het uur, omdat de kopscan elke 10 minuten loopt.
    # Als de cache ontbreekt of een rebuild nodig is, wel onmiddellijk checken.
    playlist_count_check_due = (
        not isinstance(active_playlist_count, int)
        or cache.get("__v159_rebuild_scanned") != V159_REBUILD_TOKEN
        or cache.get("__v165_existing_playlist_imported") != EXISTING_PLAYLIST_IMPORT_TOKEN
        or time.time() - float(cache.get("__v164_playlist_count_checked_at", 0) or 0) >= 3600
    )
    if playlist_count_check_due:
        actual_playlist_total = _get_playlist_total(playlist_id)
        cache["__v164_playlist_count_checked_at"] = int(time.time())
        save_cache(cache)
    else:
        actual_playlist_total = active_playlist_count
    playlist_count_changed = False  # Groei alleen is geen reden voor een volledige herscan.
    if actual_playlist_total < active_playlist_count:
        # Bij krimp kunnen offsetposities verschuiven: oude delta is ongeldig.
        cache.pop("__v177_playlist_delta", None)
        print(f"💾 v162: playlist verkleind ({active_playlist_count} → "
              f"{actual_playlist_total}); veilige bestaande dedupe-cache behouden.")
        active_playlist_count = actual_playlist_total
        cache["__vuurland_active_playlist_count"] = actual_playlist_total
        save_cache(cache)
    elif actual_playlist_total > active_playlist_count:
        playlist_count_changed = True
        # v177: Spotify voegt zonder expliciete positie ACHTERAAN toe.
        # Bewaar een cursor naar het oude einde; niet vanaf offset 0 lezen.
        # Externe invoegingen op andere posities en verwijderingen worden
        # uiteindelijk door de conservatieve volledige controles verwerkt.
        if (playlist_isrc_cache_ready
                and not isinstance(cache.get("__v166_playlist_scan"), dict)
                and time.time() - float(playlist_cache_time or 0) < PLAYLIST_CACHE_SECONDS):
            stage = cache.get("__v177_playlist_delta")
            if not isinstance(stage, dict) or stage.get("playlist_id") != playlist_id:
                cache["__v177_playlist_delta"] = {
                    "playlist_id": playlist_id,
                    "offset": active_playlist_count,
                    "target": actual_playlist_total,
                }
            else:
                stage["target"] = max(int(stage["target"]), actual_playlist_total)
        print(f"📌 Playlist gegroeid ({active_playlist_count} → "
              f"{actual_playlist_total}); geen volledige herscan.")
        active_playlist_count = actual_playlist_total
        cache["__vuurland_active_playlist_count"] = actual_playlist_total
        save_cache(cache)

    # v184: de telling is geen betrouwbare wijzigingsindicator: eigen
    # POSTs, handmatige toevoegingen en verwijderingen kunnen elkaar
    # compenseren. Lees daarom periodiek de echte Spotify-kop, OOK wanneer
    # de count niet veranderd is. Maximaal één pagina per 10 minuten.
    # Bewaar alle oude keys/URI's/ISRCs: nooit een cache- of FIFO-reset.
    head_due = (
        cache.get("__v184_head_playlist_id") != playlist_id
        or time.time() - float(cache.get("__v184_head_checked_at", 0) or 0) >= 600
        or playlist_count_changed
    )
    if head_due and AUTOMATIC_PLAYLIST_INVENTORY_ENABLED:
        head = spotify_request(
            "GET", f"/playlists/{playlist_id}/items",
            params={"limit": 50, "offset": 0},
        )
        for entry in head.get("items", []) or []:
            track = entry.get("item") or {}
            if not isinstance(track, dict):
                continue
            item_uri = track.get("uri")
            if item_uri:
                playlist_uris.add(item_uri)
            isrc = str((track.get("external_ids") or {}).get("isrc", "")).strip().upper()
            if isrc:
                playlist_isrcs.add(isrc)
                if item_uri:
                    spotify_uri_isrc[item_uri] = isrc
            playlist_keys.update(make_playlist_keys(track))
        cache["__playlist_keys"] = sorted(playlist_keys)
        cache["__playlist_uris"] = sorted(playlist_uris)
        cache["__playlist_isrcs"] = sorted(playlist_isrcs)
        cache["__spotify_uri_isrc"] = spotify_uri_isrc
        cache["__v184_head_playlist_id"] = playlist_id
        cache["__v184_head_checked_at"] = int(time.time())
        save_cache(cache)
        print("🛡️ v184: kop van playlist periodiek gecontroleerd (ook zonder countwijziging).")

    # v177: maximaal één extra pagina per ronde; ook bij >50 handmatige
    # toevoegingen. Een volledige scan heeft altijd voorrang. Tijdens een
    # delta mag de cache alleen groeien (conservatieve duplicaatbescherming).
    delta = cache.get("__v177_playlist_delta")
    delta_allowed = (
        isinstance(delta, dict)
        and delta.get("playlist_id") == playlist_id
        and playlist_isrc_cache_ready
        and not isinstance(cache.get("__v166_playlist_scan"), dict)
        and time.time() - float(playlist_cache_time or 0) < PLAYLIST_CACHE_SECONDS
        and cache.get("__v159_rebuild_scanned") == V159_REBUILD_TOKEN
        and cache.get("__v165_existing_playlist_imported") == EXISTING_PLAYLIST_IMPORT_TOKEN
    )
    if delta_allowed and AUTOMATIC_PLAYLIST_INVENTORY_ENABLED:
        delta_offset = int(delta.get("offset", 0))
        delta_target = int(delta.get("target", 0))
        if delta_offset < delta_target:
            try:
                batch = spotify_request(
                    "GET", f"/playlists/{playlist_id}/items",
                    params={"limit": min(50, delta_target - delta_offset),
                            "offset": delta_offset},
                )
            except RuntimeError as error:
                if "Spotify rate-limit actief" in str(error):
                    reset_live_sync_after_rate_limit(live_queue_file, cache)
                raise
            entries = batch.get("items", [])
            if entries:
                for entry in entries:
                    track = entry.get("item") or {}
                    uri = track.get("uri")
                    if uri:
                        playlist_uris.add(uri)
                    isrc = str((track.get("external_ids") or {}).get("isrc", "")).strip().upper()
                    if isrc:
                        playlist_isrcs.add(isrc)
                        if uri:
                            spotify_uri_isrc[uri] = isrc
                    playlist_keys.update(make_playlist_keys(track))
                    title_key = normalize_match(track.get("name", ""))
                    for credit in track.get("artists", []):
                        artist_key = normalize_match(credit.get("name", ""))
                        if artist_key and title_key:
                            playlist_keys.add(f"{artist_key}|||{title_key}")
                delta["offset"] = delta_offset + len(entries)
                cache["__playlist_keys"] = sorted(playlist_keys)
                cache["__playlist_uris"] = sorted(playlist_uris)
                cache["__playlist_isrcs"] = sorted(playlist_isrcs)
                cache["__spotify_uri_isrc"] = spotify_uri_isrc
                print(f"📥 v177: incrementeel {delta['offset']}/{delta_target} playlistposities.")
            else:
                # Bij een verschoven/lege pagina niet blind cursor opschuiven.
                print("⚠️ v177: lege delta-pagina; cursor blijft behouden.")
            if int(delta.get("offset", 0)) >= delta_target:
                cache.pop("__v177_playlist_delta", None)
            save_cache(cache)
        else:
            cache.pop("__v177_playlist_delta", None)
            save_cache(cache)

    # v178: een periodieke refresh mag de actieve FIFO niet pauzeren.
    # Tijdens de allereerste import is er nog geen betrouwbare cache;
    # die scan blijft bewust blokkerend.
    background_refresh = (
        playlist_isrc_cache_ready
        and cache.get("__v159_rebuild_scanned") == V159_REBUILD_TOKEN
        and cache.get("__v165_existing_playlist_imported") == EXISTING_PLAYLIST_IMPORT_TOKEN
    )

    if (
        not playlist_isrc_cache_ready
        or time.time() - playlist_cache_time >= PLAYLIST_CACHE_SECONDS
        or cache.get("__v159_rebuild_scanned") != V159_REBUILD_TOKEN
        or cache.get("__v165_existing_playlist_imported") != EXISTING_PLAYLIST_IMPORT_TOKEN
        or playlist_count_changed
    ) and AUTOMATIC_PLAYLIST_INVENTORY_ENABLED:

        print(
            "📋 Spotify-playlist cache vernieuwen..."
        )

        if active_volume_number <= 1:
            playlist_keys = V323PlaylistKeys()
            playlist_uris = set()
            playlist_isrcs = set()
        else:
            # Gesloten volumes blijven in de globale dedupe-cache.
            # Alleen het actieve volume wordt opnieuw gescand.
            playlist_keys = V323PlaylistKeys(cache.get("__playlist_keys", []))
            playlist_uris = set(cache.get("__playlist_uris", []))
            playlist_isrcs = set(cache.get("__playlist_isrcs", []))

        # v166: één playlistpagina per Spotify-ronde; tussentijdse sets
        # worden NOOIT als definitieve dedupe-cache gepubliceerd.
        # Bij een nieuwe scan of gewijzigde playlist wordt staging gereset.
        stage = cache.get("__v166_playlist_scan")
        if (not isinstance(stage, dict)
                or stage.get("playlist_id") != playlist_id
                or int(stage.get("expected_total", 0) or 0) > actual_playlist_total
                or stage.get("volume_number") != active_volume_number):
            stage = {
                "playlist_id": playlist_id,
                "expected_total": actual_playlist_total,
                "volume_number": active_volume_number,
                "offset": 0,
                "position": 0,
                "keys": sorted(playlist_keys),
                "uris": sorted(playlist_uris),
                "isrcs": sorted(playlist_isrcs),
                "uri_isrc": spotify_uri_isrc,
                "isrc_entries": {},
            }
        playlist_keys = V323PlaylistKeys(stage["keys"])
        playlist_uris = set(stage["uris"])
        playlist_isrcs = set(stage["isrcs"])
        spotify_uri_isrc = dict(stage["uri_isrc"])
        playlist_isrc_entries = dict(stage["isrc_entries"])
        playlist_position = int(stage["position"])
        playlist_offset = int(stage["offset"])

        # MAXIMAAL één pagina (50 nummers) per Spotify-slot.
        scan_pending = False
        while True:

            try:
                playlist_data = spotify_request(
                    "GET",
                    f"/playlists/{playlist_id}/items",
                    params={
                        "limit": 50,
                        "offset": playlist_offset,
                    },
                )

            except RuntimeError as error:
                if "Spotify rate-limit actief" in str(error):
                    reset_live_sync_after_rate_limit(
                        live_queue_file,
                        cache
                    )
                raise

            playlist_batch = playlist_data.get(
                "items",
                []
            )

            for playlist_item in playlist_batch:

                track = playlist_item.get("item")

                if not track:
                    continue

                uri = track.get("uri")

                if uri:
                    playlist_uris.add(uri)

                isrc = str(
                    (track.get("external_ids") or {}).get(
                        "isrc",
                        ""
                    )
                ).strip().upper()

                if uri and isrc:
                    playlist_isrcs.add(isrc)
                    spotify_uri_isrc[uri] = isrc

                    playlist_isrc_entries.setdefault(
                        isrc,
                        []
                    ).append(
                        {
                            "uri": uri,
                            "added_at": (
                                playlist_item.get("added_at")
                                or ""
                            ),
                            "position": playlist_position,
                        }
                    )

                playlist_position += 1

                playlist_title = normalize_match(
                    track.get("name", "")
                )

                for playlist_artist in track.get(
                    "artists",
                    []
                ):

                    artist_name = normalize_match(
                        playlist_artist.get(
                            "name",
                            ""
                        )
                    )

                    if (
                        artist_name
                        and playlist_title
                    ):
                        playlist_keys.add(
                            f"{artist_name}|||"
                            f"{playlist_title}"
                        )

                # Bewaar ook de gecombineerde artiesten-vorm.
                playlist_keys.update(
                    make_playlist_keys(track)
                )

            if playlist_data.get("total") != stage["expected_total"]:
                latest_total = int(playlist_data.get("total") or 0)
                if latest_total >= stage["expected_total"]:
                    print(f"📌 v175: playlist groeide tijdens scan "
                          f"({stage['expected_total']} → {latest_total}); verder vanaf bestaande offset.")
                    stage["expected_total"] = latest_total
                else:
                    # Bij verwijderen kunnen pagina-offsets verschuiven.
                    cache.pop("__v166_playlist_scan", None)
                    save_cache(cache)
                    print("⏸️ v175: playlist verkleind tijdens scan; veilige herstart.")
                    return

            if playlist_data.get("next"):
                if not playlist_batch:
                    raise RuntimeError("v166: lege playlistpagina met volgende pagina; veilig gestopt")
                stage.update({
                    "offset": playlist_offset + len(playlist_batch),
                    "position": playlist_position,
                    "keys": sorted(playlist_keys),
                    "uris": sorted(playlist_uris),
                    "isrcs": sorted(playlist_isrcs),
                    "uri_isrc": spotify_uri_isrc,
                    "isrc_entries": playlist_isrc_entries,
                })
                cache["__v166_playlist_scan"] = stage
                save_cache(cache)
                print(f"📋 v166: {playlist_position}/{stage['expected_total']} Spotify-nummers gecontroleerd; volgende pagina in volgende ronde.")
                if not background_refresh:
                    return
                scan_pending = True
                break
            break

        if not scan_pending:
            # v179: voeg de tracks die de FIFO tijdens deze periodieke
            # scan zelf toevoegde toe aan de afgeronde snapshot.
            # Anders overschrijft de scan die nieuwe dedupe-gegevens.
            playlist_keys.update(stage.get("live_keys", []))
            playlist_uris.update(stage.get("live_uris", []))
            playlist_isrcs.update(stage.get("live_isrcs", []))
            spotify_uri_isrc.update(stage.get("live_uri_isrc", {}))
            # v214: handmatig uit Spotify verwijderde opnames blijven
            # permanent verwerkt. Een complete playlistscan mag de
            # historische dedupe-geheugens nooit kleiner maken.
            # Geen extra Spotify-requests, en alleen na complete scan.
            (playlist_keys, playlist_uris, playlist_isrcs,
             spotify_uri_isrc) = preserve_processed_playlist_history(
                cache, playlist_keys, playlist_uris,
                playlist_isrcs, spotify_uri_isrc)
            cache.pop("__v166_playlist_scan", None)
            cache.pop("__v177_playlist_delta", None)  # volledige scan vervangt delta
            # ---------------------------------
            # VEILIGE ISRC DEDUP
            # ---------------------------------
            #
            # Alleen wanneer Spotify voor verschillende URI's
            # EXACT dezelfde ISRC teruggeeft.
            #
            # Zelfde URI meerdere keren wordt hier bewust niet
            # automatisch aangepakt, omdat verwijderen op URI
            # alle voorkomens van die URI kan raken.
            #
            # Bij meerdere verschillende URI's met dezelfde ISRC
            # houden we de meest recent toegevoegde entry.

            duplicate_uris_to_remove = []

            for isrc, entries in playlist_isrc_entries.items():

                latest_per_uri = {}

                for entry in entries:
                    uri = entry["uri"]

                    previous = latest_per_uri.get(uri)

                    current_key = (
                        entry.get("added_at", ""),
                        entry.get("position", -1),
                    )

                    previous_key = (
                        previous.get("added_at", ""),
                        previous.get("position", -1),
                    ) if previous else None

                    if (
                        previous is None
                        or current_key > previous_key
                    ):
                        latest_per_uri[uri] = entry

                # Eén URI voor deze ISRC = niets te doen.
                if len(latest_per_uri) <= 1:
                    continue

                ordered = sorted(
                    latest_per_uri.values(),
                    key=lambda entry: (
                        entry.get("added_at", ""),
                        entry.get("position", -1),
                    )
                )

                keep = ordered[-1]
                remove = ordered[:-1]

                print(
                    f"🧹 ISRC-duplicaat: {isrc} "
                    f"→ behouden {keep['uri']}"
                )

                for entry in remove:
                    print(
                        f"   mogelijk duplicaat: {entry['uri']}"
                    )
                    duplicate_uris_to_remove.append(
                        entry["uri"]
                    )

            if duplicate_uris_to_remove:
                print(
                    f"🛡️ v84: {len(set(duplicate_uris_to_remove))} "
                    "mogelijke bestaande ISRC-duplicaten gevonden. "
                    "Geen nummers verwijderd."
                )

            # Bewaar de lokaal gekende toevoegingen tijdens de scan.
            active_playlist_count = max(
                playlist_position, int(cache.get("__vuurland_active_playlist_count", 0) or 0)
            )

            cache[
                "__vuurland_active_playlist_count"
            ] = active_playlist_count

            cache[
                "__playlist_keys"
            ] = sorted(playlist_keys)

            cache[
                "__playlist_uris"
            ] = sorted(playlist_uris)

            cache[
                "__playlist_isrcs"
            ] = sorted(playlist_isrcs)

            cache[
                "__spotify_uri_isrc"
            ] = spotify_uri_isrc

            cache[
                "__playlist_isrc_cache_ready"
            ] = True

            cache[
                "__playlist_cache_time"
            ] = int(time.time())
            cache["__v159_rebuild_scanned"] = V159_REBUILD_TOKEN
            cache["__v165_existing_playlist_imported"] = EXISTING_PLAYLIST_IMPORT_TOKEN

            save_cache(cache)

            print(
                f"🛡️ {len(playlist_keys)} bestaande "
                "Spotify-artiest/titel-combinaties "
                "gecontroleerd."
            )

        else:
            # De officiële dedupe-cache blijft leidend tijdens het scannen.
            # Stagegegevens mogen geen onvolledige playlist voorstellen.
            playlist_keys = V323PlaylistKeys(cache.get("__playlist_keys", []))
            playlist_uris = set(cache.get("__playlist_uris", []))
            playlist_isrcs = set(cache.get("__playlist_isrcs", []))
            spotify_uri_isrc = dict(cache.get("__spotify_uri_isrc", {}))
            print("📻 v178: periodieke scan loopt verder naast de FIFO.")

    else:

        print(
            f"💾 Historische playlist-cache behouden (geen volledige Spotify-scan): "
            f"{len(playlist_keys)} bekende nummers."
        )

    # Liked Songs hoeft niet volledig gescand te worden voor playlist-dedupe.
    # Alleen de actuele Vuurland-playlist bepaalt of een track al in de lijst staat.
    # Playlist-only: de like-stap is uitgeschakeld; playlist-dedupe blijft.

    # ---------------------------------
    # Big Sonic Heaven volgt de gewone hoofdplaylistroute; geen review-scan.

    # LIVE QUEUE VERWERKEN
    # ---------------------------------

    duyster_confirmed_links = {}  # v192: Duyster via gewone veilige matcher; geen extra Spotify-calls

    # v221: eerlijke bronrotatie, persistent over herstarts.
    # Binnen iedere bron blijft de bestaande _v116_fifo_seq leidend.
    # Niets aan de fysieke queue of de Spotify-/Duyster-limieten wijzigen.
    processed_item_ids = set()
    max_queue_items_per_round = 35
    source_order = FIFO_SOURCE_ORDER
    print(f"🔀 {len(RADIO_SOURCE_ORDER)} live radiobronnen + Duyster-archief; bronrotatie met FIFO per bron.")
    additions_this_round = 0
    duyster_additions_this_round = 0
    max_additions_per_round = 1  # v66: maximaal één playlisttoevoeging en bijbehorende like

    # v41: één gedeelde cooldown-check voor planning én logging.
    # Een 24-uurs "niet gevonden"-item is NIET zoekklaar, ook wanneer
    # _v34_retry_at ontbreekt. We bewaren queue en cache volledig.
    def _v41_cooldown_until(candidate):
        retry_at = int(candidate.get("_v34_retry_at", 0) or 0)
        key = (f"{normalize_match(candidate.get('artist', ''))}|||"
               f"{normalize_match(candidate.get('title', ''))}")
        if v274.direct_uri(candidate):
            return retry_at
        not_found = cache.get(f"__not_found_v{MATCHING_RULES_VERSION}__" + key)
        if not_found is None:
            return retry_at
        try:
            not_found_until = int(float(not_found)) + NOT_FOUND_COOLDOWN_SECONDS
        except (ValueError, TypeError, OverflowError):
            not_found_until = 0
        return max(retry_at, not_found_until)

    _radio_ready = 0
    _radio_short_cooldown = 0
    _radio_not_found_cooldown = 0
    _queue_now = time.time()
    for _candidate in live_queue:
        if not isinstance(_candidate, dict):
            continue
        if str(_candidate.get("source") or "vuurland").strip() not in RADIO_SOURCE_ORDER:
            continue
        if _v41_cooldown_until(_candidate) > _queue_now:
            key = (f"{normalize_match(_candidate.get('artist', ''))}|||"
                   f"{normalize_match(_candidate.get('title', ''))}")
            if cache.get(f"__not_found_v{MATCHING_RULES_VERSION}__" + key) is not None:
                _radio_not_found_cooldown += 1
            else:
                _radio_short_cooldown += 1
        else:
            _radio_ready += 1
    print(f"📻 Radio-wachtrij: {_radio_ready} zoekklaar, "
          f"{_radio_short_cooldown} wacht op andere zoekstrategie, "
          f"{_radio_not_found_cooldown} in 24-uurs cooldown.")
    _source_counts = {source: 0 for source in source_order}
    for _candidate in live_queue:
        if not isinstance(_candidate, dict):
            continue
        _source = str(_candidate.get("source") or "vuurland").strip()
        if _source in _source_counts and _v41_cooldown_until(_candidate) <= _queue_now:
            _source_counts[_source] += 1
    print("📊 v120 wachtrij per bron: "
          + ", ".join(f"{name}={_source_counts[name]} zoekklaar" for name in source_order)
          + "; eerlijke bronrotatie met FIFO per bron.")

    # v160: alleen na de volledige, actuele playlist-scan herstellen.
    if cache.get("__v159_rebuild_scanned") == V159_REBUILD_TOKEN:
        v160_restore_vuurland_history(cache, live_queue, playlist_keys)
        v167_restore_four_radio_histories(cache, live_queue, playlist_keys)

    # v224: Spotify-kansen zijn onafhankelijk van administratieve queue-afhandeling.
    # Bewaar een aparte cursor voor echte Search/playlisttoevoeging: filters,
    # reeds bekende duplicaten en cooldowns mogen geen andere bron verdringen.
    # De lokale cursor roteert wel tijdens dezelfde ronde, ook bij housekeeping.
    round_last_selected_source = cache.get(
        "__v224_last_spotify_opportunity_source",
        cache.get("__v221_last_selected_source"),
    )

    # v227: EEN bron per echt Spotify-tijdslot. Voorheen kon dezelfde ronde
    # door verschillende stations lopen en bij een later station eindigen.
    # Daardoor was het zichtbare gedrag geen strikte 11-bronnenbeurtrol.
    last_turn_source = cache.get(
        "__v227_last_source_turn",
        cache.get("__v224_last_spotify_opportunity_source",
                  cache.get("__v221_last_selected_source")),
    )
    # v295: owner requested a complete read-only catalog audit of old misses.
    # It consumes one of the existing Spotify slots every ten rounds; no
    # source cursor advancement, playlist writes or queue reorder here.
    _audit = v295.register(cache, live_queue, _v47_key)
    def _v316_audit_allowed(key, row):
        a, t = row.get("artist"), row.get("title")
        source = row.get("source")
        return (isinstance(a, str) and isinstance(t, str)
                and source in FIFO_SOURCE_ORDER and _v47_key(a, t) == key
                and key not in seen and key not in playlist_keys
                and _v194_eligible(a, t) and not v276_non_music(source, a, t) and not global_music_reject_reason(a, t))
    _v316_reopened = v295.reopen_observed(_audit, cache, live_queue, _v47_key, _v316_audit_allowed)
    if _v316_reopened:
        print(f"♻️ v316: {_v316_reopened} oude missers opnieuw voor audit ingepland.")
    _audit_next = v295.choose(_audit, allowed=_v316_audit_allowed)
    save_cache(cache)
    if _audit_next:
        _audit_key, _audit_row = _audit_next
        if radio_matches_playlist(_audit_row["artist"], _audit_row["title"], playlist_keys):
            _audit_row["status"] = "already_present"
            save_cache(cache)
            return
        _audit_state = dict(_audit_row.get("state", {}))
        _v322_audit_http_before = SPOTIFY_SEARCH_HTTP_USED
        try:
            _audit_uri = v295.lookup(_audit_row, _audit_state, find_spotify_track)
        except (RuntimeError, NameError) as _audit_error:
            # A transport/rate/scope error is NOT evidence that a song is absent.
            print(f"📊 v322-search audit error {(SPOTIFY_SEARCH_HTTP_USED - _v322_audit_http_before)}")
            print(f"⚠️ v295 cataloguscontrole uitgesteld: {_audit_error}")
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_cache(cache)
            return
        print(f"📊 v322-search audit {'matched' if _audit_uri else ('empty' if _audit_state.get('reason') in ('no_results', 'geen_resultaten') else 'unresolved')} {(SPOTIFY_SEARCH_HTTP_USED - _v322_audit_http_before)}")
        v264.learn_query_outcome(cache, _audit_state, bool(_audit_uri),
                                 SPOTIFY_SEARCH_HTTP_USED - _v322_audit_http_before)
        v295.finish(_audit_row, _audit_uri, _audit_state)
        if _audit_uri:
            # One locally validated audit result may rejoin its original
            # station FIFO now. No direct URI addition or extra API request.
            v203_release_matcher_upgrade(
                cache, live_queue, seen, active_sources=RADIO_SOURCE_ORDER,
                make_key=_v47_key, in_playlist=v323_readonly_matcher(),
                eligible=_v194_eligible, verified_key=_audit_key)
        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
        save_cache(cache)
        print(f"🔎 v295 audit: {_audit_row['artist']} — {_audit_row['title']}: {_audit_row['status']}; {v295.counts(_audit)}")
        return
    turn_source, ready_count = next_source_turn(
        live_queue, source_order, last_turn_source,
        lambda candidate: time.time() >= _v41_cooldown_until(candidate),
    )
    if turn_source is None:
        print("⏳ v227: geen van de 11 bronnen heeft nu zoekklare nummers; "
              "wachtrij blijft bewaard.")
        return
    # Reserveer deze bron direct, ook als zijn oudste 35 nummers later
    # al bekend, afgekeurd of geparkeerd blijken. De volgende ronde is
    # voor de daaropvolgende bron; een missende match steelt geen beurt.
    cache["__v227_last_source_turn"] = turn_source
    save_cache(cache)
    print(f"🎟️ v227 bronbeurt: {turn_source} ({ready_count} zoekklare nummers); "
          f"vorige bron: {last_turn_source or 'geen'}.")

    exhausted_sources = set()
    add_attempted = False
    source_housekeeping = 0
    for _queue_slot in range(max_queue_items_per_round):
        if not live_queue or additions_this_round >= max_additions_per_round:
            break

        selected_index = None
        selected_source = None
        waiting_for_retry = False
        now = time.time()

        # v221: de strikte v227-beurt heeft de bron al geselecteerd.
        # Sorteer alleen die bron in dezelfde FIFO/retry-volgorde; de
        # cooldown-, identiteit- en budgetcontroles hieronder blijven intact.
        candidates = fair_source_candidates(
            live_queue, source_order, round_last_selected_source, only_source=turn_source,
        )
        for index, candidate in candidates:
            if source_housekeeping >= HOUSEKEEPING_PER_SOURCE and may_advance(searches_used, SPOTIFY_SEARCH_HTTP_USED, add_attempted):
                break
            if str(candidate.get("source") or "vuurland").strip() != turn_source:
                continue
            if id(candidate) in processed_item_ids:
                continue
            if now < _v41_cooldown_until(candidate):
                waiting_for_retry = True
                continue
            candidate_key = (f"{normalize_match(candidate.get('artist', ''))}|||"
                             f"{normalize_match(candidate.get('title', ''))}")
            if searches_used >= MAX_SEARCHES_PER_RUN:
                known_in_playlist = candidate_key in playlist_keys
                known_match = (f"__match_v{MATCHING_RULES_VERSION}__" + candidate_key) in cache
                if not (known_in_playlist or known_match or candidate_key in seen):
                    continue
            selected_index = index
            selected_source = str(candidate.get("source") or "vuurland").strip()
            break

        if selected_index is None:
            if not may_advance(searches_used, SPOTIFY_SEARCH_HTTP_USED, add_attempted):
                break
            exhausted_sources.add(turn_source)
            next_turn, next_count = next_source_turn(
                live_queue, source_order, turn_source,
                lambda candidate: id(candidate) not in processed_item_ids and now >= _v41_cooldown_until(candidate),
                exhausted=exhausted_sources,
            )
            if next_turn is None:
                break
            print(f"⏩ v311: {turn_source} zonder Spotify-kans; door naar {next_turn}.")
            turn_source, ready_count = next_turn, next_count
            source_housekeeping = 0
            cache["__v227_last_source_turn"] = turn_source
            save_cache(cache)
            print(f"🎟️ v227 bronbeurt: {turn_source} ({ready_count} zoekklare nummers).")
            continue

        source_housekeeping += 1

        # Lokale rotatie voor opruimwerk; de persistente Spotify-kanscursor
        # verandert uitsluitend bij een echte Search of een toevoeging.
        round_last_selected_source = selected_source
        cache["__v221_last_selected_source"] = selected_source
        save_cache(cache)

        # De bestaande verwerking verwacht zijn gekozen item op positie nul.
        if selected_index != 0:
            selected_item = live_queue.pop(selected_index)
            live_queue.insert(0, selected_item)

        print(f"🔢 v221 bronrotatie: FIFO-volgnummer "
              f"{live_queue[0].get('_v116_fifo_seq')} geselecteerd "
              f"(bron: {selected_source}).")
        processed_item_ids.add(id(live_queue[0]))

        # Nooit ISRC-metadata van het vorige queue-item hergebruiken.
        LAST_SPOTIFY_MATCH_ISRC = None

        item = live_queue[0]

        # v34: herstartbestendige wachttijd tussen zoekstrategieën.
        # De queue blijft persistent in vuurland_live_queue.json.
        retry_at = int(item.get("_v34_retry_at", 0) or 0)
        if (retry_at and time.time() < retry_at
                and not (item.get('source') == 'duyster' and
                         f"{normalize_match(item.get('artist', ''))}|||{normalize_match(item.get('title', ''))}"
                         in duyster_confirmed_links)):
            live_queue.append(live_queue.pop(0))
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            print("⏳ Alternatieve Spotify-zoekpoging wacht tot later.")
            continue

        if v274.direct_uri(item):
            artist, title = item["artist"], item["title"]
        else:
            artist = v110_correct_radio_artist(item["artist"], item.get("source", ""))
            if artist != item["artist"]:
                print(f"🛠️ RadioBox-artiest gecorrigeerd: {item['artist']} → {artist}")
                item["artist"] = artist
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            title = item["title"]

            # Reject even previously queued station jingles before any cache
            # reuse, archive linkage or Spotify request.
            if v276_non_music(item.get("source"), artist, title):
                print(f"⏭️ Stationjingle geblokkeerd: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            # v252: also guard items restored by older retry/cache logic.
            if (skip_unavailable_radio_x_recording(item.get("source"), artist, title)
                    or skip_unavailable_dkfm_edge_recording(item.get("source"), artist, title)):
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                print(f"⏭️ v253 {item.get('source')}: definitief overgeslagen (niet op Spotify): {artist} — {title}")
                continue

            # Tweede Dark Edge-controle direct vóór mogelijke Spotify-actie,
            # ook voor herstelde/in het verleden opgeslagen queue-items.
            if item.get("source") == "dark_edge" and not dark_edge_track_allowed(artist, title):
                print(f"⛔ Dark Edge-filter: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            # Slotfilter, ook voor items die eerder in de wachtrij stonden.
            if item.get("source") == "indie_select" and indie_select_blocks_german(artist, title):
                print(f"⛔ Indie Select Duitstalig: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            # Bronoverstijgend: bekende ongewenste acts nooit aan Spotify doorgeven.
            rejection = (None if item.get("source") == "dark_edge" else
                         global_music_reject_reason(artist, title))
            if rejection:
                print(f"⛔ Muziekvoorkeur: {artist} — {title} ({rejection})")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            # v131: extra veiligheidscontrole vóór iedere Spotify-zoekactie/toevoeging.
            if item.get("source") != "dark_edge" and v131_block_nonlatin_east_asian(artist, title):
                print(f"⏭️ v131: Japanse/Chinese/Koreaanse tekens overgeslagen: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue


            # v119: titelcheck vóór elke Spotify Search, onafhankelijk van artiestenland.
            if item.get("source") != "dark_edge" and v140_is_unwanted_language_title(title, artist):
                print(f"⛔ v148 ongewenste taal geblokkeerd: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            language_decision = ("allow" if item.get("source") == "dark_edge" else
                                 v106_language_decision(artist, title))
            if language_decision == "review":
                # v107: onbekende taal registreren, maar sync niet stilleggen.
                # Alleen expliciet bevestigde Duitse zang wordt geblokkeerd.
                print(f"📝 Taal nog niet beoordeeld (sync gaat door): {artist} — {title}")
            if language_decision == "block":
                print(f"⏭️ Duitstalige zang geblokkeerd: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            # v119: artiestenland speelt GEEN rol meer. Geen MusicBrainz-calls,
            # geen land-cooldown en geen Duitse-artiestenblokkering.
            # Bevestigde Duitse zang blijft wel geblokkeerd.

            if item.get("source") != "dark_edge" and is_confirmed_german_vocal(artist, title):
                print(f"⏭️ Bevestigde Duitse zang overgeslagen: {artist} — {title}")
                live_queue.pop(0)
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                continue

            # Bronregel extra beveiliging.
            if (
                artist.strip().lower() == "oud"
                and title.strip().lower()
                == "vrt studio brussel vuurland"
            ):

                print(
                    f"⏭️ Bronregel verwijderd: "
                    f"{artist} - {title}"
                )

                live_queue.pop(0)

                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

                save_cache(cache)
                continue

            # Door Mylan gecontroleerd: deze tracks zijn niet
            # beschikbaar op Spotify.
            #
            # Geen Search gebruiken en geen vervangende opname raden.
            permanent_skip_tracks = {
                (
                    "1 giant leap",
                    "the way you dream",
                ),
                (
                    "vision thing",
                    "barcode",
                ),
                (
                    "elliot easton",
                    "walk on walden",
                ),
                (
                    "tracy chapman",
                    "three little birds live",
                ),
                (
                    "alison krauss & union station",
                    "lie awake",
                ),
                (
                    "golden smog",
                    "love & mercy live on vin scelsa's idiot's delight 4/14/96",
                ),
                # Door gebruiker als niet beschikbaar op Spotify bevestigd.
                ("michael penn", "no myth (acoustic)"),
                ("ray lamontagne", "achin all the time"),
                ("jerry douglas", "the hymn of ordinary motion"),
                ("suzanne vega", "cassidy"),
            }

            normalized_skip_key = (
                normalize_match(artist),
                normalize_match(title),
            )

            if normalized_skip_key in permanent_skip_tracks:
                print(
                    f"⏭️ Bewust overgeslagen "
                    f"(niet op Spotify): "
                    f"{artist} - {title}"
                )

                live_queue.pop(0)

                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

                save_cache(cache)
                continue

            # Expliciet overslaan:
            # RadioBox levert deze klassieke titel afgekapt/ambigu aan.
            # Niet zoeken, om geen willekeurige uitvoering toe te voegen.
            if (
                normalize_match(artist) == "edvard grieg"
                and normalize_match(title).startswith(
                    "morning mood allegretto pas"
                )
            ):
                print(
                    f"⏭️ Bewust overgeslagen: {artist} - {title}"
                )

                live_queue.pop(0)

                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

                save_cache(cache)
                continue

        cache_key = (
            f"{normalize_match(artist)}|||"
            f"{normalize_match(title)}"
        )

        # Positieve Search-resultaten zijn matcher-versiegebonden.
        # Zo kan een oude foutieve live/mix-URI nooit opnieuw gebruikt
        # worden nadat de matcherregels verbeterd zijn.
        match_cache_key = (
            f"__match_v{MATCHING_RULES_VERSION}__" + cache_key
        )

        # v251: do not use a cached URI previously matched for a named mix
        # or the mislabeled "Play". Revalidate once against the ordinary
        # recording, then keep the newly confirmed match for future rounds.
        if owner_approved_album_version(artist, title) != title:
            migrated = cache.get("__v251_cure_version_migrated")
            if not isinstance(migrated, list):
                migrated = []
            if cache_key not in migrated:
                cache.pop(match_cache_key, None)
                migrated.append(cache_key)
                cache["__v251_cure_version_migrated"] = migrated
                save_cache(cache)

        # Bescherm tegen een oude foutieve vaste match: dit is The Cure,
        # niet de uitvoering van Death Cab for Cutie.
        if (
            normalize_match(artist) == "death cab for cutie"
            and normalize_match(title) == "love song"
            and cache.get(match_cache_key) == "spotify:track:49edirvFZwWjxAMZJRg1hN"
        ):
            cache.pop(match_cache_key, None)
            save_cache(cache)

        # ---------------------------------
        # AL IN PLAYLIST?
        # ---------------------------------

        # Voor bekende RadioBox/catalogus-afwijkingen vertrouwen
        # we niet op alleen artiest+titel uit de playlist-cache.
        # Eerst moet find_spotify_track() de exact gewenste URI
        # bepalen; daarna doet de harde URI-duplicatecheck zijn werk.
        force_exact_uri_check = (
            normalize_match(artist),
            normalize_match(title)
        ) in {
            (
                "death cab for cutie",
                "love song",
            ),
            (
                "delvis",
                "money",
            ),
            (
                "mount kimbie feat king krule",
                "empty and silent",
            ),
            (
                "ry x feat hermanos gutierrez",
                "you",
            ),
            (
                "gabriel rios feat devendra banhart",
                "la torre",
            ),
            (
                "zita swoon",
                "thinking about you all the time",
            ),
            (
                "delvis",
                "walk alone track",
            ),
            (
                "leon bridges feat lydia kitto",
                "all day, all night",
            ),
            (
                "bon iver",
                "pdlif (please don't live in fear)",
            ),
            (
                "nick cave & the bad sees",
                "skeleton tree",
            ),
            (
                "ben kweller feat mj lenderman",
                "oh dorian",
            ),
            (
                "the japanese house",
                ":) (smiley face)",
            ),
            (
                "the flaming lips",
                "do you realise",
            ),
            (
                "taylor swift feat bon iver",
                "exile",
            ),
            (
                "francis and the lights feat bon iver & kanye west",
                "friends",
            ),
            (
                "lana del rey",
                "young & beautiful",
            ),
            (
                "jose gonzalez",
                "crosses (bibio remix)",
            ),
            (
                "taylor swift feat the national",
                "coney island",
            ),
            (
                "angélique kidjo",
                "salala (w/ peter gabriel)",
            ),
            (
                "david bowie",
                "changes",
            ),
            (
                "charlie hunter quartet",
                "more than this (w/ norah jones)",
            ),
            (
                "keola & kapono beamer",
                "kalipono slack key",
            ),
            (
                "the pretenders",
                "back on the chain gang",
            ),
            (
                "pretenders",
                "back on the chain gang",
            ),
        }

        # Een exacte historische artiest/titel-key blijft altijd uitgesloten,
        # zelfs voor de uitzonderingen die normaal een precieze URI-match vragen.
        # Zo komt een bewust verwijderd, eerder gekend nummer niet terug.
        if (not v274.direct_uri(item) and (
            cache_key in playlist_keys
            or (
                not force_exact_uri_check
                and radio_matches_playlist(
                    artist,
                    title,
                    playlist_keys
                )
            )
        )):

            print(
                f"⏭️ Al in Spotify: "
                f"{artist} - {title}"
            )

            live_queue.pop(0)
            seen.add(cache_key)
            v83_clear_resolved_failures(cache, artist, title)

            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

            save_seen(seen)
            save_cache(cache)

            print(
                f"📋 {len(live_queue)} nummers "
                "blijven in live queue."
            )

            continue

        # ---------------------------------
        # EERDER NIET GEVONDEN
        #
        # Voorkomt dat hetzelfde nummer bij
        # iedere controle opnieuw Search gebruikt.
        # ---------------------------------

        # Een "niet gevonden"-resultaat is afhankelijk van de
        # huidige Spotify-matchingregels.
        #
        # Als de matcher later verbeterd wordt, mag een oude
        # mislukte zoekpoging de nieuwe matcher niet blokkeren.
        not_found_key = (
            f"__not_found_v{MATCHING_RULES_VERSION}__"
            + cache_key
        )

        linked_duyster_match = (
            duyster_confirmed_links.get(cache_key)
            if item.get('source') == 'duyster' else None
        )
        not_found_time = cache.get(
            not_found_key
        )

        if (
            linked_duyster_match is None
            and not v274.direct_uri(item)
            and not_found_time is not None
            and time.time() - not_found_time
            < NOT_FOUND_COOLDOWN_SECONDS
        ):

            # Het nummer blijft behouden, maar gaat achteraan
            # de queue zodat andere nummers eerst verwerkt worden.
            failed_item = live_queue.pop(0)
            live_queue.append(failed_item)

            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

            save_cache(cache)

            print(
                f"🔄 Tijdelijk overgeslagen en achteraan "
                f"de queue geplaatst: {artist} - {title}"
            )

            print(
                f"📋 {len(live_queue)} nummers "
                "blijven in live queue."
            )

            continue

        # Radiomissers na vijf echte, mislukte zoekacties niet meer zoeken.
        # Geen blokkering van bestaande positieve Spotify-matches.
        radio_source = item.get('source', 'duyster')
        if (radio_source in RADIO_SOURCE_ORDER
                and match_cache_key not in cache
                and v51_radio_failed_count(cache, artist, title) >= RADIO_FAILED_SEARCH_LIMIT):
            v51_radio_park(cache, artist, title, radio_source,
                           v51_radio_failed_count(cache, artist, title))
            live_queue.pop(0)
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_cache(cache)
            print(f'🗃️ Radio: na vijf mislukte Spotify-zoekacties geparkeerd: {artist} - {title}')
            continue

        # v101: harde uitsluiting vóór cache, archiefkoppeling en Spotify Search.
        # Ook oudere positieve cachevermeldingen mogen dit niet omzeilen.
        if not v274.direct_uri(item) and v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS:
            print(f"⏭️ v101: expliciet uitgesloten: {artist} - {title}")
            live_queue.pop(0)
            seen.add(cache_key)
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_seen(seen)
            save_cache(cache)
            continue

        # ---------------------------------
        # CACHE SEARCH RESULT
        # ---------------------------------

        if v274.direct_uri(item):
            uri = v274.direct_uri(item)
            if item.get("_v274_isrc"):
                spotify_uri_isrc[uri] = item["_v274_isrc"]
            print(f"📀 Persoonlijke playlist (geen Search): {artist} — {title}")
        elif linked_duyster_match:
            uri, known_isrc = linked_duyster_match
            # Local metadata is never a previous Search result.
            spotify_uri_isrc[uri] = known_isrc
            print(f'🔗 Duyster-archiefkoppeling (geen Search): {artist} - {title}')

        elif match_cache_key in cache:

            uri = cache[match_cache_key]

            print(
                f"💾 Spotify-cache gebruikt: "
                f"{artist} - {title}"
            )

        else:

            if searches_used >= MAX_SEARCHES_PER_RUN:

                print(
                    "⏸️ Spotify Search-limiet "
                    "voor deze ronde bereikt."
                )

                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

                save_cache(cache)
                continue

            print(
                f"🔎 Spotify zoeken: "
                f"{artist} - {title}"
            )
            # v224: reken deze echte zoekpoging aan de bron toe, ook wanneer
            # Spotify een fout geeft of de match later wordt afgewezen.
            cache["__v224_last_spotify_opportunity_source"] = selected_source
            save_cache(cache)
            print(f"🎯 v224 Spotify-zoekbeurt: {selected_source}")

            _v322_cohort = "retry" if v270.historical_miss(item, cache, _v47_key) else "fresh"
            _v322_http_before = SPOTIFY_SEARCH_HTTP_USED
            try:

                matcher_state = item.setdefault("_v264_matcher", {})
                uri = find_spotify_track(
                    artist,
                    title,
                    search_variant=int(item.get("_v34_search_variant", 0) or 0),
                    matcher_state=matcher_state,
                )

            except NameError as error:
                print(f"📊 v322-search {_v322_cohort} error {(SPOTIFY_SEARCH_HTTP_USED - _v322_http_before)}")
                # A matcher scope/name bug must not mark a track as missing.
                # Preserve the queue item and defer this search, not Spotify writes.
                import traceback
                traceback.print_exc()
                searches_used += 1
                item["_v34_retry_at"] = int(time.time()) + 21600
                item.pop("_v264_matcher", None)
                live_queue.append(live_queue.pop(0))
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                cache = load_cache()
                save_cache(cache)
                print(f"⚠️ Matcher-programmeerfout: {artist} — {title}; 6 uur uitgesteld: {error}")
                continue

            except RuntimeError as error:
                print(f"📊 v322-search {_v322_cohort} error {(SPOTIFY_SEARCH_HTTP_USED - _v322_http_before)}")
                if v255_search_server_failure(error):
                    # v255: keep track and version identity. No false "miss",
                    # no global Spotify 5xx timer, and no immediate retry.
                    searches_used += 1
                    item["_v34_retry_at"] = int(time.time()) + 3600
                    live_queue.append(live_queue.pop(0))
                    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                    cache = load_cache()
                    save_cache(cache)
                    print(f"⚠️ Spotify Search 5xx: {artist} — {title} veilig uitgesteld; andere bronnen gaan door.")
                    continue
                print(f"⏸️ Spotify pauzeert: {error}")
                reset_live_sync_after_rate_limit(live_queue_file, cache)
                raise

            print(f"📊 v322-search {_v322_cohort} {'matched' if uri is not None else ('empty' if matcher_state.get('reason') in ('no_results', 'geen_resultaten') else 'unresolved')} {(SPOTIFY_SEARCH_HTTP_USED - _v322_http_before)}")
            searches_used += 1
            v264.learn_query_outcome(cache, matcher_state, uri is not None,
                                     SPOTIFY_SEARCH_HTTP_USED - _v322_http_before)
            v264.metrics(cache, item.get("source", "duyster"),
                         int(item.get("_v34_search_variant", 0) or 0),
                         uri is not None, matcher_state.get("reason", "no_safe_match"),
                         matcher_state.get("request_kind", "unknown"))
            v268.record(cache, item.get("source", "duyster"), artist, title, matcher_state, uri is not None, int(item.get("_v34_search_variant", 0) or 0))
            v269.capture(cache, artist, title, matcher_state, uri is not None, int(item.get("_v34_search_variant", 0) or 0), item.get("source", "duyster"))
            v273_category = v273.record(cache, artist, title, matcher_state, uri is not None, int(item.get("_v34_search_variant", 0) or 0), item.get("source", "duyster"))
            print("🧭 V273 diagnose:", v273_category)
            matcher_state.pop("replay_items", None)
            print("📊 V268 matcher metrics:", json.dumps(v268.report(cache), ensure_ascii=False))
            if uri is not None:
                selected_track = matcher_state.pop("selected", None)
                # Owner-approved alternate recording is not proof of identity.
                if matcher_state.get("reason") != "v317_owner_normal_title_fallback":
                    v264.learn_id(cache, artist, title, selected_track)
                    v265.learn_recording(cache, artist, title, selected_track, matcher_state.get("reason"))
                    v273.learn(cache, artist, title, selected_track, matcher_state.get("reason"))
                item.pop("_v264_matcher", None)
                print("📊 V264 matcher metrics:", json.dumps(v264.report(cache), ensure_ascii=False))

            if uri is not None:

                cache[match_cache_key] = uri
                v270.clear_miss(cache, _v47_key(artist, title))
                if LAST_SPOTIFY_MATCH_METADATA:
                    v263.learn_artist(cache, artist, title, *LAST_SPOTIFY_MATCH_METADATA)
                    v80_record_confirmed(cache, artist, title,
                                         LAST_SPOTIFY_MATCH_METADATA[0],
                                         LAST_SPOTIFY_MATCH_METADATA[1], uri)
                    v82_remember_catalog(cache, artist, title, uri, LAST_SPOTIFY_MATCH_METADATA)
                v83_clear_resolved_failures(cache, artist, title)
                cache.get('__v51_radio_failed_cycles', {}).pop(_v47_key(artist,title),None)
                cache.get('__v51_radio_unmatched', {}).pop(_v47_key(artist,title),None)
                cache.get('__v51_radio_failed_searches', {}).pop(_v47_key(artist,title),None)

                # Een eerdere mislukte zoekpoging is niet meer relevant.
                cache.pop(not_found_key, None)

                save_cache(cache)

        # ---------------------------------
        # NIET GEVONDEN
        # ---------------------------------

        if uri is None:

            failed_source = item.get('source', 'duyster')
            v270.mark_miss(item, cache, _v47_key)
            if failed_source in RADIO_SOURCE_ORDER:
                key = v51_radio_failure_key(artist, title)
                counts = cache.setdefault('__v51_radio_failed_searches', {})
                count = int(counts.get(key, 0) or 0) + 1
                counts[key] = count
                # v258: preserve a promising same-artist/base-title candidate
                # for later matcher review. A clearly unrelated result must
                # repeat in a *second* existing Search before early parking.
                triage_kind, triage_candidates = LAST_SPOTIFY_TRIAGE
                previous_triage = cache.get("__v258_matcher_triage", {}).get(key, {})
                v258_should_park = v258_early_park(
                    isinstance(previous_triage, dict)
                    and previous_triage.get("kind") == "weak"
                    and int(previous_triage.get("variant", -1)) < int(item.get("_v34_search_variant", 0) or 0),
                    triage_kind, item.get("_v34_search_variant", 0))
                v258_record_miss(
                    cache, key, failed_source, artist, title,
                    triage_kind, triage_candidates, item.get("_v34_search_variant", 0))
                if v258_should_park and int(item.get("_v34_search_variant", 0) or 0) >= 2:
                    v51_radio_park(cache, artist, title, failed_source, count)
                    # Keep clear diagnostic evidence even after parking.
                    cache.setdefault("__v51_radio_unmatched", {}).setdefault(key, {})[
                        "v258_reason"] = "two_low_relevance_searches"
                    live_queue.pop(0)
                    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                    save_cache(cache)
                    print(f"🗃️ v292 weinig relevante resultaten na de laatste zoekstrategie; "
                          f"geparkeerd: {artist} - {title}. Bronbeurt blijft eerlijk.")
                    continue
                if triage_kind == "promising":
                    print(f"🧩 v258: veelbelovende kandidaat afgewezen; "
                          f"controleer bestaande matcherbeveiliging voor {artist} - {title}.")
                if count >= RADIO_FAILED_SEARCH_LIMIT:
                    v51_radio_park(cache, artist, title, failed_source, count)
                    live_queue.pop(0)
                    atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                    save_cache(cache)
                    print(f'🗃️ Radio: {artist} - {title} na {count} mislukte zoekacties geparkeerd.')
                    print(f'🔎 Spotify Search gebruikt: {searches_used}/{MAX_SEARCHES_PER_RUN}')
                    continue

            print(
                f"⚠️ Geen betrouwbare Spotify-match gevonden: "
                f"{artist} - {title}"
            )
            _miss_reasons = sorted({str(r.get("reason", "")) for r in matcher_state.get("rejections", []) if isinstance(r, dict) and r.get("reason")})
            print("🔎 Matcherdiagnose:", matcher_state.get("reason", "onbekend"), "; kandidaatfilters:", ", ".join(_miss_reasons) or "geen geregistreerde afwijzingen")
            print(f"🔎 Zoekstrategie {int(item.get('_v34_search_variant', 0) or 0) + 1}/3; "
                  f"triage: {LAST_SPOTIFY_TRIAGE[0]}.")

            print(
                "ℹ️ Dit betekent niet dat het nummer niet op Spotify "
                "bestaat; alleen dat de huidige zoekactie geen "
                "veilige match opleverde."
            )

            # v34: na een mislukte zoekopdracht twee andere strategieën
            # proberen op afzonderlijke sync-rondes, nooit in dezelfde ronde.
            attempt = int(item.get("_v34_search_variant", 0) or 0)
            if attempt < 2:
                item["_v34_search_variant"] = attempt + 1
                retry_delay = (3600, 21600)[attempt] if failed_source in RADIO_SOURCE_ORDER else 600
                item["_v34_retry_at"] = int(time.time()) + retry_delay
                live_queue.append(live_queue.pop(0))
                atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
                save_cache(cache)
                print(f"🔁 Geen match; zoekstrategie {attempt + 1}/2 "
                      f"wordt over minimaal {retry_delay // 60} minuten geprobeerd.")
                print(f"🔎 Spotify Search gebruikt: "
                      f"{searches_used}/{MAX_SEARCHES_PER_RUN}")
                continue

            # Pas na alle veilige zoekstrategieën: 24-uurs cooldown.
            cache[not_found_key] = int(time.time())
            failed_source = item.get("source", "duyster")
            v47_remember_failed(cache, artist, title, failed_source)
            if failed_source == "duyster":
                print("🗃️ Duyster: na 3 zoekstrategieën niet gevonden; uit de "
                      "automatische shuffle verwijderd (registratie bewaard).")
            else:
                if _v47_key(artist,title) in cache.get('__v51_radio_unmatched', {}):
                    print('🗃️ Radio: twee volledige zoekreeksen zonder match; '
                          'geparkeerd tot de volgende matcherverbetering.')
                else:
                    print('🗂️ Radio: na 24 uur één laatste volledige zoekreeks.')

            # Uit de huidige queue-positie verwijderen.
            #
            # Het nummer wordt NIET vergeten: de __not_found__
            # cooldown-cache zorgt ervoor dat het later opnieuw
            # geprobeerd kan worden.
            live_queue.pop(0)

            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

            save_cache(cache)

            print(
                f"📋 {len(live_queue)} nummers "
                "blijven in live queue."
            )

            if _v47_key(artist,title) in cache.get('__v51_radio_unmatched', {}) or failed_source == 'duyster':
                print('🕒 Geparkeerd: niet opnieuw zoeken zonder matcherupdate.')
            else:
                print('🕒 Pas na 24 uur opnieuw zoeken.')

            print(
                f"🔎 Spotify Search gebruikt: "
                f"{searches_used}/{MAX_SEARCHES_PER_RUN}"
            )

            continue

        # Mobiele uitsluiting: ook bij bekende cachematches op Spotify-ID blokkeren.
        if not v274.direct_uri(item) and str(uri).split(":")[-1].split("/")[-1] in V155_EXCLUDED_SPOTIFY_IDS:
            print(f"⏭️ v155: expliciet uitgesloten Spotify-ID: {artist} — {title}")
            live_queue.pop(0)
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_cache(cache)
            continue

        # v102: voorkom toevoegen via Spotify-cache of een cataloguslocator.
        if not v274.direct_uri(item) and is_blocked_german_spotify_uri(uri):
            print(f"⏭️ v102: Duitstalige Spotify-opname geblokkeerd: {artist} — {title}")
            live_queue.pop(0)
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_cache(cache)
            continue

        # ---------------------------------
        # HARDE ISRC DUPLICATECHECK
        # ---------------------------------
        #
        # Een Spotify-opname kan op meerdere releases onder een
        # andere URI voorkomen. De ISRC identificeert de opname.
        #
        # Geen fuzzy titelvergelijking en geen extra Spotify-GET.

        candidate_isrc = (
            LAST_SPOTIFY_MATCH_ISRC
            or spotify_uri_isrc.get(uri)
        )

        # Search-resultaten hebben hun ISRC al.
        # Bekende/cached URI's soms niet.
        #
        # Alleen in dat laatste geval doen we exact één kleine
        # GET voor deze kandidaat. Geen volledige playlistscan.
        if not candidate_isrc:
            candidate_isrc = get_track_isrc_from_uri(uri)

        if candidate_isrc:
            candidate_isrc = str(
                candidate_isrc
            ).strip().upper()

            spotify_uri_isrc[uri] = candidate_isrc

            cache[
                "__spotify_uri_isrc"
            ] = spotify_uri_isrc

        if (
            candidate_isrc
            and candidate_isrc in playlist_isrcs
        ):
            print(
                f"⏭️ Zelfde Spotify-opname staat al in "
                f"de playlist (ISRC {candidate_isrc}): "
                f"{artist} - {title}"
            )

            live_queue.pop(0)
            seen.add(cache_key)
            v83_clear_resolved_failures(cache, artist, title)

            save_seen(seen)
            save_cache(cache)

            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

            continue

        # ---------------------------------
        # HARDE URI DUPLICATECHECK
        # ---------------------------------
        #
        # Ook als de oudere playlist-cache dit nummer
        # niet herkende, mag een bestaande Spotify-URI
        # nooit opnieuw worden toegevoegd.
        if uri in playlist_uris:

            print(
                f"⏭️ Spotify-track staat al in de playlist: "
                f"{artist} - {title}"
            )

            live_queue.pop(0)
            seen.add(cache_key)
            v83_clear_resolved_failures(cache, artist, title)

            save_seen(seen)
            save_cache(cache)

            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

            continue

        # ---------------------------------
        # TOEVOEGEN AAN SPOTIFY
        # ---------------------------------

        # Alleen in de laatste 10 plaatsen doen we een exacte Spotify-count.
        # Daardoor zijn er maximaal 10 extra GET-calls per volledig volume.
        if active_playlist_count >= VOLUME_LIMIT - VOLUME_EXACT_COUNT_GUARD:
            active_playlist_count = _get_playlist_total(playlist_id)
            cache["__vuurland_active_playlist_count"] = active_playlist_count
            save_cache(cache)

            if active_playlist_count >= VOLUME_LIMIT:
                (
                    playlist_id,
                    active_volume_number,
                    active_playlist_count,
                ) = get_active_volume_playlist(cache)

        # Ook een veilige toevoeging uit de bestaande match-cache is een
        # echte Spotify-kans. Geen extra Search en geen wijziging aan FIFO.
        cache["__v224_last_spotify_opportunity_source"] = selected_source
        save_cache(cache)
        print(f"🎯 v224 Spotify-toevoegbeurt: {selected_source}")
        add_attempted = True
        try:
            was_added = add_tracks(
                playlist_id,
                [uri]
            )
        except RuntimeError as error:
            # Only ambiguous POST 5xx is recoverable here. Never retry the
            # non-idempotent POST, but do not freeze unrelated radio sources.
            if not (str(error).startswith("Spotify playlist POST HTTP ")
                    and "status van toevoeging onzeker" in str(error)):
                raise
            item["_v34_retry_at"] = int(time.time()) + 3600
            live_queue.append(live_queue.pop(0))
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            cache = load_cache()
            save_cache(cache)
            print(f"⚠️ Spotify POST 5xx: {artist} - {title} veilig uitgesteld; andere bronnen gaan door.")
            continue
        if was_added is None:
            # Ambiguous Spotify POST is unresolved: keep the item, do not mark
            # it as seen, and allow other radio sources to keep adding tracks.
            item["_v34_retry_at"] = int(time.time()) + 3600
            live_queue.append(live_queue.pop(0))
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            cache = load_cache()
            save_cache(cache)
            print(f"⏸️ 502-controle uitgesteld: {artist} - {title}; andere nummers gaan door.")
            continue
        if was_added is False:
            # Already added during the earlier HTTP 502: do not count it as a
            # new addition or emit a misleading "Toegevoegd" line.
            active_playlist_count = _get_playlist_total(playlist_id)
            cache = load_cache()
            cache["__vuurland_active_playlist_count"] = active_playlist_count
            cache["__vuurland_active_playlist_id"] = playlist_id
            cache["__vuurland_active_volume"] = active_volume_number
            playlist_uris.add(uri)
            if candidate_isrc:
                playlist_isrcs.add(candidate_isrc)
                spotify_uri_isrc[uri] = candidate_isrc
            playlist_keys.add(cache_key)
            cache["__playlist_uris"] = sorted(playlist_uris)
            cache["__playlist_isrcs"] = sorted(playlist_isrcs)
            cache["__spotify_uri_isrc"] = spotify_uri_isrc
            cache["__playlist_keys"] = sorted(playlist_keys)
            live_queue.pop(0)
            seen.add(cache_key)
            v83_clear_resolved_failures(cache, artist, title)
            save_seen(seen)
            atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)
            save_cache(cache)
            print(f"⏭️ Al aanwezig na eerdere HTTP 502: {artist} - {title}")
            continue

        active_playlist_count += 1
        cache["__vuurland_active_volume"] = active_volume_number
        cache["__vuurland_active_playlist_id"] = playlist_id
        cache["__vuurland_active_playlist_count"] = active_playlist_count
        save_cache(cache)

        # Playlist-only: no Liked Songs write, even for Vol. 1+.
        # Keep this no-op call for compatibility with the existing routing
        # regression gate; library functions never contact Spotify.
        if active_volume_number >= 1:
            _attempt_library_like(cache, uri)

        # Meteen lokaal als bestaande Spotify-URI markeren.
        # Zo kan dezelfde URI later in deze run niet opnieuw
        # worden toegevoegd.
        playlist_uris.add(uri)

        if candidate_isrc:
            playlist_isrcs.add(candidate_isrc)
            spotify_uri_isrc[uri] = candidate_isrc

        additions_this_round += 1
        if item.get('source') == 'duyster':
            duyster_additions_this_round += 1
        print(
            f"✅ Toegevoegd: "
            f"{artist} - {title}"
        )

        # Meteen lokaal als bestaand markeren.
        playlist_keys.add(cache_key)
        # Bewaar ook een versie-onafhankelijke sleutel meteen na toevoegen.
        radio_core = v71_core_song_title(title)
        if radio_core:
            for radio_artist in normalize_radio_artists(artist):
                playlist_keys.add(f"{radio_artist}|||{radio_core}")

        # v179: publiceer eigen nieuwe nummers ook naar de lopende
        # periodieke scan. De staging-snapshot blijft verder geïsoleerd.
        live_stage = cache.get("__v166_playlist_scan")
        if isinstance(live_stage, dict) and live_stage.get("playlist_id") == playlist_id:
            live_stage["live_keys"] = sorted(
                set(live_stage.get("live_keys", [])) | {cache_key}
                | {f"{radio_artist}|||{radio_core}"
                   for radio_artist in normalize_radio_artists(artist)}
                if radio_core else set(live_stage.get("live_keys", [])) | {cache_key}
            )
            live_stage["live_uris"] = sorted(
                set(live_stage.get("live_uris", [])) | {uri}
            )
            if candidate_isrc:
                live_stage["live_isrcs"] = sorted(
                    set(live_stage.get("live_isrcs", [])) | {candidate_isrc}
                )
                live_stage.setdefault("live_uri_isrc", {})[uri] = candidate_isrc

        cache[
            "__playlist_keys"
        ] = sorted(playlist_keys)

        cache[
            "__playlist_uris"
        ] = sorted(playlist_uris)

        cache[
            "__playlist_isrcs"
        ] = sorted(playlist_isrcs)

        cache[
            "__spotify_uri_isrc"
        ] = spotify_uri_isrc

        cache[
            "__playlist_isrc_cache_ready"
        ] = True

        save_cache(cache)

        # Uit live queue verwijderen.
        live_queue.pop(0)

        seen.add(cache_key)
        v83_clear_resolved_failures(cache, artist, title)
        save_seen(seen)

        atomic_save_json(live_queue_file, live_queue, indent=2, ensure_ascii=False)

        save_cache(cache)

        print()
        print(
            f"📋 {len(live_queue)} nummers "
            "in live queue."
        )

        print(
            f"🔎 Spotify Search gebruikt: "
            f"{searches_used}/{MAX_SEARCHES_PER_RUN}"
        )


    if additions_this_round == 0:
        print(f"⏱️ v311: geen toevoeging in dit slot; zoekbeurten {searches_used}, "
              f"overgeslagen bronnen {len(exhausted_sources)}, radio {_v311_radio_seconds:.1f}s, "
              f"totale verwerking {time.monotonic()-_v311_start:.1f}s.")
    else:
        print(f"⏱️ v311: toevoeging voltooid; radio {_v311_radio_seconds:.1f}s, "
              f"totale verwerking {time.monotonic()-_v311_start:.1f}s (v323).")


# =========================
# START
# =========================

if __name__ == "__main__":
    print()
    print("===================================")
    print("   VUURLAND → SPOTIFY")
    print("===================================")
    print()

    try:
        sync()
    except Exception as error:
        print()
        print("❌ Er ging iets mis:")
        print(error)
        # Alleen expliciete Spotify-429/cooldown als herstelbare code 75.
        # Andere fouten blijven echte fouten, zodat de runner niet blind doorgaat.
        if isinstance(error, RuntimeError) and (
            "Spotify 429:" in str(error)
            or "Spotify rate-limit is nog actief" in str(error)
            or "Spotify Search HTTP 500: tijdelijke serverfout" in str(error)
            or "Spotify Search HTTP 502: tijdelijke serverfout" in str(error)
            or "Spotify Search HTTP 503: tijdelijke serverfout" in str(error)
            or "Spotify Search HTTP 504: tijdelijke serverfout" in str(error)
            or "Spotify HTTP 403:" in str(error)
            or str(error).startswith("Spotify HTTP 403 bij ")
            or "Spotify playlist POST HTTP 500:" in str(error)
            or "Spotify playlist POST HTTP 502:" in str(error)
            or "Spotify playlist POST HTTP 503:" in str(error)
            or "Spotify playlist POST HTTP 504:" in str(error)
            or "Spotify tijdelijke serverpauze is nog actief" in str(error)
        ):
            stored = load_cache()
            until = max(float(stored.get("__spotify_api_blocked_until", 0) or 0),
                        float(stored.get("__spotify_server_error_until", 0) or 0))
            if until > time.time() or ("Spotify 429:" in str(error) and v305.blocked(stored)):
                print("⏸️ v70: volgende 2-minutenronde wordt RADIO-ONLY.")
                raise SystemExit(75)
        raise
