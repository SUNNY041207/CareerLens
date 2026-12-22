"""Strict, local parsing and normalization for administrator-supplied job files."""
import csv
from datetime import date, datetime
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit
import zipfile

import openpyxl

LIMIT = 12 * 1024**2
ROWS = 20000
FIELDS = {
    'title': '岗位名称 职位名称 职位 岗位 招聘岗位 职位标题 job_title position',
    'company': '公司名称 企业名称 公司 企业 招聘单位 company_name',
    'cities': '工作城市 工作地点 城市 地区 city location',
    'recruit_type': '招聘类型 岗位类型 工作类型 类型 kind type',
    'job_id': '岗位编号 职位编号 岗位ID 职位ID id',
    'role_category': '岗位类别 职位类别 职位分类 类别 category',
    'education': '学历要求 学历 degree',
    'published_on': '发布日期 发布时间 发布日期时间 publish_at',
    'apply_end': '截止日期 截止时间 deadline',
    'description': '岗位职责 职位描述 岗位描述 职责 duty',
    'requirements': '任职要求 岗位要求 职位要求 要求 req',
    'job_url': '原始链接 岗位链接 链接 url',
    'status': '岗位状态 状态',
}
KINDS = {'实习':'intern','实习生':'intern','校招':'campus','校园招聘':'campus',
         '社会招聘':'social','社招':'social','intern':'intern','social':'social','campus':'campus'}
DEFAULTS = ['title','company','cities','recruit_type']


def digest(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode('utf8')).hexdigest()


def text(value):
    if value is None:
        return ''
    if isinstance(value,(datetime,date)):
        return value.strftime('%Y-%m-%d')
    if not isinstance(value,(str,int,float)):
        raise ValueError('字段应为文本或数字')
    return str(value).replace('\x00','').strip()


def tabular(name,raw):
    ext=Path(name).suffix.lower()
    if not raw or len(raw)>LIMIT:
        raise ValueError('只能导入非空且不超过 12 MB 的岗位文件')
    if ext=='.csv':
        try:
            content=raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            content=raw.decode('gb18030')
        yield from csv.reader(io.StringIO(content,newline=''),strict=True)
    elif ext=='.xlsx':
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(entry.file_size for entry in archive.infolist())>64*1024**2:
                raise ValueError('Excel 解压后超过 64 MB')
        book=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        try:
            sheet=book.worksheets[0]
            if (sheet.max_column or 0)>100 or (sheet.max_row or 0)>ROWS+1:
                raise ValueError('首张工作表超过 100 列或 20,000 行数据')
            yield from sheet.iter_rows(values_only=True)
        finally:
            book.close()
    elif ext in ('.json','.jsonl'):
        data=raw.decode('utf-8-sig')
        items=[json.loads(line) for line in data.splitlines() if line.strip()] if ext=='.jsonl' else json.loads(data)
        if isinstance(items,dict):
            items=items.get('jobs')
        if not isinstance(items,list) or not items or len(items)>ROWS or not all(isinstance(r,dict) for r in items):
            raise ValueError('JSON 应为不超过 20,000 条的岗位对象数组或含 jobs 数组的对象')
        names=list(dict.fromkeys(k for r in items for k in r))
        yield names
        for row in items:
            yield [row.get(k) for k in names]
    else:
        raise ValueError('支持 CSV、XLSX、JSON 和 JSONL')


def parse(name,raw,overrides):
    try:
        reader=tabular(name,raw)
        headers=[text(k) for k in next(reader)]
        if not headers or len(headers)>100 or not all(headers) or len(headers)!=len(set(headers)):
            raise ValueError('表头不可为空或重名，最多 100 列')
        columns={s.casefold():s for s in headers}
        mapping={k:next((columns[s.casefold()] for s in [k,*aliases.split()] if s.casefold() in columns),'')
                 for k,aliases in FIELDS.items()}
        for field,col in overrides.items():
            if field not in FIELDS or (col and col not in headers):
                raise ValueError('字段映射与表头不一致')
            mapping[field]=col
        used=[v for v in mapping.values() if v]
        if len(set(used))!=len(used):
            raise ValueError('原文件同一列不能映射到多个字段')
        rows=[]
        for n,row in enumerate(reader,2):
            if n>ROWS+1 or len(row)>100:
                raise ValueError('单次最多 20,000 行数据、100 列')
            if any(v is not None and v!='' for v in row):
                values=dict(zip(headers,row))
                rows.append((n,{k:values.get(col) for k,col in mapping.items()} if len(row)<=len(headers) else None))
        if not rows:
            raise ValueError('未读到岗位数据')
        return headers,mapping,rows
    except (UnicodeError,json.JSONDecodeError,csv.Error) as exc:
        raise ValueError('文件编码或数据格式无效，请检查列分隔符和 JSON 结构') from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('文件无法解析，请检查内容、格式或加密状态') from exc


def day(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value.replace('/','-')).isoformat()
    except ValueError as exc:
        raise ValueError('日期请使用 YYYY-MM-DD') from exc


def normalize(row,source,observed):
    if row is None:
        raise ValueError('字段数量超过表头')
    if isinstance(row['cities'],list):
        row['cities']=','.join(text(c) for c in row['cities'])
    r={k:text(v) for k,v in row.items()}
    if any(not r[k] for k in DEFAULTS):
        raise ValueError('岗位、公司、城市、招聘类型均必填')
    if any(len(v)>(30000 if k in ('description','requirements') else 2048 if k=='job_url' else 256)
           for k,v in r.items()):
        raise ValueError('字段过长，请精简文本')
    for k in ('title','company','education','role_category'):
        r[k]=' '.join(unicodedata.normalize('NFKC',r[k]).split()) or None
    r['recruit_type']=KINDS.get(r['recruit_type'].lower())
    if not r['recruit_type']:
        raise ValueError('招聘类型应为实习、校招或社招')
    places={re.sub(r'(?<=..)市$','',v.strip()) for v in re.split(r'[,，;；、|/]+',r['cities']) if v.strip()}
    if not places or len(places)>30 or any(len(v)>50 for v in places):
        raise ValueError('请检查城市名称与分隔符')
    r['cities']=sorted(places)
    for k in ('published_on','apply_end'):
        r[k]=day(r[k])
    if r['published_on'] and r['published_on']>observed:
        raise ValueError('发布日期晚于观测日')
    if r['apply_end'] and r['published_on'] and r['apply_end']<r['published_on']:
        raise ValueError('截止时间早于发布日期')
    status=r.pop('status').casefold()
    if status not in ('','开放','招聘中','在招','open','关闭','已关闭','下架','closed'):
        raise ValueError('岗位状态应为在招或关闭')
    r['closed']=status in ('关闭','已关闭','下架','closed')
    if not r['closed'] and r['apply_end'] and r['apply_end']<observed:
        raise ValueError('已过截止日期')
    if r['job_url']:
        u=urlsplit(r['job_url'])
        if u.scheme not in ('http','https') or not u.hostname or u.username or '\\' in r['job_url']:
            raise ValueError('岗位链接须为有效 HTTP 或 HTTPS 地址')
    natural=json.dumps([r['title'].lower(),r['company'].lower(),r['cities'],r['recruit_type']],ensure_ascii=False)
    external=r.pop('job_id')
    key=['id',external] if external else ['url',r['job_url']] if r['job_url'] else ['natural',natural]
    r['job_id']='local:'+digest(json.dumps([source.casefold(),key]))
    r['signature']=digest(natural)
    r['fingerprint']=digest(json.dumps(r,sort_keys=True))
    return r

