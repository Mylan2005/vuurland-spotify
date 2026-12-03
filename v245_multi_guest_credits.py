"""v245: safely split two explicit multiword guest credits in RadioBox titles.

Some sources write "Trust ft. Tom Hodge & Kathrin deBoer" while Spotify
returns separate artist objects. We split only clearly delimited two-person
credits; ambiguous groups remain whole. The main matcher still checks that
*each* requested featured artist appears in the Spotify artist objects.
"""
import re


def split_explicit_multiword_guests(guest_text):
    raw = " ".join(str(guest_text or "").strip().split())
    if not raw:
        return []
    # Only a single explicit joiner; avoid guessing band/project names.
    parts = re.split(r"\s+(?:&|and)\s+", raw, flags=re.IGNORECASE)
    if (len(parts) == 2
            and all(len(p.split()) >= 2 for p in parts)
            and all(re.fullmatch(r"[\w.'’\- ]+", p, flags=re.UNICODE)
                    for p in parts)):
        return parts
    return [raw]


def complete_guest_credit(guest_text, spotify_guests):
    """Match the entire explicit credit using distinct catalog artist objects."""
    import unicodedata
    def key(value):
        return "".join(c for c in unicodedata.normalize("NFKC", str(value)).casefold() if c.isalnum())
    raw = str(guest_text or "").strip()
    parts = re.split(r"\s+(?:&|and)\s+|\s*;\s*|\s*,\s*", raw, flags=re.I)
    available = [key(x) for x in spotify_guests if key(x)]
    if not raw or not all(key(p) for p in parts):
        return False
    if key(raw) in available:
        return True
    if len(parts) > 12:
        return False
    def match(start, remaining):
        if start == len(parts):
            return True
        for end in range(start + 1, len(parts) + 1):
            # Preserve the original separator semantics for compound names.
            segment = re.split(r"(\s+(?:&|and)\s+|\s*;\s*|\s*,\s*)", raw, flags=re.I)
            wanted = key("".join(segment[2*start:2*end-1]))
            if wanted in remaining:
                rest = list(remaining)
                rest.remove(wanted)
                if match(end, rest):
                    return True
        return False
    return match(0, available)
