"""Synthetic equivalence and scaling tests; no live Spotify data or calls."""
import ast
import time
from pathlib import Path
import v271_general_metadata as v271

src = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(src)
names = {"normalize_match", "normalize_radio_artists", "v71_credit_parts",
         "v71_core_song_title", "v71_same_song_title", "v71_same_artist_credit",
         "v280_verified_radio_title", "V323PlaylistKeys", "radio_matches_playlist",
         "v323_readonly_matcher"}
nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
scope = {"v271": v271}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "<synthetic-index>", "exec"), scope)
match = scope["radio_matches_playlist"]
Index = scope["V323PlaylistKeys"]
base = {"Example Artist|||a song",
        "Example Artist & Another Artist|||collaboration (live)",
        "Example Artist|||regular (2020 remaster)",
        "Example Artist|||Waltz no 2",
        "Another Artist|||different title",
        "Ali Ces|||compact title",
        "Duo, Guest|||shared title",
        "A & B & C|||subset title",
        "A|||B|||combined key",
        "Malformed", "|||empty artist", "Empty|||"}
queries = [("Example Artist","a song"), ("example artist","Regular"),
           ("Example Artist feat. Another Artist","Collaboration"),
           ("Another Artist","Collaboration"), ("Different Artist","a song"),
           ("Example Artist","unknown"), ("Example Artist","a song (live)"),
           ("A & C","subset title"), ("C & A","subset title"),
           ("B & D","subset title"), ("Duo","shared title"),
           ("AliceS","compact title"), ("A","B|||combined key"),
           ("","empty artist"), ("Empty",""), ("Example Artist","Waltz nø2")]
indexed = Index(base)
for a,t in queries:
    assert match(a,t,indexed) == match(a,t,set(base)), (a,t)

# Test all mutation paths: a stale index must never hide a new duplicate.
for mutate in (lambda x: x.add("New|||new track"),
               lambda x: x.update(["New|||new track"]),
               lambda x: x.symmetric_difference_update({"New|||new track"}),
               lambda x: x.__ior__({"New|||new track"})):
    xs=Index(base)
    assert not match("New","new track",xs)
    mutate(xs)
    assert match("New","new track",xs)
    xs.discard("New|||new track")
    assert not match("New","new track",xs)
xs=Index({"Alpha|||same"})
assert match("Alpha","same",xs)
xs.remove("Alpha|||same")
xs.add("Beta|||same") # same cardinality
assert not match("Alpha","same",xs)
assert match("Beta","same",xs)
xs.clear()
assert not match("Beta","same",xs)

# Comparable compact aliases and full collaboration semantics stay exact.
assert match("Example Artist","a song",indexed)
assert not match("Different Artist","a song",indexed)
assert match("A & C","subset title",indexed)
assert not match("B & D","subset title",indexed)
assert match("AliceS","compact title",indexed)

# Cost test against a full-scan fallback: same answer, drastically fewer
# legacy credit predicates; no timing threshold dependent on runner CPU.
large = {f"Group {i}|||Synthetic song {i}" for i in range(30000)} | base
idx = Index(large)
names = [("Example Artist","missing"), ("Group 29999","Synthetic song 29999"),
         ("Nonexistent Artist","missing"), ("A & C","subset title")]
original = scope["v71_same_artist_credit"]
calls = [0]
def counted(*args):
    calls[0] += 1
    return original(*args)
scope["v71_same_artist_credit"] = counted
start = time.perf_counter()
expected = [match(a,t,large) for a,t in names]
slow = time.perf_counter() - start
full_calls = calls[0]
calls[0] = 0
start = time.perf_counter()
actual = [match(a,t,idx) for a,t in names]
fast = time.perf_counter() - start
assert expected == actual
assert calls[0] < full_calls // 100, (calls[0], full_calls)
print(f"v323 synthetic benchmark: full scan {slow:.2f}s; index {fast:.2f}s; credit checks {full_calls} -> {calls[0]}")
print("v323: equivalent duplicate decisions and mutation safety passed.")
