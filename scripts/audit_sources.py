"""Verify pinned input files and print aggregate counts. No job text is exported."""
import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen

import duckdb

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
AI = "https://huggingface.co/datasets/Bingapplier/china-ai-jobs/resolve/a53d32cb423d769f9c2a587b3cc20e59988095cf/"
SZ = "https://raw.githubusercontent.com/qybaihe/longgang-jobs-data/cc5478af132e20aeea6119a7464862f3afc68958/data/"
SOURCES = {
    "jobs-2026-09-26.parquet": (AI, "7643461cad80e4d8c71c55a78ca91ce9236e6965af26190a739ddb4fdec7030b"),
    "longgang_all.csv": (SZ, "9eb18c0a7cc77bd6e0e72aab40cc7d8c8af442a1b10d0fe32e8fe1191c1d3c25"),
    "longhua_all.csv": (SZ, "6d7cbf008fc754ec6f45f2d77c7f2396f82133358256c91420b9f6a7c60f0d05"),
}


def verified_input(name, download):
    prefix, expected = SOURCES[name]
    path = RAW / name
    fresh = not path.exists()
    if fresh and not download:
        raise FileNotFoundError(f"缺少 {name}，可加 --download 获取")
    check = path.with_suffix(path.suffix + ".part") if fresh else path
    if fresh:
        RAW.mkdir(parents=True, exist_ok=True)
        with urlopen(prefix + name, timeout=60) as response, check.open("wb") as out:
            copyfileobj(response, out)
    with check.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError(f"{name} 与固定快照不同，请核查来源及版本")
    if fresh:
        check.rename(path)
    return str(path)


def audit(download=False):
    jobs, gang, hua = [verified_input(n, download) for n in SOURCES]
    with duckdb.connect() as db:
        db.read_parquet(jobs).create_view("jobs")
        db.read_csv([gang, hua], all_varchar=True).create_view("market")
        db.execute("""
            CREATE VIEW sz AS SELECT * FROM jobs
            WHERE recruit_type='实习' AND location LIKE '%深圳%';
        """)
        db.execute("""
            CREATE VIEW shortlist AS SELECT * FROM sz
            WHERE status='active' AND category_group IN ('工程与基础设施','算法研究')
              AND regexp_matches(title || ' ' || jd_text, '(?i)Agent|智能体|RAG|大模型|LLM|检索增强')
        """)

        def metrics(query):
            result = db.execute(query)
            return dict(zip([c[0] for c in result.description], result.fetchone()))

        return {
            "ai_snapshot": metrics("""
                SELECT count(*) AS total, count(distinct (source,source_id)) AS source_ids,
                    count(distinct company) AS companies, count(distinct jd_hash) AS jd_hashes,
                    countif(recruit_type='实习') AS internships,
                    countif(match_tier='excluded') AS excluded,
                    max(last_seen) AS last_seen FROM jobs
            """),
            "sz_internships": metrics("""
                SELECT count(*) AS total, countif(status='active') AS active_at_snapshot,
                    count(distinct company) AS companies,
                    countif(company IN ('字节跳动','腾讯')) AS top_two FROM sz
            """),
            "technical_keyword_candidates_at_snapshot": metrics("""
                SELECT count(*) AS total, count(distinct jd_hash) AS jd_hashes,
                    countif(regexp_matches(title,'(?i)agent|智能体')) AS agent_titles,
                    countif(match_tier='excluded') AS excluded FROM shortlist
            """),
            "sz_market": metrics("""
                SELECT count(*) AS total, count(distinct job_id) AS ids,
                    count(distinct company_industry) AS industry_labels,
                    countif(split_part(location,'·',2)='') AS missing_district_segment,
                    countif(salary LIKE '%天%') AS day_markers,
                    countif(salary LIKE '%时%') AS hour_markers FROM market
            """)
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="下载缺失的固定快照")
    print(json.dumps(audit(parser.parse_args().download), indent=2, ensure_ascii=False))
