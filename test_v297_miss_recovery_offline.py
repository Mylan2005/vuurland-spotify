import unittest
import v297_miss_recovery as v

class Recovery(unittest.TestCase):
    def test_renames(self):
        for title in ("BEESWAX","Daydreams","ls6","Ocean View","Peanut Butter"):
            self.assertEqual(v.metadata("Easy Life",title),("hard life",title))
        self.assertEqual(v.metadata("OHMME","Ghost"),("Finom","Ghost"))
        self.assertEqual(v.metadata("Jakob Ogawa feat. Clairo","You Might Be Sleeping"),("Jakob feat. Clairo","You Might Be Sleeping"))
        self.assertEqual(v.metadata("Easy Life Tribute","Song"),("Easy Life Tribute","Song"))
    def test_ambiguous_names(self):
        self.assertEqual(v.metadata("Q","Garage Rooftop"),("Q Marsden","Garage Rooftop"))
        self.assertEqual(v.metadata("Q","Another Song"),("Q","Another Song"))
        self.assertEqual(v.metadata("Adorable","Crash Site"),("Adorable","Crash Sight"))
        self.assertEqual(v.metadata("Other","Crash Site"),("Other","Crash Site"))
    def test_versions(self):
        self.assertEqual(v.version_typography("Duet - [Alternative Version]"),"Duet (Alternative Version)")
        self.assertEqual(v.version_typography("Duet - [Live Version]"),"Duet (Live Version)")
        self.assertNotEqual(v.version_typography("Duet - [Live Version]"),"Duet (Alternative Version)")
        self.assertEqual(v.version_typography("Song - [Other Remix]"),"Song - [Other Remix]")
    def test_index(self):
        self.assertIn('track:"Goldregenpfeifer"',v.query("Dominik Eulberg","07. Goldregenpfeifer",{},1))
        self.assertIsNone(v.track_index("1975. A Song"))
        self.assertIsNone(v.track_index("7. A Song"))

if __name__=="__main__":
    unittest.main()
