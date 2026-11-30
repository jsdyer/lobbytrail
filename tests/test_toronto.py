import json
from pathlib import Path
import unittest


class TorontoSnapshot(unittest.TestCase):
    def test_registration_timelines_match_the_published_counts(self):
        folder = Path(__file__).resolve().parents[1]/'data/toronto'
        index = json.loads((folder/'index.json').read_bytes())
        registrations = {r[0]:r for r in index['cases']}
        self.assertEqual(len(registrations),len(index['cases']))
        seen=set()
        total=0
        for shard in folder.glob('*.json'):
            if shard.stem=='index':
                continue
            for identifier,entries in json.loads(shard.read_bytes()).items():
                self.assertNotIn(identifier,seen)
                seen.add(identifier)
                r=registrations[identifier]
                self.assertEqual(sum(r[6].values()),len(entries))
                self.assertEqual(entries[0][0] if entries else '',r[7])
                self.assertEqual(int(identifier[2:])%64,int(shard.stem))
                total+=len(entries)
        self.assertEqual(seen,set(registrations))
        self.assertEqual(total,index['count'])
