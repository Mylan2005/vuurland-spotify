"""Synthetic-only tests for independent source spelling adaptation."""
import csv
import tempfile
import unittest
from pathlib import Path
import v315_radio_spelling as v

class SourceSpelling(unittest.TestCase):
    def tearDown(self):
        v.refresh([],archive=None)

    def test_archive_and_live_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp)/"source.csv"
            with archive.open("w",encoding="utf-8",newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("artist","title"))
                writer.writerow(("Fictivé Artist","Luminous Valley"))
            sources = [{"id":"radio_a","tracks":[("Fictive Artist","Luminous Valley")]}]
            self.assertEqual(v.refresh(sources,archive),1)
            first = v.query("Fictive Artist","Luminous Valley",{},1)
            self.assertEqual(first,'artist:"Fictivé Artist" track:"Luminous Valley"')
            self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{"queries":[first]},2))
            self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{},0))
            self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{},1,True))
            # New independent observations are used on subsequent syncs.
            sources.append({"id":"radio_b","tracks":[("Fictive Artist","Luminóus Valley")]})
            self.assertEqual(v.refresh(sources,archive),1)
            self.assertEqual(v.query("Fictive Artist","Luminous Valley",{"queries":[first]},2),
                             'artist:"Fictive Artist" track:"Luminóus Valley"')
            self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{"v272_queries":[first,'artist:"Fictive Artist" track:"Luminóus Valley"']},2))
    def test_guards(self):
        v.refresh([{"id":"a","tracks":[
            ("Fictivé Artist","Luminous Valley"),
            ("Fictivé Artist","Luminous Valley (Live)"),
            ("Fictivé Artist","Luminous Valley 2"),
            ("Fictivé Artist & Guest","Luminous Valley"),
            ("Fictivé Artist","Valley Luminous"),
            ("Fictivé Artist","Other Song"),
        ]}],archive=None)
        for a,t in [
            ("Different Artist","Luminous Valley"),
            ("Fictive Artist","Luminous Valley (Live)"),
            ("Fictive Artist","Luminous Valley 3"),
            ("Fictive Artist & Guest","Luminous Valley"),
            ("Fictive Artist","Luminous Valley (Remix)"),
            ("Fictive Artist","Luminous Deep Valley"),
        ]:
            self.assertIsNone(v.query(a,t,{},1))
        self.assertIsNotNone(v.query("Fictive Artist","Luminous Valley",{},1))
    def test_source_spelling_case_and_missing_archive(self):
        self.assertEqual(v.refresh([{"id":"a","tracks":[("Fictive Artist","Luminous Valley"),
            ("FICTIVE ARTIST","LUMINOUS VALLEY"),None,("oops",)]}],archive="/nonexistent/v315.csv"),1)
        self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{},1))
        self.assertEqual(v.refresh([],archive=None),0)
        self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{},1))
    def test_wiring(self):
        src=Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
        self.assertIn("v315.refresh(radio_sources)",src)
        self.assertIn("v315.query(artist, title, matcher_state, search_variant, protected_query)",src)
        self.assertIn("SPOTIFY_SEARCH_HTTP_LIMIT = 1",src)
        self.assertIn("max_additions_per_round = 1",src)
        self.assertIn('FIFO_SOURCE_ORDER = RADIO_SOURCE_ORDER + ("duyster",)',src)

if __name__=="__main__":
    unittest.main()
