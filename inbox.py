"""An opt-in local folder, checked only during the desktop app lifespan."""
import asyncio
from contextlib import asynccontextmanager
import logging
import time

from fastapi import Depends,HTTPException
from pydantic import BaseModel

import business
import job_files
import updates


class Auto(BaseModel):
    source:str=''


@updates.router.put('/auto')
def configure(config:Auto,uid=Depends(updates.admin)):
    try:
        source=updates.validate_source(config.source) if config.source else None
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    store=updates.catalog
    with updates.lock,store.db.cursor() as db,updates.transaction(db):
        if source:
            store.inbox.mkdir(parents=True,exist_ok=True)
        db.execute('UPDATE settings SET auto_source=?,auto_owner=?',[source,uid if source else None])
        updates.event(db,uid,'启动自动导入' if source else '暂停自动导入',
                      db.execute('SELECT active FROM settings').fetchone()[0],source or '不再扫描文件夹')
    return {'enabled':bool(source)}


def scan():
    store=updates.catalog
    with updates.lock,store.db.cursor() as db:
        if store.preview and time.monotonic()>=store.preview[1]:
            store.preview=None
        source,uid=db.execute('SELECT auto_source,auto_owner FROM settings').fetchone()
        if not source or not business.is_owner(uid) or not store.inbox.is_dir():
            return 0
        files=[]
        for path in store.inbox.iterdir():
            if path.is_symlink() or not path.is_file() or path.name.startswith(('.','~')):
                continue
            if path.suffix.lower() in ('.csv','.xlsx','.json','.jsonl'):
                files.append((path.stat().st_mtime,path))
        handled=0
        for modified,path in sorted(files):
            if modified>time.time()-10 or handled>=5:
                continue
            size=path.stat().st_size
            if size>job_files.LIMIT:
                stamp=job_files.digest(str((path.name,size,modified)))
                raw=None
            else:
                with path.open('rb') as f:
                    raw=f.read(job_files.LIMIT+1)
                if path.stat().st_mtime!=modified or len(raw)!=size:
                    continue
                stamp=job_files.digest(raw)
            stamp=job_files.digest('inbox:'+source.casefold()+':'+stamp)
            if db.execute('SELECT 1 FROM update_events WHERE digest=? LIMIT 1',[stamp]).fetchone():
                continue
            handled+=1
            head,asof,_=db.execute('SELECT * FROM current_release').fetchone()
            try:
                if raw is None:
                    raise ValueError('超过 12 MB')
                plan,jobs=store.plan(db,path.name,raw,source,max(updates.today(),asof.isoformat()),{})
                if plan.get('needs_mapping'):
                    raise ValueError('必填列无法自动识别')
                if plan['summary']['invalid'] or plan['summary']['closed']:
                    raise ValueError('含异常行或关闭操作，请手动核对')
                if not jobs:
                    updates.event(db,uid,'跳过重复',head,path.name,stamp)
                    continue
                store.publish(db,plan,jobs,uid,auto_stamp=stamp)
            except ValueError as exc:
                updates.event(db,uid,'需要复核',head,f'{path.name} · {exc}',stamp)
            except Exception:
                logging.exception('Automatic import failed')
                updates.event(db,uid,'导入失败',head,path.name+' · 请手动复核',stamp)
        return handled


@updates.router.post('/scan')
def scan_now(uid=Depends(updates.admin)):
    return {'processed':scan()}


@asynccontextmanager
async def lifespan(app):
    stop=asyncio.Event()
    async def monitor():
        while not stop.is_set():
            try:
                await asyncio.to_thread(scan)
            except Exception:
                logging.exception('Inbox scan failed')
            try:
                await asyncio.wait_for(stop.wait(),timeout=60)
            except asyncio.TimeoutError:
                pass
    task=asyncio.create_task(monitor())
    try:
        yield
    finally:
        stop.set()
        await task

