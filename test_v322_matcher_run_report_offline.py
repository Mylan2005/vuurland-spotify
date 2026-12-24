"""Synthetic-only count and privacy regressions for the current-run report."""
import unittest
from v322_matcher_run_report import analyze, markdown

class Reporting(unittest.TestCase):
    def test_cohorts_and_privacy(self):
        lines = [
            "🔎 Spotify zoeken: Artist A - Fictief",
            "📊 v322-search fresh unresolved 1",
            "🔎 Spotify zoeken: artist a - fictief",
            "📊 v322-search fresh matched 1",
            "🔎 Spotify zoeken: Artist A - Fictief",
            "📊 v322-search retry matched 1",
            "🔎 Spotify zoeken: Artist B - Secret",
            "📊 v322-search retry error 1",
            "📊 v322-search audit unresolved 1",
            "🔎 Spotify zoeken: Artist C - Locator",
            "📊 v322-search fresh matched 0",
            "🔎 Spotify zoeken: Artist D - Late",
            "📊 v322-search fresh error 0",
            "🔎 Spotify zoeken: Artist E - Cancelled",
            "VUURLAND → SPOTIFY",
            "📊 v322-search fresh unresolved 1",
            "⏭️ Stationjingle geblokkeerd: Fictief",
            "⏭️ Zelfde Spotify-opname staat al in playlist: Fictief",
            "⏳ Alternatieve Spotify-zoekpoging wacht tot later.",
            "📊 v150 SPOTIFY-BUDGET: slot geopend.",
            "🌱 v146 RADIO-ONLY: volgend slot over 120s.",
            "geen van de kaarten is geldig",
            "✅ Toegevoegd: Music - Stationjingle geblokkeerd:",
        ]
        c,e,f,o,b=analyze(lines)
        assert f == 1 and o == 1 and b == 1
        assert c["fresh","attempt"] == 3 and c["fresh","unresolved"] == 2
        assert c["retry","attempt"] == 2 and c["audit","attempt"] == 1
        assert c["fresh","no_search"] == 2 and c["missing_identity"] == 1
        assert c["fresh","error_before_search"] == 1
        assert e["excluded"] == e["duplicate"] == e["wait"] == 1
        assert e["budget_notice"] == 2
        assert c["fresh","http_requests"] == 3
        output=markdown(lines)
        for identity in ("Artist A","Artist B","Secret","Fictief","Locator"):
            self.assertNotIn(identity,output)
        self.assertIn("Bevestigde echte missers: niet gemeten",output)
    def test_no_markers_not_zero(self):
        self.assertIn("Geen nieuwe meetmarkeringen",markdown(["Geen betrouwbare Spotify-match gevonden: X"]))
    def test_historical_marker_boundary(self):
        c,_,f,_,_=analyze(["🔎 Spotify zoeken: A - B","📊 v322-search audit matched 1","📊 v322-search fresh error 1"])
        self.assertEqual(f,0)
        self.assertEqual(c["missing_identity"],1)
    def test_only_actual_search_empty_counts(self):
        c,_,f,_,_=analyze(["🔎 Spotify zoeken: A - B","📊 v322-search fresh empty 1", "🔎 Spotify zoeken: A - C","📊 v322-search fresh empty 0", "🔎 Spotify zoeken: A - D","📊 v322-search fresh unresolved 1"])
        self.assertEqual((c["fresh","empty"], c["fresh","unresolved"], c["fresh","no_search"], f), (1,1,1,2))
    def test_multiple_http_calls_count_as_one_attempt(self):
        c,_,f,_,_=analyze(["🔎 Spotify zoeken: A - B","📊 v322-search fresh error 2"])
        self.assertEqual((c["fresh","attempt"], c["fresh","http_requests"], f), (1,2,1))

if __name__ == "__main__":
    unittest.main()
