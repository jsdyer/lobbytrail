from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import lda


class QuarterlyFilings(unittest.TestCase):
    def test_hold_back_the_filing_month(self):
        self.assertEqual([], list(lda.periods(date(2020, 4, 30))))
        self.assertEqual([(2020, 1)], list(lda.periods(date(2020, 5, 1))))
        self.assertEqual((2020, 3), list(lda.periods(date(2021, 1, 31)))[-1])
        self.assertEqual((2020, 4), list(lda.periods(date(2021, 2, 1)))[-1])

    def test_validate_filters_and_retain_only_count(self):
        source = {'count': 42, 'results': [{'filing_period': 'second_quarter', 'filing_year': 2022,
                                            'filing_type': 'Q2Y', 'client': 'unused'}]}
        self.assertEqual(42, lda.count_of(source, 2022, 2, 'Q2Y'))
        for args in [(2023, 2, 'Q2Y'), (2022, 1, 'Q2Y'), (2022, 2, 'Q2')]:
            with self.assertRaises(ValueError):
                lda.count_of(source, *args)
        with self.assertRaises(ValueError):
            lda.Reader('')

    def test_failure_preserves_last_complete_batch(self):
        now = datetime(2020, 5, 1, tzinfo=timezone.utc)
        with TemporaryDirectory() as folder:
            output = Path(folder) / 'snapshot.json'
            lda.collect(lambda task: 8, now, output)
            before = output.read_text()
            with self.assertRaises(ValueError):
                lda.collect(lambda task: 0 if task[-1] == 'amendments' else 2, now, output)
            self.assertEqual(before, output.read_text())
            empty = json.loads(before)
            empty['quarters'][0]['client'] = 1
            with self.assertRaises(ValueError):
                lda.validate(empty)

    def test_current_snapshot(self):
        lda.validate(json.loads(lda.OUTPUT.read_text()))
