"""Build the local two-source database from the verified December release."""
import csv
import gzip
import io
import json
import lzma
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import zipfile

import duckdb
import openpyxl
if __package__:
    from .audit_market import checked
    from .skills import materialize
else:
    from audit_market import checked
    from skills import materialize

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/processed'
RADAR = '2026-12-21'


def parse_salary(raw):
    # Preserve the advertised period. Never assume days/month or bonus months.
    value = re.sub(r'\s+', '', raw or '').upper()
    match = re.fullmatch(r'(\d+(?:\.\d+)?)(?:[-~至](\d+(?:\.\d+)?))?(K|元/月|元/天|元/时|元/小时|万/年)(?:[·•](\d+)薪)?', value)
    if match:
        lo, hi, unit, months = match.groups()
        period, scale = {'K': ('month',1000), '元/月': ('month',1), '元/天': ('day',1),
                         '元/时': ('hour',1), '元/小时': ('hour',1), '万/年': ('year',10000)}[unit]
        if 0 < float(lo) <= float(hi or lo) and (not months or int(months) > 0):
            return period, float(lo)*scale, float(hi or lo)*scale, months
    return 'unknown', None, None, None


def radar(tmp, db, source=None, texts=None, observed=RADAR):
    source = source or checked('3e917a77090ac484b9d0-jobs.db.gz','3e917a77090ac484b9d070764485dd58dd5867a08b0dfb6360a43837381d0745')
    texts = texts or checked('bc590ba52a37c10ebd49-jd_text.rows.jsonl.xz','bc590ba52a37c10ebd49527cc36c0ea7f6b5e4e03aefa84dee669513d9f6055b')
    raw = tmp / 'jobs.db'
    with gzip.open(source) as f, raw.open('wb') as out:
        shutil.copyfileobj(f, out)
    bodies, links = {}, {}
    with lzma.open(texts) as f:
        next(f)
        for line in f:
            record = json.loads(line)
            if record[0] == 'b':
                bodies[record[1]] = record[2]
            elif record[0] == 'r':
                links[record[1]] = record[2]
    con = sqlite3.connect(raw.as_uri()+'?mode=ro&immutable=1',uri=True)
    con.execute('PRAGMA trusted_schema=OFF')
    con.execute('PRAGMA query_only=ON')
    with (tmp/'jobs.csv').open('w',encoding='utf8',newline='') as out:
        w = csv.writer(out)
        w.writerow('id title company url kind category degree grad pub seen deadline closed cities duty req'.split())
        for row in con.execute("""SELECT j.id,title,c.name,url,recruit_type,category,degree_min,
                       grad_year,publish_at,last_seen,apply_end,closed_at,cities FROM job j
                       JOIN company c ON c.id=j.company_id"""):
            w.writerow((*row, *bodies.get(links.get(row[0]), ('',''))))
    con.close()
    print('Importing jobs', flush=True)
    db.read_csv(str(tmp/'jobs.csv'),header=True,all_varchar=True, max_line_size=16777216).create_view('raw')
    db.execute("""INSERT INTO job_snapshot
        SELECT 'radar',?,id,coalesce(title,'未命名岗位'),company,url,kind,category,null,degree,null,
            try_cast(grad AS INTEGER),try_cast(pub AS DATE),seen::TIMESTAMPTZ,
            try_cast(deadline AS DATE),closed::TIMESTAMPTZ,duty,req FROM raw""",[observed])
    db.execute("""INSERT INTO job_city
        SELECT DISTINCT 'radar',?,id,city,false FROM
        (SELECT id,unnest(cities::JSON::VARCHAR[]) city FROM raw) WHERE city<>''""",[observed])
    db.execute("DROP VIEW raw")


def index_radar(db,observed):
    db.execute("""CREATE TABLE search_jobs AS SELECT j.job_id, title,company,recruit_type,
                role_category, education,grad_year,published_on,last_seen,apply_end,cities,
                lower(title || ' ' || coalesce(company,'')) AS search_text
                FROM job_snapshot j LEFT JOIN (SELECT job_id,list(city ORDER BY city) cities
                FROM job_city WHERE source='radar' AND NOT needs_review GROUP BY job_id) c USING(job_id)
                WHERE source='radar' AND closed_at IS NULL AND (apply_end IS NULL OR apply_end >= ?::DATE)
                ORDER BY last_seen DESC,job_id""",[observed])


def market(tmp, db):
    path = checked('boss.zip','89eef2fbd2c932465067c794604f7d6b0a3b65a33de8bf43285190cbdcff99e7')
    with zipfile.ZipFile(path) as z:
        book = openpyxl.load_workbook(io.BytesIO(z.read('BOSS_Zhipin_Sample_Data.xlsx')), read_only=True,data_only=True)
    with (tmp/'market.csv').open('w',encoding='utf8',newline='') as out:
        w = csv.writer(out)
        w.writerow('city id title company industry experience degree salary period lo hi months'.split())
        for r in book.active.iter_rows(min_row=2, values_only=True):
            w.writerow((r[0],r[2].split('?')[0],r[3],r[8],r[15],r[6],r[7],r[4],*parse_salary(r[4])))
    book.close()
    db.read_csv(str(tmp/'market.csv'),header=True,all_varchar=True).create_view('sample')
    db.execute("""INSERT INTO job_snapshot(source,version,job_id,title,company,industry,experience,education)
        SELECT 'boss','v1',id,coalesce(title,'未命名岗位'),company,industry,experience,degree FROM sample""")
    db.execute("INSERT INTO job_city SELECT 'boss','v1',id,city,false FROM sample")
    db.execute("""INSERT INTO job_salary SELECT 'boss','v1',id,coalesce(salary,''),period,lo,hi,months FROM sample""")
    db.execute("DROP VIEW sample")


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory(dir=OUT) as stage:
        path = Path(stage)/'career.duckdb'
        with duckdb.connect(str(path)) as db:
            db.execute("SET threads=4; SET memory_limit='4GB'")
            db.execute((ROOT/'sql/schema.sql').read_text(encoding='utf8'))
            db.execute("""INSERT INTO source_batch VALUES
                ('radar','2026-12-21','https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest','2026-12-21',now()),
                ('boss','v1','https://www.kaggle.com/datasets/jeanshendev/boss-zhipin-sample-data',null,now())""")
            radar(Path(folder),db)
            print('Importing salary sample',flush=True)
            market(Path(folder),db)
            index_radar(db,RADAR)
            db.execute("""CREATE TABLE salaries AS SELECT city,industry,education,experience,pay_period,
               low_cny,high_cny,(low_cny+high_cny)/2 AS mid FROM job_salary
               JOIN job_city USING(source,version,job_id) JOIN job_snapshot USING(source,version,job_id)
               WHERE source='boss'""")
            counts = db.execute("SELECT (SELECT count(*) FROM search_jobs),(SELECT count(*) FROM salaries)").fetchone()
            if counts != (301546,109986):
                raise ValueError(counts)
            print(counts)
            materialize(db)
        path.replace(OUT/path.name)


if __name__=='__main__':
    main()
