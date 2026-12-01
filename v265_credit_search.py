"""Conservative source-independent credit parsing and search rescue."""
import re
import unicodedata

def key(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold()) if c.isalnum())

def credit_parts(value):
    return [p.strip() for p in re.split(r"\s*(?:;|,)\s*|\s+(?:and|&|feat\.?|ft\.?|featuring|w/)\s+", str(value or ""), flags=re.I) if p.strip()]

def exact_collaboration(source, credits):
    # A band with punctuation is not split unless every complete part
    # actually occurs as a separate Spotify artist, including the first.
    parts = credit_parts(source)
    keys = [key(x) for x in credits]
    requested = [key(x) for x in parts]
    return (len(requested) >= 2 and len(set(requested)) == len(requested)
            and all(requested) and bool(keys) and requested[0] == keys[0]
            and all(x in keys for x in requested))

def search_rescue(artist, title, state, default, attempt):
    if attempt < 1:
        return default
    def q(v):
        return '"' + str(v).replace('"', ' ').strip() + '"'
    parts = credit_parts(artist)
    t = str(title or "").strip()
    if not parts or not t:
        return default
    seen = state.get("queries", [])
    # Search hints only. Never authorize candidate identity.
    options = []
    if len(parts) > 1:
        options += [f'{q(parts[0])} {q(t)}', f'artist:{q(parts[0])} track:{q(t)}']
    options += [f'artist:{q(parts[0])} track:{q(t)}', f'{q(parts[0])} {t}', default]
    return next((x for x in options if x and x not in seen), default)

def optional_article_title(a, b):
    # At least one distinctive word; no arbitrary prefix removal.
    a,b = str(a).casefold().strip(),str(b).casefold().strip()
    for longer, shorter in ((a,b),(b,a)):
        if longer.startswith("the ") and longer[4:] == shorter and len(key(shorter)) >= 6:
            return True
    return False
