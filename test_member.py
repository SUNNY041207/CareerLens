import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from test_context import api
import business

HEADERS={'X-CareerLens':'1'}
CREDS=dict(username='测试账号',password='temporary-pass')
PROFILE=dict(city='深圳',target='Agent',kind='intern',resume='用 Python 和 LangChain 开发 RAG 智能体。测试保密文本')
KEY='bytedance:7697070722469284149'


class MemberTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        mock=patch.object(business,'STORE',Path(folder.name)/'personal.sqlite3')
        mock.start()
        self.addCleanup(mock.stop)
        business.initialize()
        self.c=TestClient(api.app,headers=HEADERS)
        self.c.post('/api/me/account/register',json=CREDS).raise_for_status()

    def other(self):
        other=TestClient(api.app,headers=HEADERS)
        other.post('/api/me/account/register',json=dict(CREDS,username='另外用户')).raise_for_status()
        return other

    def test_backup(self):
        self.c.put('/api/me/profile',json=PROFILE).raise_for_status()
        subprocess.run([sys.executable,str(business.BASE/'scripts/backup.py')],check=True,
                        env={**os.environ,'CAREERLENS_HOME':str(business.STORE.parent)},capture_output=True)
        path=next((business.STORE.parent/'backups').glob('*.sqlite3'))
        with patch.object(business,'STORE',path),business.connect() as db:
            self.assertEqual(db.execute('SELECT resume FROM profiles').fetchone()[0],PROFILE['resume'])
            self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],0)

    def test_health(self):
        health=self.c.get('/api/health').json()
        self.assertEqual((health['raw'],health['searchable'],health['skill_records']),(490305,301546,334504))
        self.assertEqual(health['schema_version'],1)

    def test_access(self):
        self.assertEqual(TestClient(api.app).post('/api/me/logout').status_code,403)
        self.assertEqual(TestClient(api.app,headers=HEADERS).put('/api/me/profile',json=PROFILE).status_code,401)
        self.assertEqual(self.c.post('/api/me/account/register',json=CREDS).status_code,409)
        self.assertEqual(self.c.get('/api/me').headers['cache-control'],'no-store')
        cookie=self.c.cookies.get(business.COOKIE)
        self.c.post('/api/me/logout').raise_for_status()
        self.c.cookies.set(business.COOKIE,cookie)
        self.assertIsNone(self.c.get('/api/me').json()['user'])
        self.assertEqual(self.c.post('/api/me/account/login',json=dict(CREDS,password='incorrect')).status_code,401)
        with business.connect() as db:
            self.assertTrue(db.execute('select password_hash from users').fetchone()[0].startswith('$argon2id$'))

    def test_persistence_and_events(self):
        c=self.c
        c.put('/api/me/profile',json=PROFILE).raise_for_status()
        self.assertEqual(c.post('/api/me/track',json={'job_id':'not-a-job'}).status_code,404)
        for stage in ('收藏','已投递','已投递','面试'):
            c.post('/api/me/track',json=dict(job_id=KEY,stage=stage,note='note')).raise_for_status()
        other=self.other()
        other.delete('/api/me/track',params={'id':KEY}).raise_for_status()
        self.assertEqual(other.get('/api/me').json()['jobs'],[])
        self.assertIsNone(other.get('/api/me').json()['profile'])
        c.post('/api/me/logout').raise_for_status()
        business.initialize()
        c.post('/api/me/account/login',json=CREDS).raise_for_status()
        me=c.get('/api/me').json()
        self.assertEqual(me['profile'],PROFILE)
        self.assertEqual([e['stage'] for e in me['jobs'][0]['events']],['收藏','已投递','面试'])
        c.delete('/api/me/track',params={'id':KEY}).raise_for_status()
        with business.connect() as db:
            self.assertFalse(db.execute('select * from application_events').fetchall())
            self.assertEqual(db.execute('pragma integrity_check').fetchone()[0],'ok')

    def test_parse(self):
        def parse(name,data):
            return self.c.post('/api/me/parse',files={'file':(name,data)})
        doc=Document()
        doc.add_table(1,1).cell(0,0).text='技能 SQL'
        data=io.BytesIO()
        doc.save(data)
        self.assertIn('技能 SQL',parse('test.docx',data.getvalue()).json()['text'])
        self.assertEqual(parse('test.txt','项目经历'.encode()).json()['text'],'项目经历')
        self.assertEqual(parse('test.doc',b'abc').status_code,415)
        self.assertEqual(parse('test.pdf',b'badfile').status_code,422)
        self.assertEqual(parse('test.txt',b'x'*(5*1024**2+1)).status_code,413)
        self.assertIsNone(self.c.get('/api/me').json()['profile'])

    def test_results_and_privacy(self):
        data=self.c.post('/api/me/recommend',json=PROFILE).raise_for_status().json()
        self.assertGreater(len(data['items']),0)
        self.assertNotIn('测试保密文本',str(data))
        for j in data['items']:
            self.assertIn('深圳',j['cities'])
            self.assertEqual(j['recruit_type'],'intern')
            d=api.detail(j['job_id'])
            for quote in j['quotes'].values():
                self.assertIn(quote,(d['requirements'] or '')+(d['description'] or ''))
        path='/api/me/reports/'+str(data['id'])
        self.assertEqual(self.c.get(path).json(),data)
        other=self.other()
        self.assertEqual(other.get(path).status_code,404)
        q=api.Question(report_id=data['id'],question='准备什么？')
        with patch('api.httpx.Client.post') as post:
            post.return_value.raise_for_status.return_value.json.return_value={'message':{'content':'依据[1]'}}
            with self.assertRaises(api.HTTPException):
                api.ask(q,uid=2)
            post.assert_not_called()
            api.ask(q,uid=1)
            api.ask(q,uid=1)
            sent=post.call_args.kwargs['json']
            self.assertIn('依据[1]',str(sent['messages']))
            self.assertNotIn('测试保密文本',str(sent))
            self.assertEqual(sent['keep_alive'],0)
        self.assertEqual(len(self.c.get(path).json()['turns']),2)
        self.c.delete('/api/me/profile').raise_for_status()
        self.assertEqual(self.c.get(path).status_code,404)
        with business.connect() as db:
            self.assertFalse(db.execute('select * from report_turns').fetchall())

    def test_removed_job_tracking_and_ask(self):
        title=api.detail(KEY)['title']
        self.c.post('/api/me/track',json=dict(job_id=KEY,stage='收藏')).raise_for_status()
        with patch.object(api,'rows',return_value=[]):
            self.assertEqual(self.c.post('/api/me/track',json={'job_id':'not-a-job'}).status_code,404)
            self.c.post('/api/me/track',json=dict(job_id=KEY,stage='面试',note='线下')).raise_for_status()
        saved=self.c.get('/api/me').json()['jobs'][0]
        self.assertEqual((saved['stage'],saved['note'],saved['title']),('面试','线下',title))
        data=self.c.post('/api/me/recommend',json=PROFILE).raise_for_status().json()
        self.assertGreater(len(data['items']),1)
        missing=data['items'][0]['job_id']
        real=api.detail_row
        with patch.object(api,'detail_row',side_effect=lambda jid: None if jid==missing else real(jid)), \
             patch('api.httpx.Client.post') as post:
            post.return_value.raise_for_status.return_value.json.return_value={'message':{'content':'依据[1]'}}
            api.ask(api.Question(report_id=data['id'],question='准备什么？'),uid=1)
            system=post.call_args.kwargs['json']['messages'][0]['content']
            self.assertIn('报告岗位已不在当前数据版本',system)
            self.assertNotIn(data['items'][0]['company']+' · '+data['items'][0]['title']+'。',system)
        with patch.object(api,'detail_row',return_value=None), patch('api.httpx.Client.post') as post:
            with self.assertRaises(api.HTTPException) as cm:
                api.ask(api.Question(report_id=data['id'],question='再问一次'),uid=1)
            self.assertEqual(cm.exception.status_code,409)
            post.assert_not_called()

    def test_skill_distribution(self):
        r=self.c.get('/api/jobs',params={'analysis':True,'q':'Agent','city':'深圳','kind':'intern'}).json()
        self.assertGreater(r['n'],12)
        self.assertGreater(r['groups'][0]['count'],12)
        self.assertTrue(r['groups'][0]['hits'][0]['evidence'])
        empty=self.c.get('/api/jobs',params={'analysis':True,'city':'不存在的地区'}).json()
        self.assertEqual(empty,{'n':0,'employers':0,'groups':[]})


