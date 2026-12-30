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

class ReleaseRecovery(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(v.release_metadata("The Cure","1015 Saturday Night"),("The Cure","10:15 Saturday Night"))
        self.assertEqual(v.release_metadata("Another Band","1015 Saturday Night"),("Another Band","1015 Saturday Night"))
        self.assertEqual(v.release_metadata("Daft Punk & The Voidz","Infinity Repeating (2013 Demo)"),("Daft Punk feat. Julian Casablancas & The Voidz","Infinity Repeating (2013 Demo)"))
        self.assertEqual(v.release_metadata("Example","Nowhere [radio edit]"),("Example","Nowhere (radio edit)"))
        self.assertEqual(v.release_metadata("Example","Nowhere [live]"),("Example","Nowhere [live]"))
    def test_clock_search_only(self):
        self.assertEqual(v.clock_query_title("0930 In The Morning"),"09:30 In The Morning")
        self.assertIsNone(v.clock_query_title("1979 In The Morning"))
        self.assertIsNone(v.clock_query_title("0930 In The Morning (Live)"))
        self.assertIn('track:"09:30 In The Morning"',v.release_query("Example","0930 In The Morning",{},1))
        self.assertIsNone(v.release_query("Example","0930 In The Morning",{},1,True))
    def test_explicit_truncation(self):
        prefix="VI The silver light fell across the quiet valley as the distant winds whisp"
        full=prefix+"ered softly"
        self.assertTrue(v.slash_truncated_equal(prefix+"/...",full))
        self.assertFalse(v.slash_truncated_equal(prefix,full))
        self.assertFalse(v.slash_truncated_equal(prefix+"/...",full+" (Live)"))
        self.assertFalse(v.slash_truncated_equal(prefix+"/...",full.replace("silver","gold")))
        self.assertFalse(v.slash_truncated_equal("Valley whisp/...",full))
        self.assertIn('artist:"Example"',v.release_query("Example",prefix+"/...",{},1))
    def test_release_queries(self):
        q=v.release_query("Example","Nowhere [radio edit]",{},1,True)
        self.assertIn('"radio edit"',q)
        self.assertNotEqual(q,v.release_query("Example","Nowhere [radio edit]",{"queries":[q]},2,True))
        self.assertIn('album:"Tehranto EP"',v.release_query("Strict Border","Zebra Crossing (Original Mix)",{},1,True))
        self.assertIsNone(v.release_query("Example","Nowhere [radio edit]",{},0))
        self.assertIsNone(v.release_query("Example","Nowhere (Live)",{},1,True))
    def test_scoped_requeue(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        self.assertIn("v310_release_retrieval",applicable_rules("The Cure","1015 Saturday Night"))
        self.assertIn("v310_release_retrieval",applicable_rules("Example","Nowhere [radio edit]"))
        self.assertNotIn("v310_release_retrieval",applicable_rules("Example","Ordinary Song"))
        from pathlib import Path
        s=Path("vuurland_sync.py").read_text()
        self.assertIn("v297.release_metadata(artist, title)",s)
        self.assertIn("v297.release_query(artist, title, matcher_state, search_variant, protected_query)",s)
        self.assertIn("SPOTIFY_SEARCH_HTTP_LIMIT = 1",s)


class Dec15Recovery(unittest.TestCase):
    def test_exact_metadata(self):
        for a,t,expected in [
            ("El Michels Affair & Clairo","Lavender Buds",("El Michels Affair","Lavender Buds")),
            ("Steve Porcaro","Steve Hackett - The More We Live - Let Go",("Steve Porcaro & Steve Hackett","The More We Live - Let Go")),
            ("Steve Porcaro - Steve Hackett","The More We Live - Let Go",("Steve Porcaro & Steve Hackett","The More We Live - Let Go")),
            ("Veldt","Baby Talk",("The Veldt","Baby Talk")),
            ("highspire","disappears",("highspire","disappears")),
            ("Manu Shrine","Sediment",("Manu Shrine","Sediment")),
        ]:
            self.assertEqual(v.release_metadata(a,t),expected)
            self.assertTrue(v.dec15_retry_relevant(a,t))
            self.assertIn("v312_dec15_release_recovery", __import__("v203_matcher_upgrade_requeue").applicable_rules(a,t))
        for a,t in [
            ("El Michels Affair & Clairo","Other Song"),
            ("El Michels Affair & Clairo","Lavender Buds (Live)"),
            ("Veldt","Other Song"),
            ("Steve Porcaro","Steve Hackett - Other Song"),
            ("highspire","it disappears"),
        ]:
            self.assertEqual(v.release_metadata(a,t),(a,t))
            self.assertFalse(v.dec15_retry_relevant(a,t))

    def test_distinct_bounded_queries(self):
        for a,t,album in [
            ("El Michels Affair & Clairo","Lavender Buds","Lavender Buds b/w Nettle Leaves"),
            ("Steve Porcaro","Steve Hackett - The More We Live - Let Go","A Life in Yes: The Chris Squire Tribute"),
            ("highspire","disappears","Aquatic & Take A Drive With Me EP (Deluxe)"),
            ("Veldt","Baby Talk","Universe Boat"),
            ("Manu Shrine","Sediment",None),
        ]:
            self.assertIsNone(v.release_query(a,t,{},0))
            first=v.release_query(a,t,{},1)
            self.assertIsNotNone(first)
            if album:
                self.assertIn(album,first)
            second=v.release_query(a,t,{"queries":[first]},2)
            self.assertIsNotNone(second)
            self.assertNotEqual(first,second)
        self.assertIsNone(v.release_query("Unknown","Unrelated",{},1))


class Dec15LaterRecovery(unittest.TestCase):
    def test_scoped_radio_credit_and_release(self):
        self.assertEqual(v.release_metadata("OMD","Georgia"),("Orchestral Manoeuvres In the Dark","Georgia"))
        self.assertEqual(v.release_metadata("OMD","Georgia (Live)"),("OMD","Georgia (Live)"))
        self.assertEqual(v.release_metadata("OMD","Unrelated"),("OMD","Unrelated"))
        from v203_matcher_upgrade_requeue import applicable_rules
        for a,t,album in (
            ("OMD","Georgia","Architecture & Morality"),
            ("The Silence Of A Whisper","Close Your Eyes And Forget","The Past, The Future, The End"),
        ):
            self.assertTrue(v.dec15_retry_relevant(a,t))
            self.assertIn("v312_dec15_release_recovery",applicable_rules(a,t))
            self.assertIsNone(v.release_query(a,t,{},0))
            q=v.release_query(a,t,{},1)
            self.assertIn(album,q)
            self.assertNotEqual(q,v.release_query(a,t,{"queries":[q]},2))
        self.assertFalse(v.dec15_retry_relevant("OMD","Unrelated"))

class Dec25Recovery(unittest.TestCase):
    def test_owner_reported_metadata_and_query(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        for a,t,expected,album in (
            ("Crawl Across the Sky","Breathless III: Prosopon",("Crawl Across the Sky","Breathless III: Prosópon"),"The Void Alone"),
            ("Killing Joke","Bonus: Wilful Days",("Killing Joke","Wilful Days"),"Wilful Days"),
            ("Hawkwind (Dave Brock)","Earth Breath",("Hawkwind","Earth Breath"),"Spacebrock"),
            ("Mandrake Memorial","House of Mirrors",("Mandrake Memorial","House of Mirrors"),"Mandrake Memorial"),
            ("Lisa Papineau","Call Me Frenchy",("Lisa Papineau","Call Me Frenchy"),"Night Moves"),
            ("Swervedriver","Never Lose That Feeling / Never Learn",("Swervedriver","Never Lose That Feeling/Never Learn"),"Mezcal Head"),
        ):
            self.assertEqual(v.release_metadata(a,t),expected)
            self.assertIn("v324_dec25_release_recovery",applicable_rules(a,t))
            q=v.release_query(a,t,{},1)
            self.assertIn('album:"'+album+'"',q)
            self.assertNotEqual(q,v.release_query(a,t,{"v272_queries":[q]},2))
        for a,t in (("Hawkwind (Dave Brock)","Other Song"),
                    ("Killing Joke","Bonus: Wilful Days (Live)"),
                    ("Crawl Across the Sky","Breathless II: Prosopon"),
                    ("Nmesh","????????"),
                    ("Swervedriver","Never Lose That Feeling")):
            self.assertEqual(v.release_metadata(a,t),(a,t))
            self.assertFalse(v.dec25_retry_relevant(a,t))
        self.assertIsNone(v.release_query("Nmesh","????????",{},1))
    def test_generic_search_only_hints(self):
        self.assertEqual(v.bonus_track_query_title("Bonus: Fictional Song"),"Fictional Song")
        self.assertIsNone(v.bonus_track_query_title("Bonus: Fictional Song (Live)"))
        self.assertEqual(v.release_metadata("Fictional Artist","Bonus: Fictional Song"),("Fictional Artist","Bonus: Fictional Song"))
        self.assertIn('track:"Fictional Song"',v.release_query("Fictional Artist","Bonus: Fictional Song",{},1))
        self.assertEqual(v.slash_query_title("Long Passage / Silent Valley"),"Long Passage/Silent Valley")
        self.assertIn('track:"Long Passage/Silent Valley"',v.release_query("Fictional Artist","Long Passage / Silent Valley",{},1))
        self.assertIsNone(v.slash_query_title("A / B"))
        self.assertIsNone(v.slash_query_title("Long Passage / Silent Valley (Live)"))
    def test_actual_production_rejects_shorter_song_and_wrong_artist(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            cases=[
                ("Killing Joke","Bonus: Wilful Days","Wilful Days","Killing Joke","Example Release"),
                ("Hawkwind (Dave Brock)","Earth Breath","Earth Breath","Hawkwind","Example Release"),
                ("Swervedriver","Never Lose That Feeling / Never Learn","Never Lose That Feeling/Never Learn","Swervedriver","Mezcal Head"),
            ]
            for artist,title,match,credit,album in cases:
                for candidate_title,candidate_artist,expected in (
                    (match,credit,"spotify:track:synthetic"),
                    (match,"Fictional Unrelated Artist",None),
                    (match+" (Live)",credit,None),
                ):
                    candidate={"name":candidate_title,"artists":[{"name":candidate_artist}],
                               "uri":"spotify:track:synthetic","id":"synthetic",
                               "album":{"name":album},"is_playable":True}
                    with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[candidate]}}) as req, \
                         patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                        actual=sync.find_spotify_track(artist,title,search_variant=1)
                    self.assertEqual(actual,expected,(artist,title,candidate_title,candidate_artist))
                    req.assert_called_once()
            candidate={"name":"Never Lose That Feeling","artists":[{"name":"Swervedriver"}],
                       "uri":"spotify:track:synthetic","id":"synthetic",
                       "album":{"name":"Example Release"},"is_playable":True}
            with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[candidate]}}) as req, \
                 patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                actual=sync.find_spotify_track("Swervedriver","Never Lose That Feeling / Never Learn",search_variant=2)
            self.assertIsNone(actual)
            req.assert_called_once()

class Dec25LateRecovery(unittest.TestCase):
    def test_exact_release_aliases(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        for a,t,expected,album in (
            ("Vic Chesnutt","Said the Gramophone's Best of 2009, Flirted With You All My Life",("Vic Chesnutt","Flirted With You All My Life"),"At The Cut"),
            ("Sigur Ros","Gong Endir",("Sigur Rós","Andvari"),"Takk..."),
            ("Sigur Rós","Gong Endir",("Sigur Rós","Andvari"),"Takk..."),
        ):
            self.assertEqual(v.release_metadata(a,t),expected)
            self.assertIn("v324_dec25_release_recovery",applicable_rules(a,t))
            self.assertIn('album:"'+album+'"',v.release_query(a,t,{},1))
            self.assertTrue(v.dec25_studio_retry_relevant(*expected))
        self.assertEqual(v.release_metadata("Sigur Rós","Gong"),("Sigur Rós","Gong"))
        self.assertEqual(v.release_metadata("Other Artist","Gong Endir"),("Other Artist","Gong Endir"))
        self.assertEqual(v.release_metadata("Other Artist","A Blog's Best of 2009, Fictional Long Song"),("Other Artist","A Blog's Best of 2009, Fictional Long Song"))
        self.assertIn('track:"Fictional Long Song"',v.release_query("Other Artist","A Blog's Best of 2009, Fictional Long Song",{},1))
    def test_variant_search_and_guards(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        for a,t,album,version,good,bad in (
            ("Editors","Papillon (L'Amour La Morgue remix)","Papillon","L'Amour La Morgue Remix",
                "Papillon - L’Amour La Morgue Remix",["Papillon","Papillon (Tiësto Remix)","Papillon (Live)"]),
            ("Deerhunter","Timebends (Edit)","Timebends","Edit",
                "Timebends - Edit",["Timebends","Timebends (Live)","Timebends (Extended Mix)"]),
        ):
            self.assertIn("v324_dec25_release_recovery",applicable_rules(a,t))
            self.assertFalse(v.dec25_studio_retry_relevant(a,t))
            first=v.release_query(a,t,{},1,True)
            self.assertIn('album:"'+album+'"',first)
            second=v.release_query(a,t,{"v272_queries":[first]},2,True)
            self.assertIn(version,second)
            self.assertTrue(v.reviewed_version_matches(a,t,good))
            for variant in bad:
                self.assertFalse(v.reviewed_version_matches(a,t,variant))
        self.assertTrue(v.reviewed_version_matches("Deerhunter","Timebends (Edit)","Timebends (Radio Edit)"))
        self.assertTrue(v.reviewed_version_matches("Unrelated","Ordinary Song","Ordinary Song"))
    def test_actual_production_strict_candidates(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            examples=[
                ("Vic Chesnutt","Said the Gramophone's Best of 2009, Flirted With You All My Life","Flirted With You All My Life","Vic Chesnutt","At The Cut",["Flirted With You All My Life (Live)"]),
                ("Sigur Ros","Gong Endir","Andvari","Sigur Rós","Takk...",["Gong","Andvari (Live)"]),
                ("Editors","Papillon (L'Amour La Morgue remix)","Papillon - L'Amour La Morgue Remix","Editors","Papillon",["Papillon (Tiësto Remix)","Papillon (Live)"]),
                ("Deerhunter","Timebends (Edit)","Timebends - Edit","Deerhunter","Timebends",["Timebends (Live)","Timebends (Extended Mix)"]),
            ]
            for artist,title,match,credit,album,wrong_titles in examples:
                for candidate_title,candidate_artist,expected in [(match,credit,"spotify:track:synthetic"),(match,"Fictional Unrelated Artist",None)]+[(wrong,credit,None) for wrong in wrong_titles]:
                    candidate={"name":candidate_title,"artists":[{"name":candidate_artist}],
                               "uri":"spotify:track:synthetic","id":"synthetic",
                               "album":{"name":album},"is_playable":True}
                    with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[candidate]}}) as req, \
                         patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                        actual=sync.find_spotify_track(artist,title,search_variant=2)
                    self.assertEqual(actual,expected,(artist,title,candidate_title,candidate_artist))
                    req.assert_called_once()
            candidate={"name":"Papillon","artists":[{"name":"Editors"}],"uri":"spotify:track:synthetic","id":"synthetic","album":{"name":"In This Light and on This Evening"},"is_playable":True}
            for attempt,expected in [(0,None),(2,"spotify:track:synthetic")]:
                with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[candidate]}}) as req, patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    actual=sync.find_spotify_track("Editors","Papillon (L\u0027Amour La Morgue remix)",search_variant=attempt)
                self.assertEqual(actual,expected)
                req.assert_called_once()

    def test_reviewed_edit_original_only_as_last_resort(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            ordinary={"name":"Timebends","artists":[{"name":"Deerhunter"}],"uri":"spotify:track:ordinary","id":"ordinary","album":{"name":"Timebends"},"is_playable":True}
            exact={**ordinary,"name":"Timebends (Edit)","uri":"spotify:track:exact","id":"exact"}
            for attempt,items,expected in [(0,[ordinary],None),(1,[ordinary],None),
                    (2,[ordinary],"spotify:track:ordinary"),(2,[ordinary,exact],"spotify:track:exact")]:
                with patch.object(sync,"spotify_request",return_value={"tracks":{"items":items}}) as req, \
                     patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    actual=sync.find_spotify_track("Deerhunter","Timebends (Edit)",search_variant=attempt)
                self.assertEqual(actual,expected)
                req.assert_called_once()

    def test_dec26_dkfm_source_metadata_and_real_matcher(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        self.assertEqual(v.release_metadata("Rave Down","Staircase Paradox - 19-91"),("Staircase Paradox","19/91"))
        self.assertEqual(v.release_metadata("Love Spirals Downwards","I Could Find It (Instrumental)"),("Love Spirals Downwards","I Could Find It (Instrumental Mix)"))
        self.assertIn("Ardor",v.release_query("Love Spirals Downwards","I Could Find It (Instrumental)",{},1))
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            cases=[
                ("Rave Down","Staircase Paradox - 19-91","Staircase Paradox","19/91","19/91",0,True),
                ("Rave Down","Staircase Paradox - 19-91","Staircase Paradox","1991","19/91",2,False),
                ("Rave Down","Staircase Paradox - 19-91","Rave Down","19/91","19/91",2,False),
                ("Rave Down","Staircase Paradox - 19-91","Staircase Paradox","19/91 (Live)","19/91",2,False),
                ("Love Spirals Downwards","I Could Find It (Instrumental)","Love Spirals Downwards","I Could Find It (Instrumental Mix)","Ardor [Remastered Reissue]",0,True),
                ("Love Spirals Downwards","I Could Find It (Instrumental)","Love Spirals Downwards","I Could Find It Only By Chance","Ardor",0,False),
                ("Love Spirals Downwards","I Could Find It (Instrumental)","Love Spirals Downwards","I Could Find It Only By Chance","Ardor",2,True),
                ("Love Spirals Downwards","I Could Find It (Instrumental)","Love Spirals Downwards","I Could Find It Only By Chance (Live)","Ardor",2,False),
                ("Love Spirals Downwards","I Could Find It (Instrumental)","Other Artist","I Could Find It Only By Chance","Ardor",2,False),
                ("Love Spirals Downwards","I Could Find It (Instrumental)","Love Spirals Downwards","I Could Find It Only By Chance","Unrelated Album",2,False),
            ]
            for artist,title,credit,name,album,attempt,ok in cases:
                candidate={"name":name,"artists":[{"name":credit}],"uri":"spotify:track:synthetic","id":"synthetic","album":{"name":album},"is_playable":True}
                state={}
                with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[candidate]}}) as req, patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    actual=sync.find_spotify_track(artist,title,search_variant=attempt,matcher_state=state)
                self.assertEqual(actual,"spotify:track:synthetic" if ok else None,(artist,title,name,attempt,state.get("reason"),state.get("rejections")))
                req.assert_called_once()


class Dec26DeliveryRecovery(unittest.TestCase):
    def test_metadata_and_delivery_guards(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        examples=[
            ("British Sea Power","Carrion","Sea Power","Carrion"),
            ("Andrew Bird","A Nervous Tic Motion","Andrew Bird","A Nervous Tic Motion of the Head to the Left"),
            ("Lizzy McAlpine","Ceilings Platz 88","Lizzy McAlpine","ceilings"),
            ("Milky Chance","Living In A Haze.ogg","Milky Chance","Living In A Haze"),
            ("Franz Ferdinand","Evil And A Heathen (Album Version)","Franz Ferdinand","Evil And A Heathen"),
            ("England New Order","World In Motion (Subbuteo Mix) (1990)","New Order","World In Motion (Subbuteo Mix)"),
        ]
        for a,t,credit,title in examples:
            self.assertEqual(v.release_metadata(a,t),(credit,title))
            self.assertIn("v310_release_retrieval",applicable_rules(a,t))
        for t,core in [
            ("Synthetic Long Melody.ogg","Synthetic Long Melody"),
            ("Synthetic Long Melody.flac","Synthetic Long Melody"),
            ("Synthetic Long Melody Platz 88","Synthetic Long Melody"),
            ("Ceilings Platz 88","Ceilings"),
        ]:
            self.assertEqual(v.radio_delivery_title(t),core)
            self.assertIn(core,v.release_query("Synthetic Artist",t,{},1))
        for t in ("Song (Live).ogg","Song Part II.ogg","RYD / DARK RED.ogg","Platz 88","Song 88","Songplatz 88","mp3","1990","Song (Live) Platz 88"):
            self.assertIsNone(v.radio_delivery_title(t),t)

    def test_actual_production_recovery_and_non_music(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as live
            def check(a,t,credit,name,expected,attempt=2,album="Synthetic Album",extra=()):
                row={"name":name,"artists":[{"name":artist} for artist in (credit,*extra)],
                     "uri":"spotify:track:synthetic","id":"synthetic","album":{"name":album},"is_playable":True}
                state={}
                with patch.object(live,"spotify_request",return_value={"tracks":{"items":[row]}}) as req, \
                     patch.object(live,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    result=live.find_spotify_track(a,t,search_variant=attempt,matcher_state=state)
                self.assertEqual(result,expected,(a,t,credit,name,state.get("reason"),state.get("rejections")))
                req.assert_called_once()
            for a,t,credit,title in (
                ("British Sea Power","Carrion","Sea Power","Carrion"),
                ("Andrew Bird","A Nervous Tic Motion","Andrew Bird","A Nervous Tic Motion of the Head to the Left"),
                ("Lizzy McAlpine","Ceilings Platz 88","Lizzy McAlpine","ceilings"),
                ("Milky Chance","Living In A Haze.ogg","Milky Chance","Living In A Haze"),
                ("Franz Ferdinand","Evil And A Heathen (Album Version)","Franz Ferdinand","Evil And A Heathen"),
                ("Synthetic Artist","Synthetic Long Melody.ogg","Synthetic Artist","Synthetic Long Melody"),
                ("Synthetic Artist","Synthetic Long Melody Platz 88","Synthetic Artist","Synthetic Long Melody"),
            ):
                check(a,t,credit,title,"spotify:track:synthetic")
                check(a,t,"Unrelated Artist",title,None)
                check(a,t,credit,title+" (Live)",None)
                check(a,t,credit,title+" Part II",None)
                check(a,t,credit,title,None,extra=("Unrequested Artist",))
            check("England New Order","World in Motion (Subbuteo Mix) (1990)","New Order","World in Motion (Subbuteo Mix)","spotify:track:synthetic")
            check("England New Order","World in Motion (Subbuteo Mix) (1990)","New Order","World in Motion (Other Mix)",None)
            check("England New Order","World in Motion (Subbuteo Mix) (1990)","New Order","World in Motion","spotify:track:synthetic")
            self.assertTrue(live.v276_non_music("laut_fm_1000_e","1000 E","Danke 2026"))
            self.assertTrue(live.v276_non_music("laut_fm_1000melodien","1000 Melodien","Danke 2026"))
            self.assertFalse(live.v276_non_music("laut_fm_1000_e","Real Artist","Danke 2026"))
            with patch.object(live,"spotify_request") as req:
                self.assertIsNone(live.find_spotify_track("1000 E","Danke 2026",search_variant=2))
                req.assert_not_called()


class Dec26AlbumAnnotationRecovery(unittest.TestCase):
    def test_release_hints_and_album_delivery(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        self.assertEqual(v.release_metadata("Maxïmo Park","Brains Cells"),("Maxïmo Park","Brain Cells"))
        self.assertEqual(v.radio_album_annotation('Loose talk (Costs Lives) (1981) Album "Always now"'),("Loose talk (Costs Lives)","Always now"))
        self.assertEqual(v.radio_album_annotation("Zebra (Album)"),("Zebra",""))
        self.assertEqual(v.radio_album_annotation('Synthetic Melody (1999) Album "Fictional Release"'),("Synthetic Melody","Fictional Release"))
        for t in ("Song (1981)","Song (Live) (Album)","Song Part II (Album)",
                  'Medley / Song (1999) Album "Fictional Release"','Song (1999) Album Unquoted',
                  "Actual (Album Cover)","A (Album)"):
            self.assertIsNone(v.radio_album_annotation(t),t)
        a,t="Section 25",'Dirty Disco (1981) Album "Always now"'
        self.assertIn('album:"Always now"',v.release_query(a,t,{},1))
        self.assertIsNone(v.release_query(a,t,{},0))
        self.assertIn("v310_release_retrieval",applicable_rules(a,t))
        for a,t,album in (
            ("Kiasmos","Thrown (Original Mix)","Thrown EP"),
            ("Efdemin","America (Original Mix)","America / The Pulse"),
            ("Camouflage","That smiling face (Justin Strauss Remix)","That Smiling Face"),
            ("Remote Vision","NullSec","Machine Arcology"),
            ("Whitelands feat. Dottie","Tell Me About It","Night-bound Eyes Are Blind To The Day"),
            ("Deerhoof","My Lovely Cat!","Miracle-Level"),
            ("Craw","Bouzo","Celephais"),
            ("Maxïmo Park","Brains Cells","Too Much Information"),
        ):
            self.assertIn(album,v.release_query(a,t,{},1))
            self.assertIn("v310_release_retrieval",applicable_rules(a,t))

    def test_actual_album_delivery_and_full_identity(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as live
            def check(a,t,credit,name,album,ok,attempt=2,extra=()):
                row={"name":name,"artists":[{"name":artist} for artist in (credit,*extra)],
                     "uri":"spotify:track:synthetic","id":"synthetic","album":{"name":album},"is_playable":True}
                state={}
                with patch.object(live,"spotify_request",return_value={"tracks":{"items":[row]}}) as req, \
                     patch.object(live,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    result=live.find_spotify_track(a,t,search_variant=attempt,matcher_state=state)
                self.assertEqual(result,"spotify:track:synthetic" if ok else None,(a,t,credit,name,album,state.get("reason"),state.get("rejections")))
                req.assert_called_once()
            for a,t,credit,name,album in (
                ("Maxïmo Park","Brains Cells","Maxïmo Park","Brain Cells","Too Much Information"),
                ("Beach House","Zebra (Album)","Beach House","Zebra","Teen Dream"),
                ("Section 25",'Dirty Disco (1981) Album "Always now"',"Section 25","Dirty Disco","Always Now"),
                ("Section 25",'Loose talk (Costs Lives) (1981) Album "Always now"',"Section 25","Loose Talk (Costs Lives)","Always Now"),
                ("Synthetic Artist",'Silver Light (1999) Album "Fictional Release"',"Synthetic Artist","Silver Light","Fictional Release"),
            ):
                check(a,t,credit,name,album,True)
                check(a,t,"Unrelated Artist",name,album,False)
                check(a,t,credit,name+" (Live)",album,False)
                check(a,t,credit,name+" Part II",album,False)
                check(a,t,credit,name,album,False,extra=("Unrequested Artist",))
            check("Section 25",'Dirty Disco (1981) Album "Always now"',"Section 25","Dirty Disco","Unrelated Album",False)
            check("Section 25",'Loose talk (Costs Lives) (1981) Album "Always now"',"Section 25","Loose Talk","Always Now",False)
            check("Kiasmos","Thrown (Original Mix)","Kiasmos","Thrown","Thrown EP",True)
            check("Kiasmos","Thrown (Original Mix)","Kiasmos","Thrown (Other Remix)","Thrown EP",False)


class Dec30ReportedMisses(unittest.TestCase):
    def test_exact_metadata_and_bounded_queries(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        pairs = (
            ("Nor Elle","Sunsufin'","Nor Elle","Sunsurfin'","Kombologi"),
            ("Mr. Elevator & The Brain Hotel","Fuzz Phantom","Mr. Elevator","Fuzz Phantom","When The Morning Greets You"),
            ("? ? corp.","I?will?put?my?arms?around?you","猫 シ Corp.","I Will Put My Arms Around You","Blue Dream"),
            ("Sigur Ros","Hopppolla","Sigur Rós","Hoppípolla","Takk..."),
            ("Esthero","I Love You (Non-Album Track)","Esthero","I Love You","O.G. Bitch"),
            ("Avoid Catoblepone","Clash","Avoid Catoblépone","Clash","Musiques De Chambre Froide"),
            ("Syupeo Jenjang","Dawn Of The Hypocrites","Syupeo Jenjang","Dawn Of The Hypocrites","Apocalypse"),
            ("ML","(u r my) dentist","ML","(u r my) dentist","Everyone Looks Like Somebody Else"),
            ("Mazzy Star","Tell Me Now","Mazzy Star","Tell Me Now","Batman Forever"),
            ("After Dusk","The Bitter Love","After Dusk","The Bitter Love","End Of Our Days"),
            ("Boduf Songs","Internal Memo","Boduf Songs","Internal Memo","Internal Memo"),
            ("Days Of Fate","Final Destination","Days Of Fate","Final Destination","Traffic"),
        )
        for a,t,credit,title,album in pairs:
            self.assertEqual(v.release_metadata(a,t),(credit,title))
            self.assertIn("v330_dec30_release_recovery",applicable_rules(a,t))
            self.assertIsNone(v.dec30_query(a,t,{},0))
            first=v.dec30_query(a,t,{},1)
            self.assertIn(album,first)
            self.assertNotEqual(first,v.dec30_query(a,t,{"v272_queries":[first]},2))
        for a,t in (("Unknown","Hopppolla"),("Sigur Ros","Hopppolla (Live)"),
                    ("? ? corp.","I?will?put?my?arms?around?you (Other Mix)"),
                    ("Moses Sumney","Dwell in the Dark"),
                    ("Other Artist","I Love You (Non-Album Track)"),
                    ("Unknown","????????")):
            self.assertEqual(v.release_metadata(a,t),(a,t))
            self.assertFalse(v.dec30_retry_relevant(a,t))
        for a,t,expected in (
            ("Burial","Shell of Light (Shlohmo Remix)","Untrue"),
            ("Alexis Taylor","In The Light Of The Room (Blended Mix - Betsy Taylor & Alexis Taylor)","Piano"),
            ("Asaf Avidan & The Mojos","One Day/Reckoning Song (Wankelmut Remix)","The Reckoning"),
        ):
            self.assertIn("v330_dec30_release_recovery",applicable_rules(a,t))
            self.assertIn("Mix" if a=="Alexis Taylor" else ("Wankelmut" if a.startswith("Asaf") else "Shlohmo"),v.dec30_query(a,t,{},1))
            self.assertIn(expected,v.dec30_query(a,t,{},2))

    def test_exact_candidate_aliases(self):
        a,t=v.release_metadata("Asaf Avidan & The Mojos","One Day/Reckoning Song (Wankelmut Remix)")
        self.assertEqual(v.dec30_candidate_title(a,t,"Reckoning Song (One Day)",[a],"The Reckoning",2),"One Day / Reckoning Song")
        self.assertEqual(v.dec30_candidate_title(a,t,"Reckoning Song (One Day)",[a],"The Reckoning",1),"Reckoning Song (One Day)")
        self.assertEqual(v.dec30_candidate_title(a,t,"Reckoning Song (One Day)",["Asaf Avidan"],"The Reckoning",2),"Reckoning Song (One Day)")
        self.assertEqual(v.dec30_candidate_title(a,t,"Reckoning Song (Other Remix)",[a],"The Reckoning",2),"Reckoning Song (Other Remix)")
        self.assertEqual(v.dec30_candidate_title(a,t,"Reckoning Song (One Day)",[a],"Other album",2),"Reckoning Song (One Day)")
        self.assertEqual(v.dec30_candidate_title("Mazzy Star","Tell Me Now","Tell Me Now - Batman Forever Soundtrack",["Mazzy Star"],"Batman Forever",1),"Tell Me Now")
        self.assertFalse(v.dec30_ordinary_candidate_allowed("ML","(u r my) dentist",["ML"],"Other album"))
        self.assertFalse(v.dec30_ordinary_candidate_allowed("猫 シ Corp.","I Will Put My Arms Around You",["Corp."],"Blue Dream"))
        self.assertFalse(v.dec30_ordinary_candidate_allowed("Esthero","I Love You",["Esthero"],"Other Album"))
        a,t=v.release_metadata("Alexis Taylor","In The Light Of The Room (Blended Mix - Betsy Taylor & Alexis Taylor)")
        self.assertEqual(v.dec30_candidate_title(a,t,"In The Light Of The Room - Blended Mix - Betsy Taylor & Alexis Taylor",[a],"Listen With Piano",1),t)
        self.assertNotEqual(v.dec30_candidate_title(a,t,"In The Light Of The Room (Betsy Taylor Version)",[a],"Listen With Piano",1),t)

    def test_actual_production_matcher(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as live
            def check(a,t,credit,name,album,ok,attempt=2,extra=()):
                row={"name":name,"artists":[{"name":artist} for artist in (credit,*extra)],
                     "uri":"spotify:track:synthetic","id":"synthetic","album":{"name":album},"is_playable":True}
                state={}
                with patch.object(live,"spotify_request",return_value={"tracks":{"items":[row]}}) as req, \
                     patch.object(live,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    result=live.find_spotify_track(a,t,search_variant=attempt,matcher_state=state)
                self.assertEqual(result,"spotify:track:synthetic" if ok else None,(a,t,credit,name,album,state.get("reason"),state.get("rejections")))
                req.assert_called_once()
            for a,t,credit,name,album in (
                ("Sigur Ros","Hopppolla","Sigur Rós","Hoppípolla","Takk..."),
                ("Nor Elle","Sunsufin'","Nor Elle","Sunsurfin'","Kombologi"),
                ("Mr. Elevator & The Brain Hotel","Fuzz Phantom","Mr. Elevator","Fuzz Phantom","When The Morning Greets You"),
                ("Mazzy Star","Tell Me Now","Mazzy Star","Tell Me Now - Batman Forever Soundtrack","Batman Forever"),
                ("Esthero","I Love You (Non-Album Track)","Esthero","I Love You (Non-Album Track)","O.G. Bitch"),
                ("? ? corp.","I?will?put?my?arms?around?you","猫 シ Corp.","Ｉ　Ｗｉｌｌ　Ｐｕｔ　Ｍｙ　Ａｒｍｓ　Ａｒｏｕｎｄ　Ｙｏｕ","Blue Dream"),
                ("ML","(u r my) dentist","ML","(U R My) Dentist","Everyone Looks Like Somebody Else"),
                ("Syupeo Jenjang","Dawn Of The Hypocrites","Syupeo Jenjang","Dawn Of The Hypocrites","Apocalypse"),
                ("Avoid Catoblepone","Clash","Avoid Catoblépone","Clash","Musiques De Chambre Froide"),
                ("Boduf Songs","Internal Memo","Boduf Songs","Internal Memo","Internal Memo"),
                ("After Dusk","The Bitter Love","After Dusk","The Bitter Love","End Of Our Days"),
                ("Days Of Fate","Final Destination","Days Of Fate","Final Destination","Traffic"),
            ):
                check(a,t,credit,name,album,True)
                check(a,t,"Unrelated Artist",name,album,False)
                check(a,t,credit,name+" (Live)",album,False)
                check(a,t,credit,name,album,False,extra=("Unrequested Artist",))
            a,t="Burial","Shell of Light (Shlohmo Remix)"
            check(a,t,a,"Shell of Light","Untrue",True)
            check(a,t,a,"Shell of Light (Other Remix)","Other release",False)
            a,t="Asaf Avidan & The Mojos","One Day/Reckoning Song (Wankelmut Remix)"
            check(a,t,a,"One Day / Reckoning Song - Wankelmut Remix","One Day / Reckoning Song",True,attempt=1)
            check(a,t,a,"Reckoning Song (One Day)","The Reckoning",True)
            check(a,t,a,"Reckoning Song (One Day)","Other Album",False)
            check(a,t,a,"Reckoning Song (Other Remix)","The Reckoning",False)
            a,t="Alexis Taylor","In The Light Of The Room (Blended Mix - Betsy Taylor & Alexis Taylor)"
            check(a,t,a,"In The Light Of The Room - Blended Mix - Betsy Taylor & Alexis Taylor","Listen With Piano",True,attempt=1)
            check(a,t,a,"In The Light Of The Room","Piano",True)
            check(a,t,a,"In The Light Of The Room (Other Mix)","Piano",False)

if __name__=="__main__":
    unittest.main()
