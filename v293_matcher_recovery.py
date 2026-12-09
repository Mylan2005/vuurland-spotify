"""V293: complete credit and title retrieval, without loosening edition guards."""
import re
from collections import Counter
import unicodedata

def key(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value).casefold()) if c.isalnum())

_NUMBERS = dict(zip(("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty").split(), range(2, 21)))
_NUMBERS.update({str(v):v for v in tuple(_NUMBERS.values())})
_VERSION = re.compile(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|remaster\w*|feat|featuring|ft|karaoke|cover|reprise)\b", re.I)

def number_form(title):
    # Only a complete leading number before explicit punctuation and a
    # distinctive remaining phrase. Never rewrite a part/year/version.
    m = re.fullmatch(r"([A-Za-z]+|\d+)([, :])\s+(.+)", str(title).strip())
    if not m or m[2] not in ",:" or len(m[3].split()) < 2 or len(key(m[3])) < 6 or _VERSION.search(m[3]):
        return None
    n = _NUMBERS.get(m[1].casefold())
    return (n, key(m[3])) if n else None

def number_equal(left, right):
    a,b = number_form(left),number_form(right)
    return bool(a and a == b and key(left) != key(right))

def number_variant(title):
    form = number_form(title)
    if not form:
        return None
    first = re.match(r"[A-Za-z]+|\d+", title.strip())
    word = next(k for k,v in _NUMBERS.items() if v == form[0] and not k.isdigit())
    alternate = word if first[0].isdigit() else str(form[0])
    return alternate + title.strip()[first.end():]

def bonus_title(title):
    m = re.fullmatch(r"(.+?)\s*(?:\(\s*bonus track\s*\)|\[\s*bonus track\s*\]|\s+[-–—]\s+bonus track)", str(title).strip(), re.I)
    # A bonus label is release packaging, not a performance. Do not remove
    # any other qualifier, or alter a title with a performance descriptor.
    return m[1].strip() if m and key(m[1]) and not _VERSION.search(m[1]) else None

def credit_groups(artist):
    a = str(artist).strip()
    if re.search(r"\s+(?:feat\.?|ft\.?|featuring|with|w/)\s+", a, re.I):
        return []
    # Prefer strong separators; retain internal ampersands in band names.
    parts = re.split(r"\s*(?:/)\s*|\s+(?:vs\.?|versus|x|×)\s+", a, flags=re.I)
    if len(parts) == 1:
        parts = re.split(r"\s+&\s+|\s+and\s+", a, flags=re.I)
    if len(parts) != 2 or any(len(key(p)) < 3 for p in parts) or key(parts[0]) == key(parts[1]):
        return []
    return [p.strip() for p in parts]

def full_credit(artist, credits, title, candidate):
    # No partial credits, guest-only, fuzzy names or missing collaborators.
    # A symmetric collaboration may have catalog artist order reversed.
    if not (key(title) == key(candidate) or number_equal(title, candidate)):
        return False
    if len(credits) != 2 or len({key(c) for c in credits}) != 2:
        return False
    groups = credit_groups(artist)
    if groups and Counter(map(key, groups)) == Counter(map(key, credits)):
        return True
    # Only exact concatenated complete artist names, retaining source order.
    return bool(not groups and all(len(key(c)) >= 4 for c in credits)
                and key(artist) == key(" ".join(credits))
                and len(str(artist).split()) >= 3)

# Verified published catalog corrections, supplementary to the generic rules.
def verified_metadata(artist, title):
    a,t = str(artist).strip(),str(title).strip()
    if a.casefold() == "msaki x tubatsi": # official project: msakixtubatsi.bandcamp.com
        a = "Msaki x Tubatsi Mpho Moloi"
    if a.casefold() == "upcdowncleftcrightcabc + start": # artist's Embers release and existing Dec 7 alias
        a = "Upcdownc"
    if (a.casefold(),t.casefold()) == ("salvia","pytnha (rutina)"):
        t = "Рутина (Rutina)"
    if (a.casefold(),t.casefold()) == ("guilt","missed shots"):
        t = "Missed Shots (مشاعر فوضوية)"
    return a,t

def query(artist, title, state, attempt, protected=False):
    if attempt < 1:
        return None
    a,t = str(artist).strip(),str(title).strip()
    def q(v): return '"' + v.replace('"',' ').strip() + '"'
    seen = set(state.get("queries", []))
    options = []
    groups = credit_groups(a)
    alternate = number_variant(t) if not protected else None
    if alternate:
        options.extend(f'artist:{q(n)} track:{q(alternate)}' for n in (groups or [a]))
        options.append(f'{q(a)} {q(alternate)}')
    if groups:
        options.extend(f'artist:{q(n)} track:{q(t)}' for n in groups)
        options.extend(f'{q(n)} {t}' for n in groups)
    # For long unseparated credit strings, use title retrieval only; artist
    # identity must still pass the original full-credit validator.
    if not protected and attempt >= 2 and len(t.split()) >= 3 and len(key(t)) >= 12 and not _VERSION.search(t):
        options.append(f'track:{q(t)}')
    return next((v for v in options if v not in seen), None)

def retry_relevant(artist,title):
    # Only strong metadata evidence warrants waking old parked entries.
    # An ordinary band ampersand or long title is not such evidence.
    explicit = re.search(r"/|\s+(?:vs\.?|versus|x|×)\s+", str(artist), re.I)
    return bool((explicit and credit_groups(artist)) or number_form(title)
                or bonus_title(title)
                or verified_metadata(artist,title) != (artist,title))


def original_mix_core(title):
    m = re.fullmatch(r"(.+?)\s*(?:\(\s*original mix\s*\)|\[\s*original mix\s*\]|\s*[-–—,]\s*original mix)", str(title).strip(), re.I)
    return m[1].strip() if m and len(key(m[1])) >= 4 and not _VERSION.search(m[1]) else None

def original_mix_query(artist,title,state,attempt):
    """Retrieval only. Keep the requested edition intact for validation."""
    core = original_mix_core(title)
    if attempt < 1 or not core:
        return None
    a = str(artist).replace('"',' ').strip()
    t = core.replace('"',' ').strip()
    seen = {" ".join(str(x).casefold().split()) for x in state.get("queries", [])}
    options = [f'artist:"{a}" track:"{t}"',
               f'{a} {t}', f'track:"{t}" {a}', f'"{t}" "{a}"']
    # Beatport and Apple Music establish the original Colores release.
    # This is a retrieval hint, not a confirmed Spotify locator.
    if attempt >= 2 and a.casefold() == "style of eye" and t.casefold() == "colores":
        options.insert(0, f'artist:"{a}" album:"{t}" track:"{t}"')
    return next((x for x in options if " ".join(x.casefold().split()) not in seen), None)
