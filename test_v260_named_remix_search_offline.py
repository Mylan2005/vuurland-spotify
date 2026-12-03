"""v260 offline regression: named-remix search rescue, no unsafe approvals."""
from pathlib import Path
import unittest
import ast
import symtable
from v260_named_remix_search import original_search_hint as hint
from v243_remix_fallback import safe_remix_original_fallback as allowed


class RemixRescueTests(unittest.TestCase):
    def test_requested_mr_little_jeans(self):
        self.assertEqual(
            hint("Mr. Little Jeans", "Oh Sailor (Strange Talk Remix)", "Mr Little Jeans"),
            'Mr Little Jeans "Oh Sailor"',
        )
        self.assertEqual(
            hint("Sunday Girl", "Love U More (RAC Mix)", "Sunday Girl"),
            'Sunday Girl "Love U More"',
        )

    def test_original_mix(self):
        self.assertEqual(hint("Mike Mago & Dragonette", "Secret Stash (Original Mix)", "Mike Mago & Dragonette"), 'Mike Mago & Dragonette "Secret Stash"')

    def test_no_broad_remix_or_unrelated_version_rescues(self):
        for title in (
            "Oh Sailor", "Oh Sailor (Remix)", "Oh Sailor (Live)",
            "Oh Sailor (Acoustic)", "Oh Sailor (Studio Version)",
            "Oh Sailor (Album Mix)", "Oh Sailor (Original Remix)",
            "Oh Sailor (Radio Mix)", "Oh Sailor (Club Mix)",
            "Oh Sailor (Extended Mix)", "Oh Sailor (Strange Talk Remix) Extra",
            "A (RAC Remix)",
        ):
            self.assertIsNone(hint("Mr Little Jeans", title, "Mr Little Jeans"), title)

    def test_still_forbidden_on_first_search_and_wrong_version(self):
        args = dict(requested_version="remix", candidate_version=None,
                    primary_artist_exact=True, all_credits_present=True,
                    requested_base="oh sailor", candidate_base="Oh Sailor")
        self.assertFalse(allowed(**args, search_variant=0))
        self.assertTrue(allowed(**args, search_variant=1))
        self.assertFalse(allowed(**{**args, "candidate_version":"live"}, search_variant=1))
        self.assertFalse(allowed(**{**args, "candidate_base":"Another song"}, search_variant=1))
        self.assertFalse(allowed(**{**args, "primary_artist_exact":False}, search_variant=1))

    def test_locator_fallback_cannot_leave_search_hint_unbound(self):
        # A previously attempted locator may be cleared after the initial
        # query block; its later remix rescue must still resolve the helper.
        source=Path("vuurland_sync.py").read_text(encoding="utf-8")
        table=symtable.symtable(source, "vuurland_sync.py", "exec")
        matcher=next(child for child in table.get_children() if child.get_name()=="find_spotify_track")
        symbol=matcher.lookup("original_search_hint")
        self.assertTrue(symbol.is_global())
        self.assertFalse(symbol.is_local())
        tree=ast.parse(source)
        self.assertTrue(any(isinstance(node, ast.ImportFrom) and node.module=="v260_named_remix_search" and any(alias.name=="original_search_hint" for alias in node.names) for node in tree.body))

    def test_source_wiring_without_more_searches(self):
        source=Path("vuurland_sync.py").read_text(encoding="utf-8")
        self.assertIn("from v260_named_remix_search import original_search_hint", source)
        self.assertIn("_v260_hint = original_search_hint(artist, title, spotify_search_artist)", source)
        self.assertIn("if search_variant >= 1:", source)
        self.assertIn("SPOTIFY_SEARCH_HTTP_LIMIT = 1", source)
        self.assertIn("safe_remix_original_fallback(", source)
        self.assertIn("max_additions_per_round = 1", source)


if __name__=="__main__":
    unittest.main()
