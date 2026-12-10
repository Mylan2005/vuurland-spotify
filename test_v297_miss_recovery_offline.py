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

class RadioRecovery(unittest.TestCase):
    def test_duplicates(self):
        self.assertEqual(v.radio_metadata("Faithless","faithles - We Come 1"),("Faithless","We Come 1"))
        self.assertEqual(v.radio_metadata("The National","The National - Bloodbuzz Ohio"),("The National","Bloodbuzz Ohio"))
        self.assertEqual(v.radio_metadata("Slowdive","Slowdve - Alison (Live)"),("Slowdive","Alison (Live)"))
        self.assertEqual(v.radio_metadata("Faithless","Other Artist - We Come 1"),("Faithless","Other Artist - We Come 1"))
        self.assertEqual(v.radio_metadata("Faithless feat. Dido","Faithless - Song Title"),("Faithless feat. Dido","Faithless - Song Title"))
        self.assertEqual(v.radio_metadata("ABC","AB - Real Title"),("ABC","AB - Real Title"))
        self.assertEqual(v.radio_metadata("Yumi Zooma","December"),("Yumi Zouma","December"))
        self.assertEqual(v.radio_metadata("Yumi Zooma","Other"),("Yumi Zooma","Other"))
    def test_search_only(self):
        a="Cloudkicker"
        t="He would be riding on the subway or writing formulas on the blackboard or having a meal or (as now) sitting and talking to someone across a table, and it would envelop him like a soundless tsunami."
        self.assertEqual(v.radio_metadata(a,t),(a,t))
        first=v.radio_query(a,t,{},1)
        self.assertIn('artist:"Cloudkicker"',first)
        self.assertIn('He would be riding on the subway or',first)
        self.assertNotEqual(first,v.radio_query(a,t,{"queries":[first]},2))
        self.assertIsNone(v.radio_query(a,t,{},0))
        self.assertIsNone(v.radio_query(a,t,{},1,True))
        self.assertIsNone(v.radio_query(a,t+" (Live)",{},1))
        b="All the King's Corpses, All the King's Dead"
        self.assertEqual(v.radio_metadata("In the Wake of Giants",b),("In the Wake of Giants",b))
        self.assertIn("All the King's Corpses",v.radio_query("In the Wake of Giants",b,{},1))
        self.assertIsNone(v.radio_query("Artist","Short, Title",{},1))
    def test_scoped_requeue(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        self.assertIn("v304_radio_metadata_retrieval",applicable_rules("Faithless","faithles - We Come 1"))
        self.assertIn("v304_radio_metadata_retrieval",applicable_rules("Yumi Zooma","December"))
        self.assertNotIn("v304_radio_metadata_retrieval",applicable_rules("Radiohead","Creep"))
        from pathlib import Path
        s=Path("vuurland_sync.py").read_text()
        self.assertIn("artist, title = v297.radio_metadata(artist, title)",s)
        self.assertIn("v297.radio_query(artist, title, matcher_state, search_variant, protected_query)",s)

class EncodingRecovery(unittest.TestCase):
    def test_lossless(self):
        for name in ("Björk","Sigur Rós","Zoë"):
            damaged=name.encode("utf-8").decode("latin1")
            self.assertEqual(v.repair_mojibake(damaged),name)
        self.assertEqual(v.repair_mojibake("Âme"),"Âme")
        self.assertEqual(v.repair_mojibake("Question?"),"Question?")
        self.assertEqual(v.encoding_metadata("CHVRCH?S","Example title"),("CHVRCHES","Example title"))
        self.assertEqual(v.encoding_metadata("CHVRCHΞS","Example title"),("CHVRCHES","Example title"))
        self.assertEqual(v.encoding_metadata("Myst?ry Band","Example title"),("Myst?ry Band","Example title"))
        self.assertEqual(v.encoding_metadata("CHVRCH?S feat. Example","Example title"),("CHVRCH?S feat. Example","Example title"))
    def test_connector(self):
        self.assertTrue(v.connector_spelling_equal("Lives & Dies","Lives and Dies"))
        self.assertTrue(v.connector_spelling_equal("Dreams & distant memories","Dreams and distant memories"))
        self.assertFalse(v.connector_spelling_equal("Lives & Dies","Lives Dies"))
        self.assertFalse(v.connector_spelling_equal("Lives & Dies","Dies and Lives"))
        self.assertFalse(v.connector_spelling_equal("Lives & Dies","Lives and Dies (Live)"))
        self.assertFalse(v.connector_spelling_equal("Lives & Dies","Lives and Dies Remix"))
        self.assertFalse(v.connector_spelling_equal("Lives & Dies","Lives & Dies"))
    def test_search_only(self):
        self.assertIn('track:"Lives and Dies"',v.encoding_query("Example Artist","Lives & Dies",{},1))
        self.assertIn('track:"Example Title"',v.encoding_query("Myst?ry Band","Example Title",{},1))
        self.assertIsNone(v.encoding_query("Example Artist","Lives & Dies",{},0))
        self.assertIsNone(v.encoding_query("Example Artist","Lives & Dies",{},1,True))
        self.assertIsNone(v.encoding_query("Example Artist","Lives & Dies (Live)",{},1))
        self.assertIsNone(v.encoding_query("Example Artist","Ordinary Song",{},1))
    def test_requeue_and_wiring(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        self.assertIn("v306_encoding_retrieval",applicable_rules("CHVRCH?S","Example Title"))
        self.assertIn("v306_encoding_retrieval",applicable_rules("Example Artist","Lives & Dies"))
        self.assertNotIn("v306_encoding_retrieval",applicable_rules("Example Artist","Ordinary Song"))
        from pathlib import Path
        s=Path("vuurland_sync.py").read_text()
        self.assertIn("artist, title = v297.encoding_metadata(artist, title)",s)
        self.assertIn("v297.encoding_query(artist, title, matcher_state, search_variant, protected_query)",s)
        self.assertIn("v297.connector_spelling_equal(wanted_title_base_for_match, spotify_title_base)",s)
        self.assertIn("SPOTIFY_SEARCH_HTTP_LIMIT = 1",s)

if __name__=="__main__":
    unittest.main()
