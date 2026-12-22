"""Select verified read-only Radar catalogs, keeping the original salary sample."""
import hashlib
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
FOLDER=ROOT/'data/processed/feeds'
FILENAME=r'(\d{4}-\d{2}-\d{2})-([0-9a-f]{20})\.duckdb'


def available():
    return sorted((p.name for p in FOLDER.glob('*.duckdb')
                   if re.fullmatch(FILENAME,p.name) and not p.is_symlink()),reverse=True)


def attach(db,name):
    if not name:
        return 'frozen'
    match=re.fullmatch(FILENAME,name)
    if not match or name not in available():
        raise ValueError('所选快照文件不在本机，请重新下载')
    alias='feed_'+match[2]
    if not db.execute("SELECT 1 FROM duckdb_databases() WHERE database_name=?",[alias]).fetchone():
        path=str(FOLDER/name).replace("'","''")
        db.execute(f"ATTACH '{path}' AS {alias} (READ_ONLY)")
    if db.execute(f"SELECT observed_on::VARCHAR FROM {alias}.source_batch WHERE source='radar'").fetchone()!=(match[1],):
        raise ValueError('快照观测日期与文件名不符')
    return alias


def current(db):
    found=db.execute('SELECT filename FROM feed_map JOIN settings ON id=active').fetchone()
    return found[0] if found else None


def views(db,alias):
    sql=(ROOT/'sql/active.sql').read_text(encoding='utf8')
    db.execute(sql.replace('RADAR_CATALOG.',alias+'.'))


def prepare(db,filename):
    if filename==current(db):
        raise ValueError('当前已在使用该快照')
    candidate=attach(db,filename)
    parent,stamp,rev=db.execute('SELECT * FROM current_release').fetchone()
    observed=max(filename[:10],stamp.isoformat())
    if filename[:10]<db.execute('SELECT observed_on::VARCHAR FROM base_batch').fetchone()[0]:
        raise ValueError('请在版本历史中切换到旧版本')
    # Avoid silently double-counting previously imported jobs.
    conflicts=db.execute(f"""SELECT count(*) FROM current_imports i JOIN {candidate}.search_jobs b
        ON lower(i.title)=lower(b.title) AND lower(i.company)=lower(b.company)
        AND i.recruit_type=b.recruit_type AND i.cities=b.cities""").fetchone()[0]
    if conflicts:
        raise ValueError(f'快照与已导入的 {conflicts} 条本机岗位重合，请先关闭重合岗位或切回不含它们的版本')
    left='(a.title,a.company,a.cities,a.education,a.apply_end,a.role_category,a.recruit_type,a.published_on)'
    right=left.replace('a.','b.')
    added,removed,updated,total=db.execute(f"""SELECT
        count(*) FILTER(WHERE a.job_id IS NULL),
        count(*) FILTER(WHERE b.job_id IS NULL),
        count(*) FILTER(WHERE a.job_id IS NOT NULL AND b.job_id IS NOT NULL AND {left} IS DISTINCT FROM {right}),
        count(b.job_id)
        FROM (SELECT * FROM base_search WHERE apply_end IS NULL OR apply_end>=?::DATE) a
        FULL OUTER JOIN (SELECT * FROM {candidate}.search_jobs WHERE apply_end IS NULL OR apply_end>=?::DATE) b
        USING(job_id)""",[stamp,observed]).fetchone()
    if total<100000:
        raise ValueError('岗位规模异常，未切换版本')
    expiring=db.execute("SELECT count(*) FROM current_imports WHERE apply_end<?::DATE",[observed]).fetchone()[0]
    with (FOLDER/filename).open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    return dict(filename=filename,source='Job Radar',observed=observed,parent=parent,
                revision=rev,feed=True,digest=digest,issues=[],mapping={},
                summary=dict(added=added,closed=removed,total=total,updated=updated,
                             duplicate=0,invalid=0,expiring=expiring,without_text=0))

