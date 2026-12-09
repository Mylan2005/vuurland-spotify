import unittest
import v296_owner_volume4 as v
import v274_playlist_source as old

class Handoff(unittest.TestCase):
    def test_existing_volume(self):
        c={"__vuurland_active_volume":3,"__vuurland_active_playlist_count":9950,
           "__playlist_uris":["historical"],"__playlist_keys":["removed"],"__playlist_isrcs":["OLD"]}
        calls=[]
        def req(method,path,params):
            self.assertEqual(method,"GET")
            pid=path.split("/")[2]
            off=params["offset"]
            total=10000 if pid==old.VOLUME3 else 122
            calls.append((pid,off))
            return {"total":total,"items":[{"item":{"uri":"spotify:track:"+str((0 if pid==old.VOLUME3 else 20000)+i).zfill(22),"name":str(i),"external_ids":{"isrc":str(i)}}} for i in range(off,min(off+50,total))]}
        while not v.prepare(c,req,lambda t:{t["name"]},lambda _:None):
            self.assertEqual(c["__vuurland_active_volume"],3)
            self.assertLess(len(calls),30)
        self.assertEqual(calls[0],(old.VOLUME3,9352))
        self.assertEqual(calls[-3:],[(v.VOLUME4,0),(v.VOLUME4,50),(v.VOLUME4,100)])
        self.assertEqual(c["__vuurland_active_volume"],4)
        self.assertEqual(c["__vuurland_active_playlist_id"],v.VOLUME4)
        self.assertEqual(c["__vuurland_active_playlist_count"],122)
        self.assertEqual(len(c["__playlist_uris"]),771)
        self.assertIn("historical",c["__playlist_uris"])
        self.assertIn("removed",c["__playlist_keys"])
        n=len(calls)
        self.assertTrue(v.prepare(c,req,lambda t:[],lambda _:None))
        self.assertEqual(len(calls),n)
    def test_conflict(self):
        with self.assertRaises(RuntimeError):
            v.prepare({"__vuurland_volume_playlists":{"4":"wrong"}},None,None,None)
    def test_restart(self):
        c={"__vuurland_active_volume":3,"__vuurland_active_playlist_count":9300}
        def req(method,path,params):return {"total":10000,"items":[{}]*50}
        self.assertFalse(v.prepare(c,req,lambda _:[],lambda _:None))
        self.assertEqual(c[v.STATE]["offset"],9350)

if __name__=="__main__":
    unittest.main()
