import unittest
from fastapi.testclient import TestClient
from test_context import api
from clustering import analyse


class ClusterTests(unittest.TestCase):
    def test_small_and_identical(self):
        self.assertEqual(analyse([])['runs'], [])
        jobs = [dict(skills=['a', 'b', 'c'], company='x', job_id=str(i)) for i in range(10)]
        self.assertIsNone(analyse(jobs)['best'])

    def test_known_groups(self):
        jobs = [dict(job_id=str(i), company=str(i//2), skills=list('abc' if i < 10 else 'def'))
                for i in range(20)]
        result = analyse(jobs)
        self.assertEqual(result, analyse(jobs))
        self.assertEqual(result['best'], 2)
        run = result['runs'][0]
        self.assertAlmostEqual(run['score'], 1)
        for group in run['groups']:
            self.assertEqual(group['n'], 10)
            self.assertEqual(group['pair'], 10)
            self.assertEqual(len({j['company'] for j in group['examples']}), 3)
            self.assertEqual(len({j['job_id'] for j in group['audit']}), 5)
            self.assertAlmostEqual(group['terms'][0]['base'], .5)
            self.assertEqual(group['terms'][0]['rate'], 1)

    def test_active_jobs(self):
        response = TestClient(api.app).get('/api/clusters').raise_for_status().json()
        n = api.rows("""select count(*) n from search_jobs join skill_profiles using(job_id)
                        where len(skills)>=3""")[0]['n']
        self.assertEqual(response['n'], n)
        runs = response['runs']
        ks = [r['k'] for r in runs]
        skipped = [s['k'] for s in response['skipped']]
        self.assertTrue(runs)
        self.assertEqual(ks, sorted(set(ks)))
        self.assertFalse(set(ks) & set(skipped))
        expected = set(range(2, min(8, n - 1, response['distinct']) + 1))
        self.assertEqual(set(ks) | set(skipped), expected)
        self.assertTrue(all(s['reason'] for s in response['skipped']))
        self.assertEqual(max(runs, key=lambda r:r['score'])['k'], response['best'])
        for r in runs:
            self.assertEqual(sum(g['n'] for g in r['groups']), n)
            self.assertEqual(len(r['groups']), r['k'])
            self.assertTrue(-1 <= r['score'] <= 1)
            self.assertTrue(all(t['rate'] > t['base'] for g in r['groups'] for t in g['terms']))
