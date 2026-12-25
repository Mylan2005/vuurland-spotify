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
class ContinuousLearning(unittest.TestCase):
    def setUp(self):
        self.artist="Fictional Example Band"
        self.title="Evening Horizon"
        self.default=f'artist:"{self.artist}" track:"{self.title}"'
        self.state={"reason":"no_results","v272_queries":[],"request_kind":"search"}
    def test_prefers_successful_strategy_and_explores(self):
        bucket=m._learn_bucket(self.artist,self.title,self.state)
        cache={m.LEARNING:{bucket:{"fields":{"tries":10,"hits":0},
                                  "plain":{"tries":11,"hits":9}}}}
        q=m.learned_retry_query(cache,self.state,self.artist,self.title,self.default,1)
        self.assertEqual(self.state["v325_plan"],[bucket,"plain"])
        self.assertEqual(q,self.artist+" "+self.title)
        self.state["v272_queries"].append(q)
        self.assertNotEqual(q,m.learned_retry_query(cache,self.state,self.artist,self.title,self.default,2))
        # At a scheduled exploration point an untried strategy can win
        # despite the previously strong success ratio.
        cache[m.LEARNING][bucket]["plain"]["tries"]=15
        self.state["v272_queries"]=[]
        m.learned_retry_query(cache,self.state,self.artist,self.title,self.default,1)
        self.assertNotIn(self.state["v325_plan"][1],{"plain","fields"})
    def test_no_override_of_protected_or_specialized_query(self):
        self.assertIsNone(m.learned_retry_query({},self.state,self.artist,self.title,self.default,0))
        self.assertIsNone(m.learned_retry_query({},self.state,self.artist,self.title,self.default,1,protected=True))
        self.assertIsNone(m.learned_retry_query({},self.state,self.artist,self.title+" (Live)",self.default,1))
        self.assertIsNone(m.learned_retry_query({},self.state,self.artist,self.title,'isrc:XX0000000000',1))
        self.assertIsNone(m.learned_retry_query({},self.state,self.artist,self.title,self.default+' album:"Specific Album"',1))
        self.assertNotIn("v325_plan",self.state)
    def test_learning_only_real_completed_search_and_no_identities(self):
        cache={}
        m.learned_retry_query(cache,self.state,self.artist,self.title,self.default,1)
        plan=list(self.state["v325_plan"])
        m.learn_query_outcome(cache,self.state,False,0)
        self.assertEqual(cache,{})
        self.state["v325_plan"]=plan
        m.learn_query_outcome(cache,self.state,True,1)
        self.assertEqual(cache[m.LEARNING][plan[0]][plan[1]],{"tries":1,"hits":1})
        self.assertNotIn(self.artist,str(cache))
        self.assertNotIn(self.title,str(cache))
        self.state["v325_plan"]=plan
        self.state["request_kind"]="locator"
        m.learn_query_outcome(cache,self.state,False,1)
        self.assertEqual(cache[m.LEARNING][plan[0]][plan[1]],{"tries":1,"hits":1})
        self.state["v325_plan"]=plan
        self.state["request_kind"]="search"
        m.learn_query_outcome(cache,self.state,False,1)
        self.assertEqual(cache[m.LEARNING][plan[0]][plan[1]],{"tries":2,"hits":1})
    def test_full_production_learner_only_one_request(self):
        import os,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            artist,title=self.artist,self.title
            state={"reason":"no_results","v272_queries":[self.default]}
            bucket=m._learn_bucket(artist,title,state)
            cache={m.LEARNING:{bucket:{"title_filter":{"tries":11,"hits":10},
                                       "plain":{"tries":9,"hits":0},
                                       "quoted":{"tries":1,"hits":0}}}}
            item={"name":title,"artists":[{"name":"Unrelated Fictional Artist"}],
                  "uri":"spotify:track:fake","id":"fake","album":{"name":"Test"},
                  "is_playable":True}
            with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[item]}}) as req, \
                 patch.object(sync,"load_cache",return_value=cache), redirect_stdout(StringIO()):
                result=sync.find_spotify_track(artist,title,search_variant=1,matcher_state=state)
            self.assertIsNone(result)
            req.assert_called_once()
            self.assertEqual(state.get("v325_plan"),[bucket,"title_filter"])
            self.assertEqual(req.call_args.kwargs["params"]["q"],f'track:"{title}" {artist}')

if __name__=="__main__":
    unittest.main()
