import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from test_context import api

client = TestClient(api.app)


class PlatformTests(unittest.TestCase):
    @patch('api.httpx.Client.post')
    def test_local_review(self,post):
        key='bytedance:7697070722469284149'
        post.return_value.raise_for_status.return_value.json.return_value={'message':{'content':'ok'}}
        model='qwen3.5:4b-q4_K_M'
        api.read_job(api.ReadRequest(id=key,model=model,previous='上一份分析'))
        sent = post.call_args.kwargs['json']
        self.assertEqual(sent['model'],model)
        self.assertEqual(sent['keep_alive'],0)
        self.assertEqual(sent['messages'][-2],{'role':'assistant','content':'上一份分析'})
        self.assertIn('Python',sent['messages'][1]['content'])
        post.reset_mock()
        for params in [dict(model='not-configured'), dict(mode='cloud',previous='上一份分析')]:
            with self.assertRaises(api.HTTPException) as err:
                api.read_job(api.ReadRequest(id=key,**params))
            self.assertEqual(err.exception.status_code,400)
        post.assert_not_called()

    @patch('api.httpx.Client.get')
    def test_options_refresh_without_cloud(self,get):
        get.return_value.raise_for_status.return_value.json.return_value={'models':[]}
        self.assertEqual(api.options()['models'],[])
        get.return_value.raise_for_status.return_value.json.return_value={'models':[
            {'name':'qwen3.5:9b-q4_K_M'}, {'name':'qwen3.5:4b-q4_K_M'}, {'name':'other'}]}
        opts=api.options()
        self.assertEqual(opts['models'],['qwen3.5:4b-q4_K_M'])
        self.assertEqual(opts['local'],opts['models'][0])
    def test_body_search(self):
        params=dict(q='Python',city='深圳',kind='intern')
        narrow=client.get('/api/jobs',params=params).json()
        wide=client.get('/api/jobs',params=dict(params,body=True)).json()
        self.assertGreater(wide['total'],narrow['total'])

    def test_filtered_search(self):
        params = dict(q='Agent', city='深圳', kind='intern', recent=True)
        result = client.get('/api/jobs', params=params).json()
        self.assertGreater(result['total'], 12)
        self.assertGreater(len({r['company'] for r in result['items']}), 1)
        for job in result['items']:
            self.assertIn('深圳',job['cities'])
            self.assertEqual('intern',job['recruit_type'])
            self.assertGreaterEqual(job['seen'],'2026-12-15')
        second = client.get('/api/jobs', params=dict(params,page=2)).json()
        self.assertFalse({r['job_id'] for r in result['items']} & {r['job_id'] for r in second['items']})
        key=result['items'][0]['job_id']
        self.assertTrue(client.get('/api/detail',params={'id':key}).json()['requirements'])
        self.assertEqual(client.get('/api/jobs',params={'saved':key}).json()['total'],1)

    def test_counts_and_empty(self):
        self.assertEqual(client.get('/api/jobs').json()['total'],301546)
        self.assertEqual(client.get('/api/jobs?saved=').json()['total'],0)
        self.assertEqual(client.get('/api/jobs?page=0').status_code,422)
        self.assertEqual(client.get('/api/detail?id=missing').status_code,404)

    def test_market(self):
        for unit,n in [('month',103621),('hour',2914),('day',3057)]:
            m=client.get('/api/market',params={'period':unit}).json()
            self.assertEqual(m['n'],n)
            self.assertLessEqual(m['p25'],m['median'])
            self.assertGreaterEqual(m['p75'],m['median'])
        self.assertIsNone(client.get('/api/market?city=missing').json()['median'])

    @patch.object(api,'CLOUD_OK',False)
    @patch('api.httpx.Client.post')
    def test_cloud_off_and_local_privacy(self,post):
        key=api.jobs(q='Agent',city='深圳',kind='intern',page=1,saved=None)['items'][0]['job_id']
        with self.assertRaises(api.HTTPException) as exc:
            api.read_job(api.ReadRequest(id=key,mode='cloud'))
        self.assertEqual(exc.exception.status_code,409)
        post.assert_not_called()
        post.return_value.raise_for_status.return_value.json.return_value={'message':{'content':'ok'}}
        self.assertEqual(api.read_job(api.ReadRequest(id=key))['answer'],'ok')
        self.assertEqual(post.call_args.args[0],'http://127.0.0.1:11434/api/chat')
        self.assertNotIn('resume',post.call_args.kwargs['json'])

if __name__=='__main__':
    unittest.main()
