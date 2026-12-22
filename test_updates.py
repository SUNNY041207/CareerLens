import io
import json
import os
import time
import unittest
from unittest.mock import patch

import openpyxl
from fastapi.testclient import TestClient
from test_context import api
import updates
import job_files

ROW={'岗位编号':'J1','岗位名称':'测试湖仓开发','招聘类型':'实习','公司':'测试岗位数据企业',
     '工作城市':'深圳市,深圳,杭州','任职要求':'熟练掌握 Python 和 SQL'}
BASE='2026-12-21'


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(api.app,headers={'X-CareerLens':'1'})
        self.client.post('/api/me/account/register',json={'username':'data_owner','password':'test-12345'}).raise_for_status()
        self.addCleanup(self.reset)

    def reset(self):
        self.switch(0)
        with api.business.connect() as db:
            db.execute("DELETE FROM users WHERE username IN ('data_owner','second')")
        updates.catalog.preview=None

    def preview(self,items,day=BASE):
        return self.client.post('/api/me/data/preview',files={'file':('test.json',json.dumps(items))},
            data={'source':'本地测试','observed':day}).raise_for_status().json()

    def commit(self,plan):
        return self.client.post('/api/me/data/commit',json={'token':plan['token']})

    def switch(self,target):
        return self.client.post('/api/me/data/switch',json={'id':target,'revision':updates.catalog.revision}).raise_for_status()

    def test_workflow(self):
        c=self.client
        initial=api.health()['searchable']
        self.assertEqual(api.overview(city='深圳',kind='intern',skill='Python')['total'],555)
        plan=self.preview([ROW,ROW,dict(ROW,岗位名称='')])
        self.assertEqual(plan['summary']['invalid'],1)
        self.assertEqual(plan['summary']['duplicate'],1)
        self.assertEqual(initial,api.health()['searchable'])
        key=plan['examples'][0]['job_id']
        batch=self.commit(plan).raise_for_status().json()['id']
        self.assertEqual(self.commit(plan).status_code,409)
        self.assertEqual(api.health()['searchable'],initial+1)
        self.assertEqual(api.overview(city='深圳',kind='intern',skill='Python')['total'],556)
        self.assertEqual(api.detail(key)['source'],'本地测试')
        self.assertEqual(c.get('/api/jobs',params={'q':'测试湖仓开发','skill':'SQL','body':True}).json()['total'],1)
        self.assertEqual(c.post('/api/me/track',json={'job_id':key}).status_code,200)
        self.assertEqual(self.preview([ROW])['summary']['duplicate'],1)
        plan=self.preview([dict(ROW,岗位名称='湖仓升级',任职要求='Java')])
        self.assertEqual(plan['summary']['updated'],1)
        second=self.commit(plan).raise_for_status().json()['id']
        self.assertEqual(api.detail(key)['skills'],['Java'])
        self.commit(self.preview([dict(ROW,状态='关闭')])).raise_for_status()
        self.assertEqual(api.health()['searchable'],initial)
        self.switch(batch)
        self.assertIn('SQL',api.detail(key)['skills'])
        self.switch(0)
        self.assertEqual(api.health()['searchable'],initial)
        self.assertEqual(c.get('/api/me').json()['jobs'][0]['job_id'],key)
        self.commit(self.preview([dict(ROW,岗位编号='J2',岗位名称='另一个分支')])).raise_for_status()
        self.assertEqual(c.get('/api/jobs',params={'saved':key}).json()['total'],0)
        self.switch(second)
        self.assertEqual(api.detail(key)['title'],'湖仓升级')

    def test_mapping_permission_and_formats(self):
        c=self.client
        url='/api/me/data/preview'
        other=TestClient(api.app,headers={'X-CareerLens':'1'})
        self.assertEqual(other.get('/api/me/data').status_code,401)
        other.post('/api/me/account/register',json={'username':'second','password':'test-12345'}).raise_for_status()
        self.assertEqual(other.get('/api/me/data').status_code,403)
        self.assertEqual(other.post('/api/me/data/switch',json={'id':0,'revision':0}).status_code,403)
        file=('sample.csv','职位文本,公司,城市,类型\n测试工程师,示例甲,上海,实习'.encode('gb18030'))
        data={'source':'导入测试','observed':BASE}
        res=c.post(url,data=data,files={'file':file}).json()
        self.assertTrue(res['needs_mapping'])
        data['mapping']=json.dumps({'title':'职位文本'})
        res=c.post(url,data=data,files={'file':file}).json()
        self.assertEqual(res['summary']['added'],1)
        wb=openpyxl.Workbook()
        wb.active.append(list(ROW.keys()))
        wb.active.append(list(ROW.values()))
        b=io.BytesIO()
        wb.save(b)
        self.assertEqual(len(job_files.parse('sample.xlsx',b.getvalue(),{})[-1]),1)
        self.assertEqual(len(job_files.parse('t.jsonl',json.dumps(ROW).encode(),{})[-1]),1)
        self.assertEqual(c.post(url,data=data,files={'file':('wrong.xlsx',b'bad')}).status_code,422)

    def test_atomic_failure_and_expiry(self):
        plan=self.preview([dict(ROW,截止日期='2026-12-20'),ROW,dict(ROW,岗位链接='javascript:alert(1)')])
        self.assertEqual(plan['summary']['invalid'],2)
        before=api.rows('select count(*) n from releases')
        with patch('updates.activate',side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError):
                updates.commit(updates.Submit(token=plan['token']),uid=1)
        self.assertEqual(before,api.rows('select count(*) n from releases'))
        self.assertEqual(api.health()['batch'],0)
        if updates.today()>BASE:
            later=self.preview([ROW],updates.today())
            self.commit(later).raise_for_status()
            self.assertEqual(api.health()['searchable'],301547-later['summary']['expiring'])

    def test_feed_switch(self):
        import radar_versions
        name='2026-12-22-088f72b6a6baa42edae9.duckdb'
        if name not in radar_versions.available():
            self.skipTest('Optional 2026-12-22 snapshot unavailable')
        c=self.client
        prefix='/api/me/data/'
        self.assertEqual(c.post(prefix+'radar-preview',json={'filename':'../career.duckdb'}).status_code,422)
        plan=c.post(prefix+'radar-preview',json={'filename':name}).raise_for_status().json()
        self.assertEqual(plan['summary']['added'],950)
        self.assertEqual(plan['summary']['closed'],184)
        self.assertEqual(api.health()['batch'],0)
        before=api.market()['n']
        new=self.commit(plan).raise_for_status().json()['id']
        self.assertEqual(api.health()['searchable'],302312)
        self.assertEqual(api.market()['n'],before)
        self.assertEqual(api.overview(city='深圳')['total'],22925)
        local=self.commit(self.preview([ROW],'2026-12-22')).raise_for_status().json()['id']
        self.assertEqual(api.health()['searchable'],302313)
        self.switch(0)
        self.assertEqual(api.health()['searchable'],301546)
        self.switch(local)
        self.assertEqual(api.health()['searchable'],302313)
        self.switch(new)
        self.assertEqual(api.health()['additions'],0)

    def test_reopen_catalog(self):
        import tempfile
        import pathlib
        with tempfile.TemporaryDirectory() as folder:
            path=pathlib.Path(folder)/'temporary.duckdb'
            store=updates.Catalog(path)
            with store.db.cursor() as db:
                plan,jobs=store.plan(db,'item.json',json.dumps([ROW]).encode(),'自建数据',BASE,{})
                store.publish(db,plan,jobs,1)
            store.db.close()
            with updates.open_catalog(path) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM search_jobs').fetchone()[0],301547)
                self.assertEqual(db.execute('SELECT count(*) FROM imports').fetchone()[0],1)

    def test_track_removed_job(self):
        c=self.client
        plan=self.preview([ROW])
        self.commit(plan).raise_for_status()
        key=plan['examples'][0]['job_id']
        c.post('/api/me/track',json={'job_id':key,'stage':'收藏'}).raise_for_status()
        self.switch(0)
        self.assertEqual(c.get('/api/jobs',params={'saved':key}).json()['total'],0)
        c.post('/api/me/track',json={'job_id':key,'stage':'面试','note':'历史岗位'}).raise_for_status()
        saved=c.get('/api/me').json()['jobs'][0]
        self.assertEqual((saved['title'],saved['stage'],saved['note']),('测试湖仓开发','面试','历史岗位'))

    def test_concurrent_reads_during_publish(self):
        import threading
        plan=self.preview([ROW])
        before=api.health()['searchable']
        seen,errors=[],[]
        started=threading.Event()
        stop=threading.Event()
        def reader():
            while not stop.is_set():
                try:
                    seen.append(api.rows('select count(*) n from search_jobs')[0]['n'])
                    api.jobs(q='Python',page=1,saved=None)
                    started.set()
                except Exception as exc:
                    errors.append(repr(exc))
                    break
        threads=[threading.Thread(target=reader) for _ in range(3)]
        for t in threads:t.start()
        self.assertTrue(started.wait(5))
        self.commit(plan).raise_for_status()
        stop.set()
        for t in threads:t.join(5)
        self.assertEqual(errors,[])
        self.assertTrue(seen)
        self.assertTrue(set(seen)<={before,before+1})
        self.assertEqual(api.health()['searchable'],before+1)

    def test_auto_import(self):
        c=self.client
        c.put('/api/me/data/auto',json={'source':'收件箱'}).raise_for_status()
        for name,item in [('jobs.json',ROW),('invalid.json',dict(ROW,工作城市=''))]:
            path=updates.catalog.inbox/name
            path.write_text(json.dumps([item]),encoding='utf8')
            os.utime(path,(time.time()-60,time.time()-60))
        self.assertEqual(c.post('/api/me/data/scan').json()['processed'],2)
        self.assertEqual(c.post('/api/me/data/scan').json()['processed'],0)
        self.assertEqual(api.health()['additions'],1)
        self.switch(0)
        self.assertFalse(c.get('/api/me/data').json()['auto'])

