"""Fetch only named Job Radar release assets from the configured public source."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time
import httpx

REPO='lijiaqi-AI-Product-Manager/job_radar'
RELEASE='https://github.com/'+REPO+'/releases/download/data-latest/'
API='https://api.github.com/repos/'+REPO+'/releases/tags/data-latest'
PATTERN=r'manifest-[0-9a-f]{20}-([0-9a-f]{20})\.json'
CACHE=Path(__file__).resolve().parents[1]/'data/raw/research'


def fetch(name,digest,limit):
    if not re.fullmatch(PATTERN,name) and not re.fullmatch(r'[a-f0-9]{20}-(jobs\.db\.gz|jd_text\.rows\.jsonl\.xz)',name):
        raise ValueError('Unexpected asset name')
    if not re.fullmatch(r'[a-f0-9]{64}',digest) or digest[:20] not in name:
        raise ValueError('Incorrect asset digest')
    dest=CACHE/name
    CACHE.mkdir(exist_ok=True,parents=True)
    if dest.is_file():
        with dest.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()==digest:
                return dest
        raise ValueError('Local file integrity check failed: '+name)
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                stage=Path(tmp)/name
                checksum=hashlib.sha256()
                with httpx.stream('GET',RELEASE+name,follow_redirects=True,timeout=60) as response:
                    response.raise_for_status()
                    with stage.open('wb') as f:
                        for chunk in response.iter_bytes(1024*256):
                            if f.tell()+len(chunk)>limit:
                                raise ValueError('Unexpected file size')
                            checksum.update(chunk)
                            f.write(chunk)
                if checksum.hexdigest()!=digest:
                    raise ValueError('Incomplete or invalid asset')
                stage.rename(dest)
                return dest
        except (ValueError,httpx.HTTPError):
            if attempt==2:
                raise
            time.sleep(2)


def inputs(manifest):
    stream=manifest['variants']['text_stream']
    if stream['source_sha256']!=manifest['files']['jd_text.db.gz']['sha256']:
        raise ValueError('Mismatched jobs and descriptions')
    return [fetch(info['asset'],info['sha256'],min(info['size'],512*1024**2))
            for info in (manifest['files']['jobs.db.gz'],stream)]


def latest():
    r=httpx.get(API,timeout=30,follow_redirects=True,headers={'Accept':'application/vnd.github+json'})
    r.raise_for_status()
    asset=max((x for x in r.json()['assets'] if re.fullmatch(PATTERN,x['name'])),key=lambda x:x['updated_at'])
    path=fetch(asset['name'],asset['digest'].removeprefix('sha256:'),1024*1024)
    manifest=json.loads(path.read_text(encoding='utf8'))
    if manifest['version']!=1 or not asset['name'].startswith('manifest-'+manifest['generation']+'-'):
        raise ValueError('Unsupported manifest')
    return asset['updated_at'][:10],path,manifest


def build(observed,manifest):
    from datetime import date
    import duckdb
    from scripts.build_data import ROOT,OUT,radar,index_radar,materialize
    observed=date.fromisoformat(observed).isoformat()
    generation=manifest['generation']
    if not re.fullmatch('[a-f0-9]{20}',generation):
        raise ValueError('Invalid generation')
    dest=OUT/'feeds'/(observed+'-'+generation+'.duckdb')
    if dest.is_file():
        return dest
    source,texts=inputs(manifest)
    dest.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder,tempfile.TemporaryDirectory() as tmp:
        stage=Path(folder)/dest.name
        with duckdb.connect(str(stage)) as db:
            db.execute("SET threads=4; SET memory_limit='4GB'")
            original=str(OUT/'career.duckdb').replace("'","''")
            db.execute(f"ATTACH '{original}' AS frozen (READ_ONLY)")
            db.execute((ROOT/'sql/schema.sql').read_text(encoding='utf8'))
            db.execute("INSERT INTO source_batch VALUES ('radar',?,?,?,now())",[observed,RELEASE,observed])
            radar(Path(tmp),db,source,texts,observed)
            index_radar(db,observed)
            total=db.execute("SELECT count(*) FROM search_jobs").fetchone()[0]
            if total<100000:
                raise ValueError('Job count unexpectedly low')
            materialize(db,reuse=True)
            if db.execute("SELECT count(*) FROM skill_profiles WHERE has_text").fetchone()[0]<total*0.7:
                raise ValueError('Insufficient text coverage')
        stage.rename(dest)
    return dest
