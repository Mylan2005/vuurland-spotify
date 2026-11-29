import unittest
import v263_matcher_core as m

class MatcherV263(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(m.version_parts("Prisma (Original Mix), Original Mix"), ("Prisma","mix","original mix"))
        self.assertEqual(m.version_parts("Soviets [Instrumental]")[:2], ("Soviets","instrumental"))
        self.assertEqual(m.version_parts("Song - Extended Mix")[:2], ("Song","mix"))
        self.assertIsNone(m.version_parts("Song (Live) (Acoustic)")[1])
        self.assertIsNone(m.version_parts("Song (Live Acoustic)")[1])
    def test_fallback(self):
        for family in ("mix","instrumental","edit","acoustic"):
            self.assertTrue(m.fallback_allowed(family,None,1,True,True,"Phobia","Phobia"))
            self.assertFalse(m.fallback_allowed(family,None,0,True,True,"Phobia","Phobia"))
            self.assertFalse(m.fallback_allowed(family,"live",2,True,True,"Phobia","Phobia"))
            self.assertFalse(m.fallback_allowed(family,None,2,True,False,"Phobia","Phobia"))
            self.assertFalse(m.fallback_allowed(family,None,2,False,True,"Phobia","Phobia"))
            self.assertFalse(m.fallback_allowed(family,None,2,True,True,"Phobia","Other"))
    def test_queries(self):
        self.assertEqual(len({m.version_query("Artist","Song","original mix",i) for i in range(3)}),3)
    def test_metadata(self):
        self.assertEqual(m.metadata("Schiller MIT Maya Saban","3 (Three)"),("Schiller feat. Maya Saban","Three"))
        self.assertEqual(m.title_form("3 (Four)"),"3 (Four)")
        self.assertTrue(m.equivalent_title("Basement Apt.","Basement Apartment"))
        self.assertFalse(m.equivalent_title("Basement Apartment","Basement"))
    def test_jingles(self):
        self.assertTrue(m.jingle("Indieselect","Indieselect-Jingle-"))
        self.assertTrue(m.jingle("Radio","Station ID 2"))
        self.assertFalse(m.jingle("Artist","Jingle Bell Rock"))
    def test_learning(self):
        cache={}
        m.learn_artist(cache,"Jean Michel Jarre","Song A","Jean-Michel Jarre","Song A")
        self.assertIsNone(m.learned_artist(cache,"Jean Michel Jarre"))
        m.learn_artist(cache,"Jean Michel Jarre","Song B","Jean-Michel Jarre","Song B")
        self.assertEqual(m.learned_artist(cache,"Jean Michel Jarre"),"Jean-Michel Jarre")
        m.learn_artist(cache,"Unknown","Song A","Different","Song A")
        self.assertIsNone(m.learned_artist(cache,"Unknown"))
    def test_retry(self):
        self.assertTrue(m.retry_relevant("Artist","Song (Instrumental)"))
        self.assertFalse(m.retry_relevant("Artist","Song"))
if __name__ == "__main__":
    unittest.main()
