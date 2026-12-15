"""Synthetic-only tests for compact live diagnostics."""
import tempfile
import unittest
from pathlib import Path
from live_music_stream import stream, round_reason

class RoundReasons(unittest.TestCase):
    def test_rounds_do_not_leak_reason_or_source(self):
        lines=[
            "   VUURLAND → SPOTIFY",
            "🎯 v224 Spotify-zoekbeurt: dkfm_classic",
            "⏭️ Zelfde Spotify-opname staat al in de playlist (ISRC FAKE): Test - Song",
            "⏱️ v311: geen toevoeging in dit slot; zoekbeurten 1",
            "   VUURLAND → SPOTIFY",
            "🎯 v224 Spotify-zoekbeurt: soma_fluid",
            "⚠️ Spotify Search 5xx: Fictief - Lied veilig uitgesteld; andere bronnen gaan door.",
            "⏱️ v311: geen toevoeging in dit slot; zoekbeurten 1",
            "   VUURLAND → SPOTIFY",
            "🎯 v224 Spotify-zoekbeurt: morow_fm",
            "⏱️ v311: geen toevoeging in dit slot; zoekbeurten 1",
            "   VUURLAND → SPOTIFY",
            "🎯 v224 Spotify-zoekbeurt: indie_select",
            "⚠️ Geen betrouwbare Spotify-match gevonden: Test - Lied",
            "🔁 Geen match; zoekstrategie 1/2 wordt over minimaal 5 minuten geprobeerd.",
            "⏱️ v311: geen toevoeging in dit slot; zoekbeurten 1",
            "   VUURLAND → SPOTIFY",
            "🎯 v224 Spotify-toevoegbeurt: duyster",
            "✅ Toegevoegd: Synthetic - Track",
        ]
        out=[]
        raw=[line+"\n" for line in lines]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"log"
            stream(raw,path,lambda line,**_:out.append(line))
            self.assertEqual(path.read_text(),"".join(raw))
        summaries=[x for x in out if "| Geen toevoeging:" in x]
        self.assertEqual(len(summaries),4)
        self.assertIn("DKFM Classic | Geen toevoeging: duplicaat",summaries[0])
        self.assertIn("SomaFM Fluid | Geen toevoeging: tijdelijke Spotify-zoekfout",summaries[1])
        self.assertIn("Morow FM | Geen toevoeging: geen specifieke oorzaak",summaries[2])
        self.assertIn("Indie Select | Geen toevoeging: geen betrouwbare match",summaries[3])
        self.assertTrue(any("Duyster archief | Synthetic — Track" in x for x in out))
        self.assertFalse(any("ISRC FAKE" in x for x in out))
    def test_reason_prefixes(self):
        self.assertIsNotNone(round_reason("⏭️ v155: expliciet uitgesloten Spotify-ID: Test"))
        self.assertIsNotNone(round_reason("⏸️ 502-controle uitgesteld: Test"))
        self.assertIsNone(round_reason("✅ Toegevoegd: Music - Spotify Search 5xx:"))
if __name__=="__main__":
    unittest.main()
