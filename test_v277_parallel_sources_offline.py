"""Offline regression: parallel read-only source polling, error isolation, source order."""
import threading
import requests
import vuurland_sync as sync
import v275_post_rock_nation as post

def test_parallel():
    barrier = threading.Barrier(2, timeout=5)
    plays = post.Plays([(123, 42, "Artist", "Track")])
    def first():
        barrier.wait()
        assert sync._v277_live_poll.active
        return plays
    def second():
        barrier.wait()
        raise requests.ConnectionError("offline test")
    rows = sync.v277_fetch_sources({"a": ("A", first, "a"), "b": ("B", second, "b")}, ("a", "b"))
    assert [row["id"] for row in rows] == ["a", "b"]
    assert rows[0]["tracks"] is plays
    assert rows[1]["tracks"] == []
    assert all(row["poll_seconds"] >= 0 for row in rows)
    assert not getattr(sync._v277_live_poll, "active", False)

def test_live_timeout():
    from unittest.mock import patch
    with patch.object(sync.requests, "get", side_effect=requests.Timeout("offline test")) as get:
        rows = sync.v277_fetch_sources({"a": ("A", lambda: sync.v145_fetch_radiobox_response("https://example.invalid", "A") or [], "a")}, ("a",))
        assert rows[0]["tracks"] == []
        assert get.call_count == 1
        assert get.call_args.kwargs["timeout"] == (4, 8)

if __name__ == "__main__":
    test_parallel()
    test_live_timeout()
    print("v277 parallel bronpoll en foutisolatie OK")
