"""Synthetic-only tests for v316 source memory, taste and privacy."""
import unittest
from pathlib import Path
import v315_radio_spelling as spelling
import v316_radio_memory as v
from dark_edge_filter import dark_edge_reject_reason

class Memory(unittest.TestCase):
    def tearDown(self):
        spelling.refresh([], archive=None)

    def test_persistence_and_expiry(self):
        c={}
        a=[{"id":"one","tracks":[("Fictivé Artist","Luminous Valley")]},
           {"id":"two","tracks":[]}]
        spelling.refresh(a, archive=None)
        v.update(c,a,now=86400)
        b=[{"id":"one","tracks":[]},
           {"id":"two","tracks":[("Fictive Artist","Luminous Valley")]}]
        spelling.refresh(b,archive=None)
        self.assertEqual(v.update(c,b,now=2*86400),1)
        self.assertEqual(v.query("Fictive Artist","Luminous Valley",{},1),
                         'artist:"Fictivé Artist" track:"Luminous Valley"')
        spelling.refresh(b,archive=None)
        self.assertEqual(v.update(c,b,now=93*86400),0)
        self.assertEqual(len(c[v.KEY]),1)
        self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{},0))
        self.assertIsNone(v.query("Fictive Artist","Luminous Valley",{},1,True))
        self.assertIsNone(v.query("Fictive Artist","Luminous Valley (Live)",{},1))
        first=v.query("Fictive Artist","Luminous Valley",{},1)
        self.assertNotEqual(first,v.query("Fictive Artist","Luminous Valley",{"queries":[first]},2))
    def test_taste(self):
        self.assertTrue(dark_edge_reject_reason("De La Soul & Guest","Synthetic Song"))
        self.assertTrue(dark_edge_reject_reason("De La Soul x Guest","Synthetic Song"))
        self.assertIsNone(dark_edge_reject_reason("Gorillaz feat. De La Soul","Synthetic Song"))
        self.assertIsNone(dark_edge_reject_reason("Sampha","Synthetic Song"))
    def test_wiring(self):
        root=Path(__file__).parent
        src=(root/"vuurland_sync.py").read_text()
        self.assertIn("v316.update(cache, radio_sources)",src)
        self.assertIn("make_playlist_keys(selected_track) & playlist_keys",src)
        self.assertIn("SPOTIFY_SEARCH_HTTP_LIMIT = 1",src)
        self.assertIn("max_additions_per_round = 1",src)
        workflow=(root/".github/workflows/vuurland.yml").read_text()
        self.assertIn("VUURLAND_ALLOW_PRIVATE_REPORTS",workflow)
        self.assertIn("github.event.repository.private == true",workflow)
        self.assertNotIn("retention-days: 30",workflow)
        self.assertIn("Brongezondheid en wachtrijoverzicht",workflow)
if __name__=="__main__":
    unittest.main()
