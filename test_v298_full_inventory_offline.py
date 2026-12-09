import unittest
import v298_full_inventory as v
import v274_playlist_source as old

class Inventory(unittest.TestCase):
    def test_full_scan_and_restart(self):
        c={"__vuurland_active_volume":3,"__vuurland_active_playlist_count":10001,
           "__playlist_uris":["historical"],"__playlist_keys":["removed"],"__playlist_isrcs":["OLD"],
           "__v296_owner_vol4_handoff":{"complete":True}}
        calls=[]
        def req(method,path,params):
            self.assertEqual(method,"GET")
            pid=path.split("/")[2]
            off=params["offset"]
            total=10001 if pid==old.VOLUME3 else 122
            calls.append((pid,off))
            return {"total":total,"items":[{"item":{"uri":"spotify:track:"+str((0 if pid==old.VOLUME3 else 20000)+i).zfill(22),"name":f"{pid}:{i}","external_ids":{"isrc":str(i)}}} for i in range(off,min(off+50,total))]}
        for n in range(204):
            finished=v.prepare(c,req,lambda t:{t["name"]},lambda _:None)
            self.assertEqual(finished,n==203)
            if not finished:self.assertEqual(c["__vuurland_active_volume"],3)
        self.assertEqual(calls[0],(old.VOLUME3,0))
        self.assertEqual(calls[200],(old.VOLUME3,10000))
        self.assertEqual(calls[-3:],[(v.VOLUME4,0),(v.VOLUME4,50),(v.VOLUME4,100)])
        self.assertEqual(c[v.STATE]["totals"],{"3":10001,"4":122})
        self.assertEqual(c["__vuurland_active_volume"],4)
        self.assertEqual(c["__vuurland_active_playlist_count"],122)
        self.assertEqual(len(c["__playlist_uris"]),10124)
        self.assertIn("historical",c["__playlist_uris"])
        self.assertIn("removed",c["__playlist_keys"])
        self.assertIn("OLD",c["__playlist_isrcs"])
        self.assertTrue(v.prepare(c,req,lambda t:[],lambda _:None))
        self.assertEqual(len(calls),204)
    def test_changed_total(self):
        c={v.STATE:{"phase":4,"offset":50,"total":122,"totals":{"3":10001}}}
        def req(method,path,params):return {"total":123,"items":[{}]*50}
        self.assertFalse(v.prepare(c,req,lambda _:[],lambda _:None))
        self.assertEqual(c[v.STATE]["offset"],0)
        self.assertNotIn("total",c[v.STATE])
    def test_conflict(self):
        with self.assertRaises(RuntimeError):
            v.prepare({"__vuurland_volume_playlists":{"4":"wrong"}},None,None,None)

if __name__=="__main__":
    unittest.main()
