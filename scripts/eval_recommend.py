"""Compare the frozen V0 baseline and current recommendation on synthetic profiles."""
from pathlib import Path
from types import SimpleNamespace
import sys
import time
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from test_context import api
import matching

CASES = [
    ('护士','曾在医院病房协助护士完成日常护理，负责患者生命体征监测和静脉输液。'),
    ('法务','具备扎实的法律基础，参与民事诉讼案件整理和合同审查工作，协助法务部门。'),
    ('Java','用 Java 和 MySQL 实现订单查询接口，使用 Redis 缓存热点数据。'),
]


def evaluate(keyword, resume, baseline):
    pool = []
    def query(sql, args):
        if 'WITH pool AS' in sql:
            pool.extend(api.rows(sql, args))
            return pool
        return api.rows(sql, args)
    start = time.perf_counter()
    result = matching.recommend(query, SimpleNamespace(resume=resume, target='', kind='', city=''), baseline=baseline)
    return dict(keyword=keyword, baseline=baseline, seconds=round(time.perf_counter()-start,3),
                candidates=len(pool), matches=sum(keyword.lower() in j['title'].lower() for j in pool),
                titles=[j['title'] for j in result['items']])


if __name__ == '__main__':
    evaluate('Java', CASES[-1][1], False)
    print(json.dumps([evaluate(*case, old) for case in CASES for old in (True,False)],ensure_ascii=False,indent=2))
