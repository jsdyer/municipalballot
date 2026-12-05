import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import refresh


class ElectionTests(unittest.TestCase):
    def test_source_discovery(self):
        version=dict(versionNumber=7,versionMinorNumber=1,versionState='RELEASED',license=dict(name='CC0 1.0'),
                     files=[dict(dataFile=dict(id=999,filename='elec.tab',contentType='text/tab-separated-values'))])
        source=dict(data=dict(persistentUrl=refresh.SOURCE,latestVersion=version))
        self.assertEqual(refresh.release(source),((7,1),999))
        version['license']['name']='Changed'
        with self.assertRaises(ValueError):refresh.release(source)
        with self.assertRaises(ValueError):refresh.national(b'missing\tfields\n',{})

    def test_local_overlap(self):
        places=json.loads((ROOT/'sources/places.json').read_text())
        data=json.loads((ROOT/'sources/municipal.json').read_text())
        local=refresh.municipal(data,places)
        same=dict(local['5915001',2026,'mayor'])
        self.assertEqual(len(refresh.combine([same],local)),len(local))
        same['candidates']=same['candidates'][:1]
        with self.assertRaises(ValueError):refresh.combine([same],local)
        data[0]['races'][0]['seats']=2
        with self.assertRaises(ValueError):refresh.municipal(data,places)

    def test_distinct_langley_results(self):
        catalog=json.loads((ROOT/'web/data/index.json').read_text())
        group=next(g for g in catalog['groups'] if g['code']=='BC:Langley')
        rows=json.loads((ROOT/'web/data'/group['file']).read_text())
        for year,totals in [(2022,[2434,10911]),(2026,[3753,18302])]:
            results=[r for r in rows if r['year']==year and r['office'].lower()=='mayor']
            self.assertEqual(len(results),2)
            self.assertEqual(sorted(c['votes'] for r in results for c in r['candidates'] if c['elected']),totals)
        self.assertEqual(sum(len(r['candidates']) for r in rows if r['year']==2026),60)
