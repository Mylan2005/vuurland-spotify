import unittest
import v264_adaptive_matcher as m

class AdaptiveTests(unittest.TestCase):
    def test_title(self):
        self.assertTrue(m.title_equal("Song Pt. II","Song Part 2"))
        self.assertFalse(m.title_equal("Song Part II","Song Part 3"))
        self.assertFalse(m.title_equal("1990 nine","1999"))
    def test_queries(self):
        state={"queries":['default']}
        m.remember_candidates(state,[{"name":"Wrong Song","artists":[{"name":"Artist"}]}],"Artist","Song","default")
        q=m.adaptive_query(state,"Artist","Song","default",1)
        self.assertNotEqual(q,"default")
        self.assertIn("Artist",q)
    def test_memory(self):
        state={}
        m.remember_candidates(state,[{"name":"Song","artists":[{"name":"Other"}],"id":"x"}],"Artist","Song","q")
        self.assertFalse(state["hints"][0]["artist_hit"])
        self.assertNotIn("Other",m.adaptive_query(state,"Artist","Song","q",1))
    def test_ids(self):
        cache={}
        track={"name":"One","artists":[{"name":"Artist","id":"A"*22}]}
        m.learn_id(cache,"Artist","One",track)
        self.assertIsNone(m.artist_hint(cache,"Artist"))
        track["name"]="Two"
        m.learn_id(cache,"Artist","Two",track)
        self.assertEqual(m.artist_hint(cache,"Artist"),"Artist")
        track["artists"][0]["id"]="B"*22
        m.learn_id(cache,"Artist","Two",track)
        self.assertIsNone(m.artist_hint(cache,"Artist"))
    def test_metrics(self):
        cache={}
        m.metrics(cache,"radio",0,False,"miss","search")
        m.metrics(cache,"radio",1,True,"exact","search")
        self.assertEqual(m.report(cache)["radio"]["match_rate"],50)
if __name__=="__main__":
    unittest.main()
