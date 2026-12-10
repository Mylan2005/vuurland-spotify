import os
import unittest
from unittest.mock import patch
from pathlib import Path
import v305_spotify_quota as q

class Response:
    def __init__(self,body):
        self.body=body
        self.text=""
    def json(self):
        return self.body

class QuotaTests(unittest.TestCase):
    def test_distinguish(self):
        self.assertTrue(q.is_quota_error(Response({"error":{"reason":"QUOTA_EXCEEDED"}})))
        self.assertFalse(q.is_quota_error(Response({"error":{"status":429}})))
    def test_never_auto_retry(self):
        c={}
        hold=q.record(c,120,now=100)
        self.assertTrue(q.blocked(c,now=50000,acknowledgement=""))
        self.assertTrue(q.blocked(c,now=101,acknowledgement=hold["id"]))
        self.assertFalse(q.blocked(c,now=222,acknowledgement=hold["id"]))
        next_hold=q.record(c,120,now=1000)
        self.assertNotEqual(hold["id"],next_hold["id"])
        self.assertTrue(q.blocked(c,now=99999,acknowledgement=hold["id"]))
    def test_stale_cache(self):
        disk={}
        q.record(disk,60,now=50)
        stale={}
        q.record(stale,60,now=1)
        q.preserve(stale,disk)
        self.assertEqual(stale[q.KEY],disk[q.KEY])
        q.preserve(stale,{})
        self.assertTrue(q.blocked(stale,now=900,acknowledgement=""))
    def test_no_hold_and_environment(self):
        self.assertFalse(q.blocked({},now=1,acknowledgement=""))
        c={}
        hold=q.record(c,1,now=1)
        with patch.dict(os.environ,{q.RELEASE_ENV:hold["id"]}):
            self.assertFalse(q.blocked(c,now=3))
    def test_runtime_wiring(self):
        s=Path("vuurland_sync.py").read_text()
        self.assertIn("v305.preserve(cache, persisted)",s)
        self.assertIn("v305.record(cache, wait)",s)
        self.assertGreaterEqual(s.count("if v305.blocked(cache):"),2)
        self.assertIn("SPOTIFY_SEARCH_HTTP_LIMIT = 1",s)
        self.assertIn("max_additions_per_round = 1",s)
        w=Path(".github/workflows/vuurland.yml").read_text()
        self.assertIn("vars.VUURLAND_SPOTIFY_QUOTA_RELEASE",w)
        b=Path(".github/workflows/vuurland-v205-lifetime-backup.yml").read_text()
        self.assertIn("github.event.repository.private == true",b)
        self.assertIn("VUURLAND_ALLOW_STATE_BACKUP",b)

if __name__=="__main__":
    unittest.main()
