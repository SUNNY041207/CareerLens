"""Local, append-only job revisions. The bundled DuckDB is always read-only."""
from contextlib import contextmanager
from datetime import date,datetime,timedelta,timezone
from functools import wraps,lru_cache
import json
from pathlib import Path
import secrets
import tempfile
import threading
import time
import duckdb
from fastapi import APIRouter,Depends,HTTPException,UploadFile,Form
from pydantic import BaseModel

import business
import radar_versions as feeds
import job_files as files
from scripts.skills import extract

ROOT=Path(__file__).resolve().parent
ZONE=timezone(timedelta(hours=8))
router=APIRouter(prefix='/api/me/data')


class RWLock:
    """Readers share the DuckDB catalog; version writes take it exclusively."""
    def __init__(self):
        self._cond=threading.Condition()
        self._readers=0
        self._writer=None
        self._waiting=0
        self._local=threading.local()

    def acquire_read(self):
        depth=getattr(self._local,'read_depth',0)
        if depth:
            self._local.read_depth=depth+1
            return
        with self._cond:
            while self._writer is not None or self._waiting:
                self._cond.wait()
            self._readers+=1
        self._local.read_depth=1

    def release_read(self):
        depth=getattr(self._local,'read_depth',0)
        if depth>1:
            self._local.read_depth=depth-1
            return
        self._local.read_depth=0
        with self._cond:
            self._readers-=1
            if not self._readers:
                self._cond.notify_all()

    @contextmanager
    def read(self):
        if getattr(self._local,'write_depth',0):
            yield
            return
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()

    def acquire_write(self):
        depth=getattr(self._local,'write_depth',0)
        if depth:
            self._local.write_depth=depth+1
            return
        if getattr(self._local,'read_depth',0):
            raise RuntimeError('Cannot upgrade a catalog read lock to a write lock')
        with self._cond:
            self._waiting+=1
            try:
                while self._writer is not None or self._readers:
                    self._cond.wait()
                self._writer=threading.get_ident()
            finally:
                self._waiting-=1
        self._local.write_depth=1

    def release_write(self):
        depth=getattr(self._local,'write_depth',0)
        if depth>1:
            self._local.write_depth=depth-1
            return
        self._local.write_depth=0
        with self._cond:
            self._writer=None
            self._cond.notify_all()

    @contextmanager
    def write(self):
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()

    def __enter__(self):
        self.acquire_write()
        return self

    def __exit__(self,*exc):
        self.release_write()


lock=RWLock()


def today():
    return datetime.now(ZONE).date().isoformat()


def open_catalog(path):
    db=duckdb.connect(str(path))
    baseline=str(ROOT/'data/processed/career.duckdb').replace("'","''")
    db.execute(f"ATTACH '{baseline}' AS frozen (READ_ONLY)")
    db.execute("SET TimeZone='UTC'")
    db.execute((ROOT/'sql/updates.sql').read_text(encoding='utf8'))
    name=feeds.current(db)
    if name and name not in feeds.available():
        with transaction(db):
            activate(db,0)
            db.execute('UPDATE settings SET auto_source=NULL,auto_owner=NULL')
            event(db,None,'恢复基础版',0,'缺少快照文件 '+name)
        name=None
    feeds.views(db,feeds.attach(db,name))
    return db


def admin(uid=Depends(business.current)):
    if not business.is_owner(uid):
        raise HTTPException(403,'仅本机数据管理员可修改公共岗位库')
    return uid


@contextmanager
def transaction(db):
    db.execute('BEGIN')
    try:
        yield
        db.execute('COMMIT')
    except BaseException:
        db.execute('ROLLBACK')
        raise


def records(db,sql,args=()):
    cursor=db.execute(sql,args)
    fields=[d[0] for d in cursor.description]
    return [dict(zip(fields,row)) for row in cursor.fetchall()]


def load_json(db,table,items,columns):
    if not items:
        return
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)/'delta.jsonl'
        with tmp.open('w',encoding='utf8') as stream:
            for item in items:
                stream.write(json.dumps(item,ensure_ascii=False)+'\n')
        # Supply all types explicitly, including numeric-looking job titles.
        db.read_json(str(tmp),format='newline_delimited',columns=columns).insert_into(table)


def event(db,uid,action,version,message,digest=None):
    db.execute("""INSERT INTO update_events(actor,action,release_id,message,digest)
                  VALUES (?,?,?,?,?)""",[uid,action,version,message,digest])


def activate(db,target):
    # Older branches remain addressable after rolling back and importing again.
    db.execute('DELETE FROM selected')
    db.execute("""INSERT INTO selected
        WITH RECURSIVE lineage(id,parent) AS (
            SELECT id,parent FROM releases WHERE id=?
            UNION ALL SELECT r.id,r.parent FROM releases r JOIN lineage l ON r.id=l.parent
        ) SELECT job_id,max(batch) FROM changes JOIN lineage ON batch=lineage.id GROUP BY job_id""",[target])
    db.execute('UPDATE settings SET active=?,revision=revision+1',[target])


def base_duplicates(db,candidates):
    if not candidates:
        return set()
    db.execute("""CREATE TEMP TABLE incoming(job_id VARCHAR,title VARCHAR,company VARCHAR,
               cities VARCHAR[],recruit_type VARCHAR,job_url VARCHAR)""")
    load_json(db,'incoming',candidates,{'job_id':'VARCHAR','title':'VARCHAR','company':'VARCHAR',
        'cities':'VARCHAR[]','recruit_type':'VARCHAR','job_url':'VARCHAR'})
    result=db.execute("""SELECT i.job_id FROM incoming i JOIN base_search b
          ON lower(i.title)=lower(b.title) AND lower(i.company)=lower(b.company)
          AND i.recruit_type=b.recruit_type AND i.cities=b.cities
          UNION SELECT i.job_id FROM incoming i JOIN base_snapshot b ON i.job_url=b.job_url
          WHERE i.job_url<>'' AND b.source='radar'""").fetchall()
    db.execute('DROP TABLE incoming')
    return {r[0] for r in result}


def validate_source(source):
    name=' '.join(source.split())
    if not 1<=len(name)<=60 or name.casefold() in {'radar','job radar','boss'}:
        raise ValueError('请填写 1 至 60 字的来源名称，不能使用内置来源名称')
    return name


class Catalog:
    def __init__(self,path):
        self.db=open_catalog(path)
        self.inbox=Path(path).parent/'inbox'
        self.preview=None
        self.revision=self.db.execute('SELECT revision FROM settings').fetchone()[0]

    def cached(self,size=64):
        def wrap(fn):
            @lru_cache(maxsize=size)
            def run(revision,*args,**kwargs):
                return fn(*args,**kwargs)
            @wraps(fn)
            def wrapped(*args,**kwargs):
                return run(self.revision,*args,**kwargs)
            return wrapped
        return wrap

    def plan(self,db,filename,raw,source,observed,mapping):
        source=validate_source(source)
        head,asof,revision=db.execute('SELECT * FROM current_release').fetchone()
        observed=files.day(observed) or today()
        if observed<asof.isoformat() or observed>max(today(),asof.isoformat()):
            raise ValueError('观测日不能早于当前版本或晚于今天')
        headers,mapping,rows=files.parse(filename,raw,mapping)
        result=dict(headers=headers,mapping=mapping,source=source,filename=filename,
                    observed=observed,digest=files.digest(raw),parent=head,revision=revision)
        if not all(mapping[k] for k in files.DEFAULTS):
            return dict(result,needs_mapping=True),[]
        counts=dict(total=len(rows),added=0,updated=0,closed=0,duplicate=0,invalid=0,without_text=0)
        problems=[]
        def reject(n,reason,key='invalid'):
            counts[key]+=1
            if len(problems)<100:
                problems.append(dict(row=n,reason=reason))
        unique={}
        for n,row in rows:
            try:
                job=files.normalize(row,source,observed)
            except ValueError as exc:
                reject(n,str(exc))
                continue
            key=job['job_id']
            if key in unique:
                reject(n,'文件内编号重复，保留首条有效记录','duplicate')
                continue
            unique[key]=(n,job)
        existing={k:(fp,closed) for k,fp,closed in db.execute(
            'SELECT job_id,fingerprint,closed FROM imports').fetchall()}
        signatures={sig:k for sig,k in db.execute('SELECT signature,job_id FROM imports WHERE NOT closed').fetchall()}
        urls={url:k for url,k in db.execute("SELECT job_url,job_id FROM imports WHERE NOT closed AND job_url<>''").fetchall()}
        base=base_duplicates(db,[job for n,job in unique.values() if not job['closed']])
        accepted=[]
        for k,(n,job) in unique.items():
            prev=existing.get(k)
            if job['closed'] and not prev:
                reject(n,'没有找到同来源的已导入岗位，不能关闭')
                continue
            if prev and (prev[0]==job['fingerprint'] or (prev[1] and job['closed'])):
                reject(n,'与当前版本相同','duplicate')
                continue
            if not job['closed']:
                if k in base or signatures.get(job['signature'],k)!=k or urls.get(job['job_url'],k)!=k:
                    reject(n,'已有相同链接或同公司、岗位、城市和招聘类型','duplicate')
                    continue
                signatures[job['signature']]=k
                if job['job_url']:
                    urls[job['job_url']]=k
            action='closed' if job['closed'] else 'updated' if prev else 'added'
            counts[action]+=1
            if not job['closed'] and not (job['description'] or job['requirements']):
                counts['without_text']+=1
            job['action']=action
            accepted.append(job)
        expiring=db.execute("""SELECT count(*) FROM search_jobs WHERE apply_end<?::DATE
                     AND NOT list_contains(?::VARCHAR[],job_id)""",[observed,[j['job_id'] for j in accepted]]).fetchone()[0]
        counts['expiring']=expiring
        examples=[{k:j[k] for k in ('job_id','title','company','cities','recruit_type','action')} for j in accepted[:6]]
        return dict(result,summary=counts,issues=problems,examples=examples),accepted

    def publish(self,db,plan,jobs,uid,auto_stamp=None):
        if not jobs and not plan.get('feed'):
            raise HTTPException(422,'无可提交的变更')
        if plan['revision']!=self.revision:
            raise HTTPException(409,'版本已变化，请重新预览')
        old=feeds.current(db)
        name=plan['filename'] if plan.get('feed') else old
        if name!=old:
            alias=feeds.attach(db,name)
        with transaction(db):
            batch=db.execute('SELECT max(id)+1 FROM releases').fetchone()[0]
            db.execute("""INSERT INTO releases(id,parent,source,filename,digest,observed,actor,summary,mapping,issues)
                         VALUES (?,?,?,?,?,?,?,?,?,?)""",
                       [batch,plan['parent'],plan['source'],plan['filename'],plan['digest'],plan['observed'],
                        uid,*[json.dumps(plan[k],ensure_ascii=False) for k in ('summary','mapping','issues')]])
            quotes=[]
            for job in jobs:
                hits=extract(job['requirements'],job['description']) if not job['closed'] else {}
                job.update(batch=batch,skills=sorted(hits))
                for skill,(kind,evidence) in hits.items():
                    quotes.append(dict(batch=batch,job_id=job['job_id'],skill=skill,requirement=kind,evidence=evidence))
            for table,items in [('changes',jobs),('evidence_log',quotes)]:
                columns={r[0]:r[1] for r in db.execute('DESCRIBE '+table).fetchall()}
                load_json(db,table,items,columns)
            if name:
                db.execute('INSERT INTO feed_map VALUES (?,?)',[batch,name])
            if name!=old:
                feeds.views(db,alias)
            activate(db,batch)
            action='快照发布' if plan.get('feed') else '自动导入' if auto_stamp else '手动导入'
            event(db,uid,action,batch,plan['filename'],auto_stamp or plan['digest'])
        self.revision+=1
        self.preview=None
        return {'id':batch,'summary':plan['summary']}


business.initialize()
catalog=Catalog(business.HOME/'updates.duckdb')


@router.get('')
def status(uid=Depends(admin)):
    with lock.read(),catalog.db.cursor() as db:
        head=records(db,'SELECT * FROM current_release')[0]
        history=records(db,"""SELECT id,parent,source,filename,observed,imported::VARCHAR AS imported,
                         digest,summary,issues FROM releases ORDER BY id DESC""")
        for r in history:
            r['summary']=json.loads(r['summary'])
            r['issues']=json.loads(r['issues'] or '[]')
        events=records(db,"""SELECT at_time::VARCHAR AS at_time,action,release_id,message
                              FROM update_events ORDER BY at_time DESC LIMIT 30""")
        auto=db.execute('SELECT auto_source FROM settings').fetchone()[0]
        return dict(**head,available=feeds.available(),feed=feeds.current(db),history=history,events=events,auto=auto,inbox=str(catalog.inbox),today=today())


@router.post('/preview')
def preview(file:UploadFile,source:str=Form(...),observed:str=Form(''),mapping:str=Form('{}'),uid=Depends(admin)):
    filename=Path(file.filename or '').name
    try:
        fields=json.loads(mapping)
        if not isinstance(fields,dict) or not all(isinstance(v,str) for v in fields.values()):
            raise ValueError('请检查字段映射')
        with lock,catalog.db.cursor() as db:
            catalog.preview=None
            plan,jobs=catalog.plan(db,filename,file.file.read(files.LIMIT+1),source,observed,fields)
            if jobs:
                plan['token']=secrets.token_urlsafe(24)
                catalog.preview=(uid,time.monotonic()+900,plan,jobs)
            return plan
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


class Submit(BaseModel):
    token:str


@router.post('/commit')
def commit(body:Submit,uid=Depends(admin)):
    with lock,catalog.db.cursor() as db:
        p=catalog.preview
        if not p or p[0]!=uid or time.monotonic()>p[1] or p[2]['token']!=body.token:
            raise HTTPException(409,'预览已失效，请重新校验文件')
        return catalog.publish(db,p[2],p[3],uid)


class Switch(BaseModel):
    id:int
    revision:int


@router.post('/switch')
def switch(body:Switch,uid=Depends(admin)):
    with lock,catalog.db.cursor() as db:
        if body.revision!=catalog.revision:
            raise HTTPException(409,'版本已变化，请刷新后重试')
        if not db.execute('SELECT id FROM releases WHERE id=?',[body.id]).fetchone():
            raise HTTPException(404,'目标版本不存在')
        row=db.execute('SELECT filename FROM feed_map WHERE id=?',[body.id]).fetchone()
        try:
            alias=feeds.attach(db,row[0] if row else None)
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from exc
        with transaction(db):
            feeds.views(db,alias)
            activate(db,body.id)
            db.execute('UPDATE settings SET auto_source=NULL,auto_owner=NULL')
            event(db,uid,'切换版本',body.id,'自动导入已暂停')
        catalog.revision+=1
        catalog.preview=None
        return {'id':body.id}


class RadarFile(BaseModel):
    filename:str


@router.post('/radar-preview')
def radar_preview(body:RadarFile,uid=Depends(admin)):
    with lock,catalog.db.cursor() as db:
        try:
            plan=feeds.prepare(db,body.filename)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        plan['token']=secrets.token_urlsafe(24)
        catalog.preview=(uid,time.monotonic()+900,plan,[])
        return plan


download_lock=threading.Lock()


@router.post('/radar-fetch')
def radar_fetch(uid=Depends(admin)):
    from scripts import radar_feed
    if not download_lock.acquire(blocking=False):
        raise HTTPException(409,'已有快照下载任务正在运行')
    try:
        stamp,path,manifest=radar_feed.latest()
        if stamp>today():
            raise ValueError('Unexpected future release')
        result=radar_feed.build(stamp,manifest)
        with lock,catalog.db.cursor() as db:
            event(db,uid,'快照就绪',db.execute('SELECT active FROM settings').fetchone()[0],result.name)
        return {'filename':result.name}
    except Exception as exc:
        with lock,catalog.db.cursor() as db:
            event(db,uid,'快照获取失败',db.execute('SELECT active FROM settings').fetchone()[0],type(exc).__name__)
        raise HTTPException(503,'下载、校验或构建失败，当前版本保持不变。请检查网络与磁盘空间。') from exc
    finally:
        download_lock.release()
