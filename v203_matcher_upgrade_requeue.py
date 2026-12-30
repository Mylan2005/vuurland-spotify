"""v203: automatically reconsider known failures AFFECTED by tested matcher changes.

A release is a FIFO retry, NOT an approved Spotify match. Each new matcher
rule must be added explicitly to this registry together with regression tests.
No network calls, no cache-wide resets, no fabricated source or song.
"""
import time
import re
from v263_matcher_core import retry_relevant
from v265_credit_search import retry_relevant as v265_retry_relevant
from v268_matcher_observability import observed_retry_relevant
from v263_matcher_core import identity
from v271_general_metadata import short_feature
from v295_catalog_audit import AUDIT as V295_AUDIT, verified_retry as v295_verified_retry
from v297_miss_recovery import retry_relevant as v297_retry_relevant, radio_retry_relevant as v304_retry_relevant, encoding_retry_relevant as v306_retry_relevant, release_retry_relevant as v310_retry_relevant, dec15_retry_relevant, dec25_retry_relevant, dec30_retry_relevant
from v293_matcher_recovery import retry_relevant as v293_retry_relevant, original_mix_core
from v316_remaster import parts as v316_remaster_parts
from v317_amenra_reverse_fallback import relevant as v317_reverse_relevant


from v194_matcher_metadata import canonical_artist, canonical_title
from v200_verified_catalog_titles import verified_catalog_title
from v208_explicit_artist_feature import verified_report_album_hint
from v211_report_search_rescue import (
    album_hint as v211_album_hint,
    confirmed_guest_credit as v211_confirmed_guest,
    mint_julep_catalog_search_title as v211_mint_title,
    unconfirmed_song_search as v211_unconfirmed_query,
)
from v233_general_radio_metadata import normalize_radio_metadata
from v239_structural_title_rescue import safe_search_title
from v241_final_plural_rescue import final_s_candidate_title
from v239_reported_miss_retries import reported_for_safe_retry
from v242_reported_misses import reported_v242_for_safe_retry, reported_v242_track
from v235_general_search_rescue import catalog_search_artist, split_compound_light_title
from v209_verified_source_title import verified_emily_live_source_title
from v216_report_metadata import has_report_correction
from v254_verified_report_metadata import has_report_correction as has_v254_report_correction
from v255_catalog_rescue import catalog_verified_retry as v255_catalog_verified_retry, v281_retry_relevant, dec7_retry_relevant, dec8_retry_relevant, dec8_evening_retry_relevant, dec8_hozier_confirmed_retry
from v217_report_search import has_report_search_rescue
from v207_verified_matcher_metadata import (
    verified_artist_search_name,
    verified_balthazar_castle_version,
)

# Update this registry *in the same tested PR* as any future matcher fix.
# No general "retry everything whenever code changed" behavior.
MATCHER_RETRY_RULES = (
    "v199_exact_trailing_artist",
    "v200_tired_pony_verified_catalog_title",
    "v194_reversed_the_artist_credit",
    "v207_fink_uk_exact_title",
    "v207_giraffe_chinese_full_artist",
    "v207_balthazar_castle_named_version",
    "v208_parenthesized_feature",
    "v208_plusminus_exact_album_artist",
    "v208_verified_album_query",
    "v209_emily_live_exact_source_spelling",
    "v211_verified_original_album_search",
    "v211_verified_lucy_ryan_artist",
    "v211_verified_mint_julep_single",
    "v211_unconfirmed_catalog_safe_search",
    "v216_report_exact_metadata",
    "v254_verified_report_metadata",
    "v255_catalog_verified_retry",
    "v281_general_metadata_recovery",
    "v283_verified_dec7_metadata",
    "dec7_late_catalog_recovery",
    "dec8_exact_catalog_recovery",
    "dec8_evening_verified_release",
    "dec8_hozier_user_confirmed_title",
    "dec7_exact_joint_catalog_retry",
    "v217_report_independent_third_search",
    "v238_general_radio_metadata",
    "v238_spotify_search_spelling",
    "v239_structural_query",
    "v239_reported_source_retry",
    "v242_reported_source_retry",
    "v241_final_plural_title",
    "v263_general_metadata_version",
    "v265_credit_title_search",
    "v268_observed_candidate_retry",
    "v277_short_feature_credit",
    "lorelei_user_requested_retry",
    "lorelei_salone_confirmed_alias",
    "stake_confirmed_artist_rename",
    "v293_complete_credit_title_recovery",
    "v294_original_mix_retrieval",
    "v295_live_audit_confirmed",
    "v297_verified_metadata_recovery",
    "v304_radio_metadata_retrieval",
    "v306_encoding_retrieval",
    "v310_release_retrieval",
    "v312_dec15_release_recovery",
    "v324_dec25_release_recovery",
    "v330_dec30_release_recovery",
    "v316_remaster_recovery",
    "v317_owner_amenra_reverse_fallback",
)
_RULE_HISTORY = "__v203_matcher_upgrade_retried_rules"
_LAST_RELEASE = "__v203_matcher_upgrade_last_release"
_MIN_GAP = 6 * 3600  # At most one matcher-upgrade recovery every six hours.
# Preserve radio retry backpressure; Duyster archive retries have no queue-size cap.
RADIO_RETRY_MAX_TOTAL_QUEUE = 14000


def applicable_rules(artist, title):
    """Which explicit, tested matcher improvements address this metadata?"""
    if not isinstance(artist, str) or not isinstance(title, str):
        return ()
    if not artist.strip() or not title.strip():
        return ()
    hits = []
    a, t = artist.strip().casefold(), title.strip().casefold()
    if ((a, t) in {("oh hiroshima", "holding rivers"),
                   ("charli xcx", "guess (f billie eilish)"),
                   ("charli xcx", "guess (feat. billie eilish)")}
            or re.fullmatch(r".{2,}?\s+x\s+.{2,}?", a)):
        hits.append("dec7_exact_joint_catalog_retry")
    if artist.strip().casefold() == "steak number eight":
        hits.append("stake_confirmed_artist_rename")
    if dec8_hozier_confirmed_retry(artist, title):
        hits.append("dec8_hozier_user_confirmed_title")
    if dec8_evening_retry_relevant(artist, title):
        hits.append("dec8_evening_verified_release")
    if dec8_retry_relevant(artist, title):
        hits.append("dec8_exact_catalog_recovery")
    if dec7_retry_relevant(artist, title):
        hits.append("dec7_late_catalog_recovery")
    if (artist.strip().casefold(), title.strip().casefold()) in {
        ("bon iver", "roslyn (with st. vincent)"),
        ("the ocean collective", "permian / the great dying"),
    }:
        hits.append("v283_verified_dec7_metadata")
    # Exact user-requested source artist recheck; no artist alias or identity bypass.
    if artist.strip().casefold() == "lorelei":
        hits.append("lorelei_user_requested_retry")
        hits.append("lorelei_salone_confirmed_alias")
    # Canonicalization may delete a trailing credit only if it repeats the
    # COMPLETE source artist; ordinary song/version suffixes remain intact.
    if canonical_title(artist, title) != title.strip():
        hits.append("v199_exact_trailing_artist")
    # The official catalog title is explicitly confirmed; no fuzzy guessing.
    if verified_catalog_title(artist, title, "All Things All At Once"):
        hits.append("v200_tired_pony_verified_catalog_title")
    # Correct only "Lastname, The" -> "The Lastname"; Spotify still verifies.
    if canonical_artist(artist) != artist.strip():
        hits.append("v194_reversed_the_artist_credit")
    # De nieuwe regels gelden ALLEEN voor aantoonbaar dezelfde bronmetadata.
    # Requeue betekent opnieuw laten VALIDEREN, niet automatisch accepteren.
    if (artist.strip().casefold() == "fink (uk)"
            and title.strip().casefold() == "looking too closely"
            and verified_artist_search_name(artist, title) == "Fink"):
        hits.append("v207_fink_uk_exact_title")
    if (artist.strip().casefold() == "the giraffe told me in my dream"
            and title.strip().casefold() == "before"
            and verified_artist_search_name(artist, title) == "我夢見長頸鹿對我說"):
        hits.append("v207_giraffe_chinese_full_artist")
    if verified_balthazar_castle_version(
            artist, title, "Balthazar", "On A Roll - Sand Castle Tapes"):
        hits.append("v207_balthazar_castle_named_version")
    # Bron en Spotify bevestigen UNKLE + Ian Brown voor Be There.
    # Alleen deze bewezen eerdere misser krijgt een beheerste FIFO-herkansing.
    if (artist.strip().casefold() == "unkle (feat. ian brown)"
            and title.strip().casefold() == "be there"):
        hits.append("v208_parenthesized_feature")
    # Eén gecontroleerde retry voor exact bevestigde song/album-metadata.
    # Spotify moet nog steeds de VOLLEDIGE track veilig valideren.
    if (artist.strip().casefold() == "plusminus"
            and title.strip().casefold() in {"rewrite the story", "jumping the tracks"}):
        hits.append("v208_plusminus_exact_album_artist")
    if verified_report_album_hint(artist, title) and artist.strip().casefold() != "plusminus":
        hits.append("v208_verified_album_query")
    if verified_emily_live_source_title(artist, title) != title.strip():
        hits.append("v209_emily_live_exact_source_spelling")
    # v211: alleen de 20 oorspronkelijke, echte missers uit rapporten 45/46.
    # De bronidentiteit komt verplicht uit bewaarde mislukte zoekresultaten.
    # De herprobeerde song blijft aan de originele FIFO + matcher gebonden.
    if v211_album_hint(artist, title):
        hits.append("v211_verified_original_album_search")
    if v211_confirmed_guest(artist, title) != artist.strip():
        hits.append("v211_verified_lucy_ryan_artist")
    if v211_mint_title(artist, title):
        hits.append("v211_verified_mint_julep_single")
    if v211_unconfirmed_query(artist, title):
        hits.append("v211_unconfirmed_catalog_safe_search")
    # Alleen eerder geparkeerde missers uit deze ZEVEN exacte rapportparen.
    # Een retry is geen toestemming voor een andere Spotify-opname.
    if has_report_correction(artist, title):
        hits.append("v216_report_exact_metadata")
    if has_v254_report_correction(artist, title):
        hits.append("v254_verified_report_metadata")
    if v281_retry_relevant(artist, title):
        hits.append("v281_general_metadata_recovery")
    if v255_catalog_verified_retry(artist, title):
        hits.append("v255_catalog_verified_retry")
    if has_report_search_rescue(artist, title):
        hits.append("v217_report_independent_third_search")
    # A spelling correction only releases a historical observed miss. It does
    # not certify a Spotify recording, nor weaken the normal candidate gates.
    if normalize_radio_metadata(artist, title) != (artist, title):
        hits.append("v238_general_radio_metadata")
    if (catalog_search_artist(artist) != artist
            or split_compound_light_title(title) is not None):
        hits.append("v238_spotify_search_spelling")
    if final_s_candidate_title(title) is not None:
        hits.append("v241_final_plural_title")
    if safe_search_title(artist, title, 1) is not None:
        hits.append("v239_structural_query")
    # Explicit user-provided log: retry only if the ORIGINAL failure and
    # source are independently present in the cache. This is not a match.
    if reported_for_safe_retry(artist, title):
        hits.append("v239_reported_source_retry")
    if reported_v242_track(artist, title):
        hits.append("v242_reported_source_retry")
    if short_feature(artist) != artist or short_feature(title) != title:
        hits.append("v277_short_feature_credit")
    if retry_relevant(artist, title):
        hits.append("v263_general_metadata_version")
    if v265_retry_relevant(artist, title):
        hits.append("v265_credit_title_search")
    if v293_retry_relevant(artist, title):
        hits.append("v293_complete_credit_title_recovery")
    if original_mix_core(title):
        hits.append("v294_original_mix_retrieval")
    if v297_retry_relevant(artist,title):
        hits.append("v297_verified_metadata_recovery")
    if v304_retry_relevant(artist,title):
        hits.append("v304_radio_metadata_retrieval")
    if v306_retry_relevant(artist,title):
        hits.append("v306_encoding_retrieval")
    if v310_retry_relevant(artist,title):
        hits.append("v310_release_retrieval")
    if dec15_retry_relevant(artist,title):
        hits.append("v312_dec15_release_recovery")
    if dec25_retry_relevant(artist,title):
        hits.append("v324_dec25_release_recovery")
    if dec30_retry_relevant(artist,title):
        hits.append("v330_dec30_release_recovery")
    if v316_remaster_parts(title):
        hits.append("v316_remaster_recovery")
    if v317_reverse_relevant(artist, title):
        hits.append("v317_owner_amenra_reverse_fallback")
    return tuple(rule for rule in MATCHER_RETRY_RULES if rule in hits)


def release_for_matcher_upgrades(
    cache, live_queue, seen, *, active_sources, make_key,
    in_playlist, eligible, now=None, max_per_round=1, verified_key=None,
):
    """Release at most one proven relevant miss after matcher upgrades.

    Rules, identities and source evidence must all match; existing queue items
    are never reordered. All requeued tracks pass regular Spotify search and
    version, exclusion and ambiguity checks at their normal FIFO turn.
    Returns (appended, unlocked).
    """
    now = time.time() if now is None else float(now)
    if max_per_round < 1:
        return 0, 0
    # At most the one freshly validated archived audit result from the
    # reserved slot; all normal retry/dedupe/FIFO guards remain mandatory.
    if verified_key is not None and not v295_verified_retry(cache,verified_key):
        return 0, 0
    try:
        last_global = float(cache.get(_LAST_RELEASE, 0) or 0)
    except (ValueError, TypeError, OverflowError):
        return 0, 0
    if verified_key is None and (last_global > now or (last_global > 0 and now - last_global < _MIN_GAP)):
        return 0, 0

    retry_history = cache.get(_RULE_HISTORY, {})
    if not isinstance(retry_history, dict):
        return 0, 0
    parked = cache.get("__v51_radio_unmatched", {})
    failed = cache.get("__v47_failed_tracks", {})
    duyster = cache.get("__v50_duyster_unmatched", {})
    if not all(isinstance(mapping, dict) for mapping in (parked, failed, duyster)):
        return 0, 0

    queue_index = {
        make_key(item.get("artist", ""), item.get("title", "")): item
        for item in live_queue if isinstance(item, dict)
    }
    known_playlist = set(cache.get("__playlist_keys", []) or [])
    active = set(active_sources)
    allowed_sources = active | {"duyster"}
    appended = unlocked = 0

    # Preserve the cache's own insertion order, not popularity or searches:
    # one release per round, appended at the END of the normal FIFO.
    # Put explicitly reported observed misses first *for retry selection*.
    # Each selected item is still appended at the END of the normal FIFO.
    # This avoids old, unrelated historical misses indefinitely delaying the
    # user's freshly reported cases; their original arrival order stays stable.
    pending_keys = ((verified_key,) if verified_key is not None
                    else tuple(dict.fromkeys((*parked, *failed, *duyster))))
    lorelei_keys, reported_keys, other_keys = [], [], []
    for candidate_key in pending_keys:
        original = parked.get(candidate_key) or failed.get(candidate_key) or duyster.get(candidate_key)
        if (isinstance(original, dict) and str(original.get("artist") or "").strip().casefold() == "lorelei"):
            lorelei_keys.append(candidate_key)
        elif (isinstance(original, dict) and (reported_for_safe_retry(
                original.get("artist"), original.get("title"))
                or reported_v242_for_safe_retry(original.get("artist"), original.get("title"), original.get("source"))
                or "dec8_exact_catalog_recovery" in applicable_rules(original.get("artist"), original.get("title"))
                or "dec8_evening_verified_release" in applicable_rules(original.get("artist"), original.get("title"))
                or "v283_verified_dec7_metadata" in applicable_rules(original.get("artist"), original.get("title"))
                or dec15_retry_relevant(original.get("artist"), original.get("title"))
                or dec25_retry_relevant(original.get("artist"), original.get("title"))
                or dec30_retry_relevant(original.get("artist"), original.get("title")))):
            reported_keys.append(candidate_key)
        else:
            other_keys.append(candidate_key)
    for key in (*lorelei_keys, *reported_keys, *other_keys):
        entry = parked.get(key) or failed.get(key) or duyster.get(key)
        if not isinstance(entry, dict):
            continue
        artist, title = entry.get("artist"), entry.get("title")
        if not isinstance(artist, str) or not isinstance(title, str):
            continue
        if make_key(artist, title) != key:
            continue  # never use corrupt/historical mismatched identities
        rules = applicable_rules(artist, title)
        verified = v295_verified_retry(cache,key)
        audit_row = cache.get(V295_AUDIT,{}).get("rows",{}).get(key,{}) if verified else {}
        verification_time = audit_row.get("last_checked_at",0)
        # One recovery per successful audit generation, not one forever
        # and not repeatedly in each sync round.
        new_verification = verified and audit_row.get("recovery_consumed_at") != verification_time
        if new_verification:
            rules += ("v295_live_audit_confirmed",)
        replay = cache.get("__v268_replay", {})
        evidence = replay.get(identity(artist)+"|"+identity(title), {}) if isinstance(replay, dict) else {}
        if isinstance(evidence, dict) and evidence.get("source") == entry.get("source") and observed_retry_relevant(artist, title, evidence):
            rules += ("v268_observed_candidate_retry",)
        previously = retry_history.get(key, [])
        if not isinstance(previously, list):
            continue
        new_rules = [rule for rule in rules if rule not in previously
                     or (rule == "v295_live_audit_confirmed" and new_verification)]
        # v242 user report is source-specific, not a cross-station guess.
        if not reported_v242_for_safe_retry(artist, title, entry.get("source")):
            new_rules = [rule for rule in new_rules if rule != "v242_reported_source_retry"]
        if not new_rules:
            continue
        source = entry.get("source")
        if not source and entry is duyster.get(key):
            source = "duyster"  # legacy archive stores no redundant source field
        # For Duyster we ONLY trust its explicit archive miss register.
        if source == "duyster":
            if key not in duyster:
                continue
        elif source not in active:
            continue
        if source not in allowed_sources:
            continue
        if not eligible(artist, title):
            continue
        if key in seen or key in known_playlist or in_playlist(artist, title, known_playlist):
            continue

        existing = queue_index.get(key)
        if existing is not None:
            # Already waiting: don't skip its FIFO position or unlock a
            # different artist/source. It will naturally be matched again.
            if existing.get("source") != source:
                continue
            # Make no mutation to its sequence, retry or cooldown metadata.
            retry_history[key] = sorted(set(previously) | set(new_rules))
            cache[_RULE_HISTORY] = retry_history
            if new_verification:
                audit_row["recovery_consumed_at"] = verification_time
            continue

        # A proven audit result may rejoin the ordinary FIFO even when the
        # general speculative retry cap is reached. Only one such item in
        # this invocation; never direct-add or expand the API slot budget.
        if (source != "duyster" and len(live_queue) >= RADIO_RETRY_MAX_TOTAL_QUEUE
                and not new_verification):
            continue
        if appended >= max_per_round:
            break

        # Recover only this original observed item. Avoid global cache reset.
        live_queue.append({
            "artist": artist, "title": title, "source": source,
            "_v34_search_variant": 0, "_v270_retry": True
        })
        queue_index[key] = live_queue[-1]
        for name in (
            "__v51_radio_unmatched", "__v47_failed_tracks",
            "__v50_duyster_unmatched", "__v51_radio_failed_searches",
            "__v51_radio_failed_cycles",
        ):
            mapping = cache.get(name)
            if isinstance(mapping, dict):
                mapping.pop(key, None)
        for version in (34, 35):
            cache.pop(f"__not_found_v{version}__" + key, None)

        retry_history[key] = sorted(set(previously) | set(new_rules))
        cache[_RULE_HISTORY] = retry_history
        if new_verification:
            audit_row["recovery_consumed_at"] = verification_time
        if verified_key is None:
            cache[_LAST_RELEASE] = now
        appended += 1
        print(f"♻️ v203: matcherverbetering ({', '.join(new_rules)}) "
              f"herprobeert achteraan FIFO [{source}]: {artist} — {title}")
    return appended, unlocked
