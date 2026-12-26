"""Synthetic only: never load repository runtime state."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import textwrap

spec=importlib.util.spec_from_file_location("recovery",Path(__file__).parent/"scripts/recover_run_946.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

class Recovery(unittest.TestCase):
    def fixture(self,tmp):
        b=Path(tmp)/"base"; a=Path(tmp)/"recovered"; b.mkdir(); a.mkdir(); (b/"scripts").mkdir()
        old={"__vuurland_active_playlist_id":"synthetic","__vuurland_active_volume":4,
             "__vuurland_active_playlist_count":100,"__v150_next_spotify_round_at":100}
        new={**old,"__vuurland_active_playlist_count":101,"__v150_next_spotify_round_at":220}
        vals={"vuurland_seen.json":[],"vuurland_live_queue.json":[{"artist":"Synthetic","title":"Fictional"}]}
        for k,v in vals.items():
            (b/k).write_text(json.dumps(v)); (a/k).write_text(json.dumps(v))
        (b/".vuurland_spotify_cache.json").write_text(json.dumps(old))
        (a/".vuurland_spotify_cache.json").write_text(json.dumps(new))
        (b/"spotify_scan_status.json").write_text("{}")
        expected={k:r.blob(b/k) for k in r.EXPECTED_BASE}
        return b,a,expected
    def test_exact_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,a,expected=self.fixture(tmp)
            r.recover(b,a,expected)
            self.assertTrue((b/r.MARKER).exists())
            for k in r.FILES: self.assertEqual((b/k).read_bytes(),(a/k).read_bytes())
            self.assertEqual(r.blob(b/"spotify_scan_status.json"),expected["spotify_scan_status.json"])
            r.recover(b,a,expected) # idempotent marker
    def test_refuse_different_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,a,expected=self.fixture(tmp)
            (b/"vuurland_live_queue.json").write_text("[]")
            with self.assertRaises(ValueError): r.recover(b,a,expected)
            self.assertFalse((b/r.MARKER).exists())
    def test_refuse_wrong_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,a,expected=self.fixture(tmp)
            (a/".vuurland_spotify_cache.json").write_text((b/".vuurland_spotify_cache.json").read_text())
            with self.assertRaises(ValueError): r.recover(b,a,expected)
            self.assertEqual(r.blob(b/".vuurland_spotify_cache.json"),expected[".vuurland_spotify_cache.json"])

    def test_partial_snapshot_preserves_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,a,expected=self.fixture(tmp)
            (b/"vuurland_sync.py").write_text(
                "def normalize_match(s): return str(s).lower()\n"
                "def normalize_radio_artists(s): return [normalize_match(s)]\n"
                "def v71_core_song_title(s): return normalize_match(s)\n")
            c=json.loads((b/".vuurland_spotify_cache.json").read_text())
            c.update({"__playlist_keys":["old|||song"],"__playlist_uris":["spotify:track:synthetic"]})
            (b/".vuurland_spotify_cache.json").write_text(json.dumps(c))
            expected[".vuurland_spotify_cache.json"]=r.blob(b/".vuurland_spotify_cache.json")
            (a/".vuurland_spotify_cache.json").unlink()
            (a/"vuurland_live_queue.json").write_text("[]")
            log=Path(tmp)/"technical.log"
            log.write_text("Sync-state opgeslagen op GitHub.\n"
                           "v321: Schrijfbestemming Volume 4.\n"
                           "✅ Toegevoegd: Synthetic - Fictional\n"
                           "Lokale state als herstelartifact bewaard\n"
                           "State kon niet veilig naar GitHub worden gepusht\n")
            r.recover(b,a,expected,technical=log)
            new=json.loads((b/".vuurland_spotify_cache.json").read_text())
            self.assertEqual(new["__playlist_keys"],["old|||song","synthetic|||fictional"])
            self.assertEqual(new["__playlist_uris"],c["__playlist_uris"])
            self.assertEqual(new["__vuurland_active_playlist_count"],101)
            self.assertEqual((b/"vuurland_live_queue.json").read_text(),"[]")
            self.assertIn("URI not verified",(b/r.MARKER).read_text())
    def test_partial_without_confirmation_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,a,expected=self.fixture(tmp)
            (a/".vuurland_spotify_cache.json").unlink()
            log=Path(tmp)/"technical.log"
            log.write_text("Sync-state opgeslagen op GitHub.\n")
            with self.assertRaises(ValueError):
                r.recover(b,a,expected,technical=log)
            self.assertEqual(r.blob(b/".vuurland_spotify_cache.json"),expected[".vuurland_spotify_cache.json"])
            self.assertFalse((b/r.MARKER).exists())

    def test_retry_fetch_without_spotify(self):
        yml=(Path(__file__).parent/".github/workflows/vuurland.yml").read_text()
        start=yml.index("          push_state() {")
        end=yml.index("\n          # One-time recovery",start)
        shell=textwrap.dedent(yml[start:end])
        stub='''set -e
attempts=0
fetch_main_safely() { attempts=$((attempts+1)); [ "$attempts" -gt 1 ]; }
save_recovery() { echo "unexpected recovery"; return 1; }
sleep() { :; }
git() {
  case "$1 $2" in
    "diff --cached") return 1;;
    *) return 0;;
  esac
}
'''
        result=subprocess.run(["bash","-c",stub+shell+'\npush_state\n[ "$attempts" -eq 2 ]\n'],capture_output=True,check=True)
        self.assertIn(b"tijdelijk mislukt",result.stdout)
        self.assertNotIn(b"unexpected recovery",result.stdout)

if __name__=="__main__": unittest.main()
