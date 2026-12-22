import unittest
from fastapi.testclient import TestClient

from test_context import api


class InsightsTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(api.app)

    def test_overview(self):
        d=self.client.get('/api/overview').raise_for_status().json()
        self.assertEqual(d['total'],301546)
        self.assertEqual(d['employers'],2261)
        self.assertEqual(sum(i['n'] for i in d['kinds']),d['total'])
        self.assertEqual(sum(i['n'] for i in d['degrees']),d['educated'])
        self.assertEqual(d['descriptions'],293659)

    def test_drilldown(self):
        params={'kind':'intern','city':'深圳','skill':'Python'}
        d=self.client.get('/api/overview',params=params).raise_for_status().json()
        self.assertGreater(d['total'],0)
        self.assertEqual(self.client.get('/api/jobs',params=params).json()['total'],d['total'])
        self.assertEqual(sum(r['n'] for r in d['degrees']),d['educated'])
        for group,field in [('skills','alsoSkill'),('cities','alsoCity')]:
            for row in d[group]:
                filtered=self.client.get('/api/jobs',params={**params,field:row['label']}).json()
                self.assertEqual(filtered['total'],row['n'],(field,row['label']))
        for group,field in [('roles','role'),('degrees','degree'),('kinds','kind')]:
            for row in d[group]:
                filtered=self.client.get('/api/jobs',params={**params,field:row['label']}).json()
                self.assertEqual(filtered['total'],row['n'],(field,row['label']))
        self.assertEqual(self.client.get('/api/overview?city=invalid').json()['skills'],[])

    def test_degree_buckets_cover_all_spellings(self):
        raw={r['education']:r['n'] for r in api.rows("select education,count(*) n from search_jobs group by education") if r['education']}
        prefixes={'本科':('本科','大学本科'),'硕士':('硕士',),'博士':('博士',),'大专':('大专','专科')}
        expected={label:sum(n for value,n in raw.items() if value.startswith(values)) for label,values in prefixes.items()}
        expected['其他']=sum(n for value,n in raw.items() if not value.startswith(tuple(p for values in prefixes.values() for p in values)))
        d=self.client.get('/api/overview').raise_for_status().json()
        self.assertEqual({r['label']:r['n'] for r in d['degrees']},expected)
        self.assertEqual(sum(r['n'] for r in d['degrees']),d['educated'])
        for label,n in expected.items():
            self.assertEqual(self.client.get('/api/overview',params={'degree':label}).json()['total'],n,label)
            self.assertEqual(self.client.get('/api/jobs',params={'degree':label}).json()['total'],n,label)

    def test_featured(self):
        for kind in ('campus','intern','social'):
            rows=self.client.get('/api/featured',params={'kind':kind}).raise_for_status().json()
            self.assertEqual(len(rows),8)
            self.assertEqual(len(set(r['company'] for r in rows)),8)
            ids='|'.join(r['job_id'] for r in rows)
            found=self.client.get('/api/jobs',params={'kind':kind,'saved':ids}).json()
            self.assertEqual(found['total'],8)

