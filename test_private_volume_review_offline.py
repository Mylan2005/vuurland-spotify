"""Synthetic-only tests for the private four-volume reviewer."""
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from scripts.private_volume_review import outside_repo, ROOT, review, safe

class PrivateVolumeReview(unittest.TestCase):
    def test_complete_local_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            inputs = []
            for i in range(4):
                p = base / f"vol{i+1}.csv"
                p.write_text("Artist Name(s);Track Name\nDe La Soul;Synthetic\nSampha;Synthetic\nUnknown Atmospheric Artist;Synthetic\n;Missing\n", encoding="utf-8")
                inputs.append(p)
            originals = [p.read_bytes() for p in inputs]
            out = base / "reports"
            subprocess.run([sys.executable, str(ROOT / "scripts/private_volume_review.py"),
                            *map(str, inputs), "--out", str(out)], check=True,
                           capture_output=True, text=True)
            data = json.loads((out / "summary.json").read_text())
            self.assertEqual(data["total"], {"total": 16, "policy_candidate": 4,
                              "not_flagged": 8, "incomplete": 4})
            for i in range(1,5):
                with (out / f"vol{i}_all.csv").open(encoding="utf-8-sig", newline="") as f:
                    rows = list(csv.DictReader(f))
                self.assertEqual(len(rows), 4)
                self.assertEqual(rows[0]["status"], "verwijderkandidaat")
                self.assertEqual(rows[1]["status"], "niet gemarkeerd")
            self.assertEqual([p.read_bytes() for p in inputs], originals)
            result = subprocess.run([sys.executable, str(ROOT / "scripts/private_volume_review.py"),
                                     *map(str, inputs), "--out", str(out)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
    def test_private_paths_and_formula_safety(self):
        with self.assertRaises(ValueError):
            outside_repo(ROOT / "private.csv")
        self.assertEqual(safe(" =2+2"), "' =2+2")
        self.assertEqual(safe("normal"), "normal")

if __name__ == "__main__":
    unittest.main()
