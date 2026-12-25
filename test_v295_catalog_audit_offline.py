import unittest
import v295_catalog_audit as v

class AuditTests(unittest.TestCase):
    def test_registration_and_slot(self):
        cache={"__v51_radio_unmatched":{"a":{"artist":"A","title":"One","source":"radio"}}}
        queue=[{"artist":"A","title":"One","_v270_retry":True},{"artist":"B","title":"Two","_v34_search_variant":1},{"artist":"C","title":"Fresh"}]
        ledger=v.register(cache,queue,lambda a,t:a+"|"+t)
        self.assertEqual(len(ledger["rows"]),2)
        for _ in range(v.EVERY - 1): self.assertIsNone(v.choose(ledger))
        k,row=v.choose(ledger)
        self.assertEqual(k,"A|One")
        v.finish(row,None,{"reason":"no_results"})
        for _ in range(v.EVERY - 1): self.assertIsNone(v.choose(ledger))
        self.assertEqual(v.choose(ledger)[0],"B|Two")
        self.assertEqual(len(queue),3)
    def test_finish(self):
        r={"attempts":0,"status":"pending"}
        for _ in range(3): v.finish(r,None,{})
        self.assertEqual(r["status"],"no_safe_match")
        r={"attempts":0,"status":"pending","archived":True}
        v.finish(r,"spotify:track:example",{"selected":{"name":"One"}})
        self.assertTrue(v.verified_retry({v.AUDIT:{"rows":{"a":r}}},"a"))
    def test_lookup(self):
        calls=[]
        state={}
        def fake(a,t,**kwargs):
            calls.append((a,t,kwargs))
            return "spotify:track:example"
        self.assertEqual(v.lookup({"artist":"A","title":"T","attempts":1},state,fake),"spotify:track:example")
        self.assertEqual(calls,[("A","T",{"search_variant":1,"matcher_state":state})])
    def test_album_query(self):
        self.assertIn("In The Reins",v.album_query({},"Calexico/Iron & Wine","Sixteen, Maybe Less",{},1))
        item={"name":"Track","artists":[{"name":"Other"}],"album":{"name":"Album"}}
        c={"__v269_replay":{"artist|track":{"items":[item]}}}
        self.assertIsNone(v.album_query(c,"Artist","Track",{},2))
        item["artists"][0]["name"]="Artist"
        self.assertIn("Album",v.album_query(c,"Artist","Track",{},2))
        item["is_playable"]=False
        self.assertIsNone(v.album_query(c,"Artist","Track",{},2))

    def test_continuous_backoff_and_no_stale_rows(self):
        key=lambda a,t:a+"|"+t
        miss={"artist":"Fictional Band","title":"A Long Trail Under Stars","source":"station"}
        k=key(miss["artist"],miss["title"])
        cache={"__v51_radio_unmatched":{k:miss}}
        ledger=v.register(cache,[],key)
        row=ledger["rows"][k]
        self.assertEqual(v.reopen_observed(ledger,cache,[],key,lambda *_:True,now=1),0)
        for t in (10,20,30):
            v.finish(row,None,{"reason":"no_results"},now=t)
        due=30+v.RECHECK_SECONDS
        self.assertEqual(row["next_review_at"],due)
        self.assertEqual(v.reopen_observed(ledger,cache,[],key,lambda *_:True,now=due-1),0)
        self.assertEqual(v.reopen_observed(ledger,cache,[],key,lambda *_:True,now=due),1)
        self.assertEqual(row["attempts"],0)
        self.assertEqual(row["review_cycle"],1)
        for t in (due+1,due+2,due+3):
            v.finish(row,None,{},now=t)
        self.assertEqual(row["next_review_at"],due+3+2*v.RECHECK_SECONDS)
        self.assertEqual(cache["__v51_radio_unmatched"],{k:miss})
        cache["__v51_radio_unmatched"].clear()
        v.register(cache,[],key)
        self.assertFalse(row["observed"])
        self.assertIsNone(v.choose(ledger))

    def test_followup_lane_is_not_starved(self):
        ledger={"slots":0,"rows":{}}
        older={"title":"Older","status":"pending","attempts":1,"last_checked_at":1}
        ledger["rows"]["older"]=older
        selected=[]
        for slot in range(v.EVERY*3):
            ledger["rows"]["new"+str(slot)]={"title":"New","status":"pending","attempts":0}
            item=v.choose(ledger)
            if item:
                selected.append(item[0])
                v.finish(item[1],None,{},now=100+slot)
        self.assertEqual(len(selected),3)
        self.assertEqual(selected[-1],"older")

    def test_audit_search_only_rescue_and_minimal_state(self):
        title="A Long Trail Under Stars"
        state={"v295_continuous_audit":True,"v272_queries":[]}
        self.assertEqual(v.album_query({},"Fictional Band",title,state,2),'track:"A Long Trail Under Stars"')
        self.assertIsNone(v.album_query({},"Fictional Band",title,{},2))
        self.assertIsNone(v.album_query({},"Fictional Band",title+" (Live)",state,2))
        state["v272_queries"].append('track:"A Long Trail Under Stars"')
        self.assertIsNone(v.album_query({},"Fictional Band",title,state,2))
        row={"attempts":0,"status":"pending","archived":True}
        v.finish(row,"spotify:track:synthetic",{"selected":{"name":"Synthetic"},"replay_items":[{"id":"test"}]},now=10)
        self.assertEqual(row["status"],"safe_match")
        for field in ("uri","album","catalog_title","catalog_artists","candidates"):
            self.assertNotIn(field,row)

    def test_recovered_then_reparked(self):
        key=lambda a,t:a+"|"+t
        item={"artist":"Band","title":"Test","source":"station","failed_at":11}
        cache={"__v51_radio_unmatched":{"Band|Test":item}}
        ledger=v.register(cache,[],key)
        row=ledger["rows"]["Band|Test"]
        v.finish(row,"spotify:track:synthetic",{},now=10)
        row["recovery_consumed_at"]=10
        self.assertEqual(v.reopen_observed(ledger,cache,[],key,lambda *_:True,now=11),0)
        self.assertEqual(v.reopen_observed(ledger,cache,[],key,lambda *_:True,now=10+v.RECHECK_SECONDS),1)
        self.assertEqual(row["status"],"pending")

if __name__=="__main__":
    unittest.main()
