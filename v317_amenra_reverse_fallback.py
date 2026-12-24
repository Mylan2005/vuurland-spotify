"""Owner-approved fallback for one AMENRA Afterlife radio title.

The artist's own track list names the reverse and normal recordings separately:
https://amenra.bandcamp.com/album/afterlife
Do not claim these are identical recordings. The owner explicitly allows the
normal title as a last search strategy when the reverse one cannot be found.
No network calls, IDs, extra search attempts or broad reverse-title rewriting.
"""
import re

REVERSE = "Tuo. Htiw Evil Dna:. No Og Ot"
NORMAL = "To Go On.: And Live With. Out."


def _words(value):
    return tuple(re.findall(r"[^\W_]+", str(value or "").casefold()))


def relevant(artist, title):
    return str(artist or "").strip().casefold() == "amenra" and _words(title) == _words(REVERSE)


def exact_candidate(item, title, *, normal_fallback=False):
    """Complete single artist and title; fallback is the Afterlife recording."""
    if not isinstance(item, dict):
        return False
    artists = item.get("artists") or []
    if len(artists) != 1 or not isinstance(artists[0], dict):
        return False
    if str(artists[0].get("name", "")).strip().casefold() != "amenra":
        return False
    if _words(item.get("name")) != _words(title):
        return False
    if normal_fallback:
        album = item.get("album") or {}
        if str(album.get("name", "")).strip().casefold() != "afterlife":
            return False
    return True


def observe_primary(state, attempt, items):
    """Remember only a boolean and attempt numbers, not new catalog data."""
    if any(exact_candidate(item, REVERSE) for item in items):
        state["v317_reverse_seen"] = True
    if attempt in (0, 1):
        checked = state.setdefault("v317_reverse_checked", [])
        if attempt not in checked:
            checked.append(attempt)


def fallback_title(artist, title, attempt, state):
    if (relevant(artist, title) and attempt == 2
            and not state.get("v317_reverse_seen")
            and {0, 1}.issubset(state.get("v317_reverse_checked", []))):
        return NORMAL
    return None
