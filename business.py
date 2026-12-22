"""Local user data. The analytics database can be replaced independently."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import io
import json
import os
import secrets
import sqlite3
import time
import zipfile
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field, field_validator

BASE = Path(__file__).resolve().parent
HOME = Path(os.getenv('CAREERLENS_HOME') or Path(os.getenv('LOCALAPPDATA') or Path.home()/'.local/share')/'CareerLens')
STORE = HOME/'personal.sqlite3'
COOKIE = 'careerlens_session'
TTL = 7*86400
HASHER = PasswordHasher()
router = APIRouter(prefix='/api/me')


@contextmanager
def connect():
    conn=sqlite3.connect(STORE, timeout=10)
    conn.row_factory=sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize():
    STORE.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with connect() as db:
        if db.execute('PRAGMA user_version').fetchone()[0] > 1:
            raise RuntimeError('Newer personal database schema')
        db.executescript((BASE/'sql/business.sql').read_text(encoding='utf8'))


def token(request):
    return sha256(request.cookies.get(COOKIE,'').encode()).hexdigest()


def viewer(request: Request):
    with connect() as db:
        user=db.execute("""SELECT u.id,u.username FROM sessions s JOIN users u ON u.id=s.user_id
            WHERE s.digest=? AND expires>?""",(token(request),int(time.time()))).fetchone()
        return dict(user) if user else None


def is_owner(uid):
    with connect() as db:
        return db.execute('SELECT min(id) FROM users').fetchone()[0]==uid


def current(user=Depends(viewer)):
    if not user:
        raise HTTPException(401,'请先登录本机账号')
    return user['id']


class Credentials(BaseModel):
    username: str = Field(min_length=2,max_length=32)
    password: str = Field(min_length=8,max_length=128)

    @field_validator('username')
    @classmethod
    def username_ok(cls,v):
        if not v.replace('-','').replace('_','').isalnum():
            raise ValueError('用户名仅可使用中文、字母、数字、横线和下划线')
        return v


@router.post('/account/{action}')
def account(action: Literal['register','login'], creds: Credentials, request: Request, response: Response):
    with connect() as db:
        if action=='register':
            try:
                uid=db.execute("INSERT INTO users(username,password_hash) VALUES(?,?)",
                    (creds.username,HASHER.hash(creds.password))).lastrowid
            except sqlite3.IntegrityError:
                raise HTTPException(409,'用户名已注册')
        else:
            row=db.execute('SELECT * FROM users WHERE username=?',(creds.username,)).fetchone()
            try:
                if row is None or not HASHER.verify(row['password_hash'],creds.password):
                    raise HTTPException(401,'用户名或密码不正确')
            except VerifyMismatchError:
                raise HTTPException(401,'用户名或密码不正确')
            uid=row['id']
        db.execute('DELETE FROM sessions WHERE digest=? OR expires<=?',(token(request),int(time.time())))
        session=secrets.token_urlsafe(32)
        db.execute('INSERT INTO sessions VALUES(?,?,?)',
                   (sha256(session.encode()).hexdigest(),uid,int(time.time())+TTL))
    response.set_cookie(COOKIE,session,max_age=TTL,httponly=True,samesite='strict',
                        secure=request.url.scheme=='https')
    return {'ok': True}


@router.post('/logout')
def logout(request: Request,response: Response):
    with connect() as db:
        db.execute('DELETE FROM sessions WHERE digest=?',(token(request),))
    response.delete_cookie(COOKIE)
    return {'ok':True}


@router.get('')
def state(user=Depends(viewer)):
    if not user:
        return {'owner':False,'user':None,'jobs':[],'profile':None,'reports':[]}
    uid=user['id']
    with connect() as db:
        profile=db.execute('SELECT resume,city,kind,target FROM profiles WHERE user_id=?',(uid,)).fetchone()
        jobs=[dict(r) for r in db.execute('''SELECT job_id,title,company,stage,note,updated_at
            FROM applications WHERE user_id=? ORDER BY updated_at DESC,rowid DESC''',(uid,))]
        events={}
        for row in db.execute('SELECT job_id,stage,created_at FROM application_events WHERE user_id=? ORDER BY id',(uid,)):
            events.setdefault(row['job_id'],[]).append(dict(row))
        for job in jobs:
            job['events']=events.get(job['job_id'],[])
        reports=[dict(r) for r in db.execute('SELECT id,query,created_at FROM recommendations WHERE user_id=? ORDER BY id DESC LIMIT 20',(uid,))]
    return {'owner':is_owner(uid),'user':user['username'],'profile':dict(profile) if profile else None,'jobs':jobs,'reports':reports}


class Profile(BaseModel):
    resume: str=Field(max_length=20000)
    city: str=Field(default='',max_length=80)
    kind: Literal['','intern','campus','social']=''
    target: str=Field(default='',max_length=100)


@router.put('/profile')
def save_profile(p: Profile, uid=Depends(current)):
    if not p.resume.strip():
        raise HTTPException(422,'请填写经历或导入简历')
    with connect() as db:
        db.execute('INSERT OR REPLACE INTO profiles(user_id,resume,city,kind,target) VALUES(?,?,?,?,?)',
                   (uid,p.resume,p.city,p.kind,p.target))
    return {'ok':True}


@router.delete('/profile')
def clear_profile(uid=Depends(current)):
    with connect() as db:
        db.execute('DELETE FROM profiles WHERE user_id=?',(uid,))
        db.execute('DELETE FROM recommendations WHERE user_id=?',(uid,))
    return {'ok':True}


@router.post('/parse')
def parse_resume(file: UploadFile,uid=Depends(current)):
    data=file.file.read(5*1024**2+1)
    if len(data)>5*1024**2:
        raise HTTPException(413,'文件最大 5 MB')
    suffix=Path(file.filename or '').suffix.lower()
    try:
        stream=io.BytesIO(data)
        if suffix=='.txt':
            text=data.decode('utf-8-sig')
        elif suffix=='.pdf':
            from pypdf import PdfReader
            pdf=PdfReader(stream)
            if pdf.is_encrypted or len(pdf.pages)>12:
                raise HTTPException(422,'请提供 12 页内的未加密文字版 PDF')
            text='\n'.join(page.extract_text() or '' for page in pdf.pages)
        elif suffix=='.docx':
            from docx import Document
            with zipfile.ZipFile(stream) as z:
                if sum(f.file_size for f in z.infolist())>32*1024**2:
                    raise HTTPException(413,'文档解压后过大')
            doc=Document(stream)
            text='\n'.join([p.text for p in doc.paragraphs]+[
                ' '.join(c.text for c in r.cells) for t in doc.tables for r in t.rows])
        else:
            raise HTTPException(415,'请选择 PDF、DOCX 或 UTF-8 TXT')
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422,'文件无法读取，请改用文本粘贴')
    if not text.strip():
        raise HTTPException(422,'未提取到文字，扫描件请先转为文本')
    if len(text)>20000:
        raise HTTPException(422,'文本超过 2 万字符，请精简后再导入')
    return {'text':text.strip()}


class Entry(BaseModel):
    job_id: str = Field(min_length=1,max_length=512)
    stage: Literal['收藏','已投递','面试','已获录用','已结束']='收藏'
    note: str=Field(default='',max_length=2000)


def application(uid, job_id):
    with connect() as db:
        row=db.execute('SELECT title,company FROM applications WHERE user_id=? AND job_id=?',(uid,job_id)).fetchone()
        return dict(row) if row else None


def track(uid, entry, job):
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT stage FROM applications WHERE user_id=? AND job_id=?',(uid,entry.job_id)).fetchone()
        db.execute("""INSERT INTO applications(user_id,job_id,title,company,stage,note) VALUES(?,?,?,?,?,?)
            ON CONFLICT(user_id,job_id) DO UPDATE SET stage=excluded.stage,note=excluded.note,
            updated_at=CURRENT_TIMESTAMP""",(uid,entry.job_id,job['title'],job['company'],entry.stage,entry.note))
        if not old or old[0]!=entry.stage:
            db.execute('INSERT INTO application_events(user_id,job_id,stage) VALUES(?,?,?)',(uid,entry.job_id,entry.stage))


@router.delete('/track')
def untrack(id: str,uid=Depends(current)):
    with connect() as db:
        db.execute('DELETE FROM applications WHERE user_id=? AND job_id=?',(uid,id))
    return {'ok':True}


def save_run(uid, p, data):
    with connect() as db:
        return db.execute("INSERT INTO recommendations(user_id,query,results) VALUES(?,?,?)",
            (uid,' · '.join([p.city or '全部城市',p.target or '不限方向',
                {'intern':'实习','campus':'校招','social':'社招','':'不限类型'}[p.kind]]),
             json.dumps(data,ensure_ascii=False))).lastrowid


@router.get('/reports/{report_id}')
def report(report_id:int,uid=Depends(current)):
    with connect() as db:
        row=db.execute('SELECT results FROM recommendations WHERE id=? AND user_id=?',(report_id,uid)).fetchone()
        if not row:
            raise HTTPException(404,'未找到这份报告')
        turns=[dict(r) for r in db.execute('SELECT question,answer FROM report_turns WHERE report_id=? ORDER BY id',(report_id,))]
        return dict(json.loads(row[0]),id=report_id,turns=turns)

