from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from office_mix import office_mix, read_office_years


class OfficeRoleChart(unittest.TestCase):
    def test_counts_source_rows_and_preserves_missing_years_and_roles(self):
        cases = [['SM1'], ['SM65']]
        labels = ['', 'Member of Council', 'New role & title']
        rows = {
            'SM1': [['2022-04-01', 0, 0, 1, 0]] * 2 + [['2024-01-02', 0, 0, 0, 0]],
            'SM65': [['2022-04-02', 0, 0, 1, 0], ['2024-05-02', 0, 0, 2, 0]],
            'SM129': [['2023-01-01', 0, 0, 1, 0]],
        }
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / '1.json').write_text(json.dumps(rows))
            years, examples = read_office_years(folder, cases, labels)
            self.assertEqual(years[2022], Counter({'Member of Council': 3}))
            self.assertEqual(years[2024], Counter({'Unspecified role': 1, 'New role & title': 1}))
            self.assertEqual(examples[(2022, 'Member of Council')], ('2022-04-02', 'SM65'))
            html = office_mix(folder, cases, labels, '2024-06-15', 'Toronto transit lobbying', 'Transit / TTC')
            self.assertIn('2023, 0 dated entries', html)
            self.assertIn('data-default="2022"', html)
            self.assertIn('New role &amp; title', html)
            self.assertIn('day=2022-04-02&amp;role=Member+of+Council', html)
            self.assertIn('No dated communication entries', office_mix(folder, [], [], '2024-06-15', 'Example', 'Other'))


if __name__ == '__main__':
    unittest.main()
