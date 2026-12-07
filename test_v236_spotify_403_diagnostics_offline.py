"""Offline safety: 403 endpoint/metadata privacy, cooldown, queue preservation."""
import ast
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from v236_spotify_403_diagnostics import safe_spotify_endpoint, safe_403_detail

assert safe_spotify_endpoint("/search?q=secret") == "/search"
assert safe_spotify_endpoint("/playlists/secret-playlist-id/items?x=1") == "/playlists/{id}/items"
assert safe_spotify_endpoint("/playlists/secret-playlist-id") == "/playlists/{id}"
assert safe_spotify_endpoint("/tracks/secret-track-id") == "/tracks/{id}"
assert safe_spotify_endpoint("/me/library?uris=secret") == "/me/library"
assert safe_spotify_endpoint("/users/secret-user-id/playlists") == "/overig"
assert safe_403_detail("POST", "/playlists/secret-id/items?uris=private", "Forbidden") == {
    "method": "POST", "endpoint": "/playlists/{id}/items", "reason": "forbidden"
}
assert safe_403_detail("PUT", "/me/library?uris=private", "Insufficient client scope")["reason"] == "insufficient client scope"
assert safe_403_detail("GET", "/search?q=private", "Account email somebody@example.com rejected")["reason"] == "geen veilige omschrijving"
assert "secret" not in str(safe_403_detail("GET", "/playlists/secret/items?track=secret", "secret"))

source = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
ast.parse(source)
assert "cache[\"__v236_last_spotify_403\"]" in source
assert "time.time() + 3600" in source  # do not bypass Spotify denial
assert 'cache["__spotify_server_error_until"] = blocked_until' in source
assert '"recovered_at"' in source
assert "Spotify HTTP 403 bij {diagnosis['method']}" in source
assert "Spotify tijdelijke serverpauze is nog actief." in source
assert "raise SystemExit(75)" in source
assert "SPOTIFY_SEARCH_HTTP_LIMIT = 1" in source
assert "max_additions_per_round = 1" in source
print("✅ v236: foutendpoint geanonimiseerd + 60m cooldown + succesvolle hervatting bewaakt.")

# Exercise the actual top-level exception handler rather than checking a string only.
import time
main = next(n for n in ast.parse(source).body if isinstance(n, ast.If) and ast.unparse(n.test) == "__name__ == '__main__'")
handler = next(n for n in main.body if isinstance(n, ast.Try))
compiled = compile(ast.Module(body=[handler], type_ignores=[]), "<403 recovery>", "exec")
message = "Spotify HTTP 403 bij POST /playlists/{id}/items: toegangsweigering; 60 minuten Spotify-pauze, radiowachtrij bewaren."
def sync():
    raise RuntimeError(message)
for expiry in (time.time() + 3600, time.time() - 1):
    env = {"sync": sync, "load_cache": lambda: {"__spotify_server_error_until": expiry}, "time": time}
    # Only this deliberately injected exception is captured. Real production
    # errors still go through the unchanged live_music_stream error handler.
    # An unexpected exception/assertion still fails the preflight visibly.
    simulated_output = StringIO()
    with redirect_stdout(simulated_output):
        try:
            exec(compiled, env)
        except SystemExit as exc:
            assert expiry > time.time() and exc.code == 75
        except RuntimeError as exc:
            assert expiry <= time.time() and str(exc) == message
        else:
            raise AssertionError("403 must not be silently ignored")
    captured = simulated_output.getvalue()
    assert "❌ Er ging iets mis:" in captured
    assert message in captured
print("✅ v236: beide gesimuleerde 403-scenario's getest; geen echte Spotify-aanroep.")
