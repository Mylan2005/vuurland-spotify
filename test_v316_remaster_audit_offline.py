"""Synthetic source metadata and mocked candidates; no real API or state."""
import os
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import v316_remaster as remaster
import v295_catalog_audit as audit

class Remaster(unittest.TestCase):
    def test_metadata(self):
        for label in (" - 2011 Remastered Version"," (2011 Remaster)",
                      " - [2011 REMASTERED]"," [Remastered 2011]"):
            self.assertEqual(remaster.canonical("Luminous Valley"+label),"Luminous Valley (2011 Remaster)")
        self.assertEqual(remaster.canonical("Luminous Valley - Part 2 - 2011 Remaster"),
                         "Luminous Valley - Part 2 (2011 Remaster)")
        for title in ("Luminous Valley (Live) - 2011 Remaster",
                      "Luminous Valley (2011 Live Remaster)",
                      "Luminous Valley (1999 Version)", "Live Forever",
                      "Luminous Valley (Named Remix) - 2011 Remaster"):
            self.assertEqual(remaster.canonical(title),title)
            self.assertIsNone(remaster.query("Example Band",title,{},0))
    def test_queries(self):
        state={"queries":[]}
        for attempt in range(3):
            q=remaster.query("Example Band","Luminous Valley - 2011 Remastered Version",state,attempt)
            self.assertIsNotNone(q)
            self.assertNotIn("Remastered Version",q)
            state["queries"].append(q)
        self.assertEqual(len(set(state["queries"])),3)
        self.assertTrue(state["queries"][0].endswith("2011 remaster"))
        self.assertNotIn("remaster", state["queries"][1].lower())
        # A retry started under the old search order must not repeat the core.
        legacy = {"queries": ['artist:"Example Band" track:"Luminous Valley"']}
        self.assertTrue(remaster.query("Example Band", "Luminous Valley - 2011 Remaster",
                                       legacy, 1).endswith("2011 remaster"))
        self.assertIsNone(remaster.query("Example Band","Luminous Valley - 2011 Remaster",state,3))
    def test_only_real_searches_count_even_after_a_locator(self):
        title = "Luminous Valley - 2011 Remastered Version"
        mastering = 'artist:"Example Band" track:"Luminous Valley" 2011 remaster'
        core = 'artist:"Example Band" track:"Luminous Valley"'
        loose = '"Luminous Valley" "Example Band"'
        # Candidate diagnostics can record a proposed query for a locator,
        # although no Search used that q value.
        locator_state = {"queries": [mastering], "request_kind": "locator"}
        self.assertEqual(remaster.query("Example Band", title, locator_state, 1),
                         mastering)
        # Actual history outranks both phantom and truncated diagnostic history.
        state = {"queries": [mastering], "v272_queries": [core]}
        self.assertEqual(remaster.query("Example Band", title, state, 1), mastering)
        state["v272_queries"].append(mastering)
        self.assertEqual(remaster.query("Example Band", title, state, 2), loose)
        state["v272_queries"].append(loose)
        self.assertIsNone(remaster.query("Example Band", title, state, 2))
        self.assertEqual(remaster.query("Example Band", title,
                                       {"v272_queries": []}, 1), mastering)

    def test_mocked_production_matcher(self):
        # Use the actual matching function; candidate objects are fictitious.
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            def row(title,name="Fictional Example Band",tag="1",album="Test Album",playable=True):
                return {"name":title,"artists":[{"name":name}], "uri":"spotify:track:synthetic"+tag,
                        "id":"synthetic"+tag,"album":{"name":album},"is_playable":playable}
            source="Luminous Valley - 2011 Remastered Version"
            def check(candidates,expected,attempt=0):
                with patch.object(sync,"spotify_request",return_value={"tracks":{"items":candidates}}) as req, patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    actual=sync.find_spotify_track("Fictional Example Band",source,search_variant=attempt)
                self.assertEqual(actual,expected)
                req.assert_called_once()
            good=row("Luminous Valley - 2011 Remaster")
            wrong=row("Luminous Valley (Live) - 2011 Remastered Version",tag="2")
            other=row("Luminous Valley - 2018 Remaster",tag="3")
            original=row("Luminous Valley",tag="4")
            check([wrong,other,original,good],good["uri"])
            check([wrong],None,2)
            check([other],None)
            check([other,original,good],good["uri"],1)
            check([other,original],None,1)
            check([original],None,1)
            check([other,original],other["uri"],2)
            check([original],original["uri"],2)
            check([row("Luminous Valley - 2011 Remaster",name="Fictional Example Band Tribute")],None,2)
            check([row("Another Valley - 2011 Remaster")],None,2)
            check([row("Luminous Valley - 2011 Remaster",album="Live at the Arena")],None,2)
            check([row("Luminous Valley - 2011 Remaster",playable=False)],None,2)
    def test_production_records_only_actual_queries(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            state = {}
            with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[]}}) as req, \
                    patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                for attempt in range(3):
                    self.assertIsNone(sync.find_spotify_track(
                        "Fictional Example Band", "Luminous Valley - 2011 Remastered Version",
                        search_variant=attempt, matcher_state=state))
            actual = [call.kwargs["params"]["q"] for call in req.call_args_list]
            self.assertEqual(len(set(actual)), 3)
            self.assertEqual(state["v272_queries"], actual)
            self.assertTrue(actual[0].endswith("2011 remaster"))
            # Simulate a previous locator that recorded the proposed mastering
            # in diagnostic history, but did not call Search.
            state = {"queries": [actual[0]], "request_kind": "locator",
                     "v272_queries": []}
            with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[]}}) as req, \
                    patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                self.assertIsNone(sync.find_spotify_track(
                    "Fictional Example Band", "Luminous Valley - 2011 Remastered Version",
                    search_variant=1, matcher_state=state))
            req.assert_called_once()
            self.assertEqual(req.call_args.kwargs["params"]["q"], actual[0])
            self.assertEqual(state["v272_queries"], [actual[0]])

    def test_retry_registration(self):
        from v203_matcher_upgrade_requeue import applicable_rules
        self.assertIn("v316_remaster_recovery",applicable_rules("Example Band","Luminous Valley - 2011 Remastered Version"))
        self.assertNotIn("v316_remaster_recovery",applicable_rules("Example Band","Luminous Valley (Live) - 2011 Remaster"))

class Reaudit(unittest.TestCase):
    def test_validated_audit_requeues_only_one_observed_item(self):
        from v203_matcher_upgrade_requeue import release_for_matcher_upgrades
        def key(a,t): return a+"|"+t
        a,t="Synthetic Band","Luminous Valley"
        k=key(a,t)
        original={"artist":a,"title":t,"source":"radio"}
        cache={"__v51_radio_unmatched":{k:original},
               "__v203_matcher_upgrade_last_release":100,
               audit.AUDIT:{"rows":{k:{"archived":True,"status":"safe_match"}}}}
        queue=[{"artist":"Already Queued","title":"Other Song","source":"radio"}]
        kwargs=dict(active_sources=("radio",),make_key=key,
                    in_playlist=lambda a,t,keys:False,eligible=lambda a,t:True,now=101)
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key="unknown",**kwargs),(0,0))
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key=k,**kwargs),(1,0))
        self.assertEqual(queue[0]["artist"],"Already Queued")
        self.assertEqual((queue[-1]["artist"],queue[-1]["title"],queue[-1]["source"]),(a,t,"radio"))
        self.assertNotIn("uri",queue[-1])
        self.assertEqual(cache["__v203_matcher_upgrade_last_release"],100)
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key=k,**kwargs),(0,0))

    def test_verified_recovery_at_large_queue_and_legacy_duyster(self):
        from v203_matcher_upgrade_requeue import release_for_matcher_upgrades, RADIO_RETRY_MAX_TOTAL_QUEUE
        key=lambda a,t:a+"|"+t
        radio={"artist":"Fictional Band","title":"Song A","source":"radio"}
        duyster={"artist":"Fictional Band","title":"Song B"}
        a,b=key(radio["artist"],radio["title"]),key(duyster["artist"],duyster["title"])
        cache={"__v51_radio_unmatched":{a:radio},"__v50_duyster_unmatched":{b:duyster},
               audit.AUDIT:{"rows":{
                 a:{"archived":True,"status":"safe_match","last_checked_at":10},
                 b:{"archived":True,"status":"safe_match","last_checked_at":11}}}}
        queue=[{"artist":"Other","title":str(n),"source":"radio"} for n in range(RADIO_RETRY_MAX_TOTAL_QUEUE)]
        first=queue[0]
        kwargs=dict(active_sources=("radio",),make_key=key,
                    in_playlist=lambda *_:False,eligible=lambda *_:True,now=20)
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key=a,**kwargs),(1,0))
        self.assertIs(queue[0],first)
        self.assertEqual(queue[-1]["source"],"radio")
        self.assertNotIn("uri",queue[-1])
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key=b,**kwargs),(1,0))
        self.assertEqual(queue[-1]["source"],"duyster")
        self.assertEqual(cache[audit.AUDIT]["rows"][a]["recovery_consumed_at"],10)
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key=a,**kwargs),(0,0))
        # A later real failure and a fresh audit confirmation may recover again.
        queue.pop(-2)
        cache["__v51_radio_unmatched"][a]=radio
        cache[audit.AUDIT]["rows"][a]["last_checked_at"]=30
        self.assertEqual(release_for_matcher_upgrades(cache,queue,set(),verified_key=a,**kwargs),(1,0))

    def test_audit_title_only_still_requires_full_identity(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
            import vuurland_sync as sync
            title="A Long Trail Under Silver Stars"
            artist="Fictional Example Band"
            candidate={"name":title,"artists":[{"name":"Unrelated Performer"}],
                       "uri":"spotify:track:synthetic","id":"synthetic",
                       "album":{"name":"Fictional Release"},"is_playable":True}
            row={"artist":artist,"title":title,"attempts":2}
            for credit,expected in (("Unrelated Performer",None),(artist,candidate["uri"])):
                candidate["artists"]=[{"name":credit}]
                with patch.object(sync,"spotify_request",return_value={"tracks":{"items":[candidate]}}) as req, \
                     patch.object(sync,"load_cache",return_value={}), redirect_stdout(StringIO()):
                    actual=audit.lookup(row,{},sync.find_spotify_track)
                self.assertEqual(actual,expected)
                req.assert_called_once()
                self.assertEqual(req.call_args.kwargs["params"]["q"],f'track:"{title}"')

    def test_once_with_source_evidence(self):
        def key(a,t): return a+"|"+t
        def row(title,source="station"):
            return {"artist":"Band","title":title,"source":source}
        items=[row(x) for x in ("First","Second","Blocked","Recovered","Luminous Valley - 2011 Remastered Version")]
        cache={"__v51_radio_unmatched":{key(x["artist"],x["title"]):x for x in items}}
        ledger=audit.register(cache,[],key)
        for k,r in ledger["rows"].items():
            r.update(attempts=3,status="no_safe_match")
        ledger["rows"]["Band|Recovered"]["status"]="safe_match"
        ledger["rows"]["Band|Stale"]={**row("Stale"),"status":"no_safe_match","attempts":3}
        allowed=lambda k,r: "Blocked" not in k
        self.assertEqual(audit.reopen_observed(ledger,cache,[],key,allowed),3)
        self.assertEqual(audit.reopen_observed(ledger,cache,[],key,allowed),0)
        self.assertEqual(ledger["rows"]["Band|First"]["attempts"],0)
        self.assertEqual(ledger["rows"]["Band|Blocked"]["status"],"no_safe_match")
        self.assertEqual(ledger["rows"]["Band|Recovered"]["status"],"safe_match")
        self.assertEqual(ledger["rows"]["Band|Stale"]["status"],"no_safe_match")
        for _ in range(audit.EVERY-1):
            self.assertIsNone(audit.choose(ledger,allowed))
        _,r=audit.choose(ledger,allowed)
        self.assertIn("Remastered",r["title"])
        audit.finish(r,None,{})
        for _ in range(audit.EVERY-1): self.assertIsNone(audit.choose(ledger,allowed))
        self.assertEqual(audit.choose(ledger,allowed)[0],"Band|First")
        self.assertEqual(len(cache["__v51_radio_unmatched"]),5)

if __name__=="__main__":
    unittest.main()
