"""Personal-tier quota hold: no automatic retry after QUOTA_EXCEEDED.

Only non-content operational state is persisted. An owner acknowledgement
specific to the incident can release it after Retry-After; a later incident
always requires a new acknowledgement. No Spotify calls from this module.
"""
import os
import time
import uuid

KEY = "__v305_spotify_quota_hold"
RELEASE_ENV = "VUURLAND_SPOTIFY_QUOTA_RELEASE"

def is_quota_error(response):
    try:
        body = response.json()
        error = body.get("error", {})
        if isinstance(error, dict) and error.get("reason") == "QUOTA_EXCEEDED":
            return True
    except (ValueError, TypeError, AttributeError):
        pass
    return "QUOTA_EXCEEDED" in str(getattr(response, "text", "") or "").upper()

def record(cache, wait, now=None):
    now = time.time() if now is None else float(now)
    hold = {"id": uuid.uuid4().hex, "at": now,
            "not_before": now + max(1, int(wait)) + 1}
    cache[KEY] = hold
    return hold

def preserve(cache, disk):
    old, new = disk.get(KEY), cache.get(KEY)
    if isinstance(old, dict) and (not isinstance(new, dict)
            or float(old.get("at", 0)) >= float(new.get("at", 0))):
        cache[KEY] = old

def blocked(cache, now=None, acknowledgement=None):
    hold = cache.get(KEY)
    if not isinstance(hold, dict):
        return False
    now = time.time() if now is None else float(now)
    if acknowledgement is None:
        acknowledgement = os.environ.get(RELEASE_ENV, "")
    # Missing/malformed information must never accidentally unlock a hold.
    try:
        return not (hold.get("id") and acknowledgement == hold["id"]
                    and now >= float(hold["not_before"]))
    except (ValueError, KeyError, TypeError):
        return True

def notice(cache):
    hold = cache.get(KEY, {})
    return ("Spotify Personal-quota uitgeput; automatische Spotify-aanvragen gepauzeerd. "
            "Radio blijft verzamelen. Na Retry-After kan de eigenaar de blokkering "
            "bewust vrijgeven met VUURLAND_SPOTIFY_QUOTA_RELEASE=" + str(hold.get("id", "onbekend")))

