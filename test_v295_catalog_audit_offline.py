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

if __name__=="__main__":
    unittest.main()
