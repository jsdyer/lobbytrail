"""Subject coverage counts communication reports once, including missing links."""
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build


class SubjectCoverageTests(unittest.TestCase):
    def test_partial_links_across_registry_change(self):
        index = {"reports": 4, "buckets": 2, "sourceDate": "2025-01-12"}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            build.write(root / "data/0.json", {"20": [
                ["2024-09-30", 1, [], [0]], ["2024-10-02", 2, [], []]]})
            build.write(root / "data/1.json", {"21": [
                ["2024-10-01", 3, [], [0, 1]], ["2025-01-10", 4, [], []]]})
            self.assertIn("1 of 3 reports", build.subject_coverage(root, index))
            with (root / "subject-coverage.csv").open(newline="") as f:
                self.assertEqual(list(csv.reader(f))[1:], [
                    ["2024-09", "1", "1", "0", "2025-01-12"],
                    ["2024-10", "2", "1", "1", "2025-01-12"],
                    ["2025-01", "1", "0", "1", "2025-01-12"],
                ])
            with self.assertRaisesRegex(ValueError, "report count"):
                build.subject_coverage(root, dict(index, reports=5))
