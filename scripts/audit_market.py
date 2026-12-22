"""Recount the two free snapshots. Reads local files only, outputs aggregate JSON."""
import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1] / "data" / "raw" / "research"


def checked(name, digest):
    path = ROOT / name
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected snapshot: {name}")
    return path


def radar():
    db = checked("3e917a77090ac484b9d0-jobs.db.gz",
                 "3e917a77090ac484b9d070764485dd58dd5867a08b0dfb6360a43837381d0745")
    jd = checked("bc590ba52a37c10ebd49-jd_text.rows.jsonl.xz",
                 "bc590ba52a37c10ebd49527cc36c0ea7f6b5e4e03aefa84dee669513d9f6055b")
    # Frozen observation date in China. Seven calendar days include Dec 15–21.
    today, cutoff = "2026-12-21", "2026-12-14T16:00:00Z"
    stats, firms, types = Counter(), Counter(), Counter()
    keys, companies, visible, selected = set(), set(), set(), set()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "jobs.db"
        with gzip.open(db) as source, path.open("wb") as dest:
            shutil.copyfileobj(source, dest)
        con = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            con.execute("PRAGMA trusted_schema=OFF")
            names = dict(con.execute("SELECT id,name FROM company"))
            query = """SELECT id,company_id,title,recruit_type,cities,last_seen,
                       closed_at,apply_end,publish_at,category FROM job"""
            for key, co, title, kind, loc, seen, closed, end, pub, cat in con.execute(query):
                stats["total"] += 1
                if closed or (end and end[:10] < today):
                    continue
                cities = json.loads(loc)
                visible.add(key)
                companies.add(co)
                keys.add((co, title, tuple(sorted(cities))))
                types[kind] += 1
                stats["published"] += bool(pub)
                stats["has_city"] += bool(cities)
                stats["has_category"] += bool(cat)
                stats["seen_7days"] += seen >= cutoff
                if kind == "intern" and "深圳" in cities:
                    stats["sz_intern"] += 1
                    if re.search("agent|智能体|大模型", title, re.I):
                        selected.add(key)
                        firms[names[co]] += 1
                        stats["sz_hits_seen_7days"] += seen >= cutoff
        finally:
            con.close()
    stats.update(visible=len(visible), companies=len(companies), title_city_groups=len(keys),
                 sz_title_hits=len(selected), sz_hit_companies=len(firms))
    lengths, matched, hit_bodies = {}, set(), set()
    with lzma.open(jd) as f:
        tag, version, bodies, refs = json.loads(next(f))
        if (tag, version) != ("jobradar-text-stream", 1):
            raise ValueError("Unexpected text format")
        n = 0
        for line in f:
            row = json.loads(line)
            if row[0] == "b":
                lengths[row[1]] = sum(len((x or "").strip()) for x in row[2])
            elif row[0] == "r":
                n += 1
                key, body = row[1:3]
                if key in visible and lengths[body] and key not in matched:
                    matched.add(key)
                    stats["jd_ge100"] += lengths[body] >= 100
                    if key in selected:
                        hit_bodies.add(body)
        if len(lengths) != bodies or n != refs:
            raise ValueError("Incomplete text stream")
    stats.update(jd=len(matched), sz_title_hits_with_jd=len(selected & matched),
                 sz_unique_text_ids=len(hit_bodies))
    return dict(summary=stats, by_type=types, sz_top_companies=firms.most_common(3))


def boss():
    import openpyxl
    path = checked("boss.zip", "89eef2fbd2c932465067c794604f7d6b0a3b65a33de8bf43285190cbdcff99e7")
    cities, counts = Counter(), Counter()
    links, labels, groups = set(), set(), set()
    with zipfile.ZipFile(path) as archive:
        data = io.BytesIO(archive.read("BOSS_Zhipin_Sample_Data.xlsx"))
    book = openpyxl.load_workbook(data, read_only=True, data_only=True)
    rows = book["Sheet1"].values
    fields = next(rows)
    for row in rows:
        r = dict(zip(fields, row))
        cities[r["发布城市"]] += 1
        if r["职位链接"]:
            links.add(r["职位链接"].split("?")[0])
        if r["公司行业"]:
            labels.add(r["公司行业"])
        groups.add((r["公司名称"], r["职位名称"], r["工作地点"]))
        counts["salary_present"] += bool(r["薪资"])
        counts["jd_present"] += bool(r["职位描述"])
        counts["jd_ge100"] += len(r["职位描述"] or "") >= 100
        counts["intern_title"] += "实习" in (r["职位名称"] or "")
    book.close()
    return dict(counts, total=sum(cities.values()), regions=len(cities),
                regions_at_300=sum(n == 300 for n in cities.values()),
                industries=len(labels), links=len(links), title_city_groups=len(groups))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=["radar", "boss"])
    source = parser.parse_args().source
    print(json.dumps(radar() if source == "radar" else boss(), ensure_ascii=False, indent=2))
