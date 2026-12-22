"""Small, fixed, local-only CareerLens model comparison. No user resume required."""
import argparse
import json
import re
import subprocess
import threading
import time
from pathlib import Path

import duckdb
import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
BASE = "http://127.0.0.1:11434"
JOBS = [
    "bytedance:7697070722469284149",
    "alibaba:199909000001",
    "shixiseng-shaoyin:inn_m0okqca9qiur",
]
SKILLS = ["Python", "Java", "RAG", "Git", "MCP", "SQL", "Docker", "Agent", "Prompt"]
INSTRUCTION = """根据这段真实招聘要求，仅返回一个JSON对象。skills 是原文明确出现的技能数组，
只从给定词中按英文单词边界匹配，不区分大小写，不能推断。pay 是日薪数值，未给出填 null。
summary 是一句不超过70字的中文岗位要求摘要，保留可选与必需条件的区别。技能词表："""


def gpu():
    value = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                                     "--format=csv,noheader,nounits"], text=True)
    return int(value.splitlines()[0])


def evaluate(model):
    with duckdb.connect(str(DATA/"career.duckdb"), read_only=True) as db:
        samples = [db.execute("select requirements from job_snapshot where source='radar' and job_id=?",
                              [key]).fetchone()[0] for key in JOBS]
    metrics = []
    done = threading.Event()
    used = []

    def monitor():
        while not done.wait(1):
            used.append(gpu())

    with httpx.Client(base_url=BASE, timeout=300, trust_env=False) as client:
        names = [i["name"] for i in client.get("/api/tags").json()["models"]]
        if model not in names:
            raise ValueError("Not installed: " + model)
        unload = dict(model=model,keep_alive=0,stream=False)
        client.post("/api/generate",json=unload).raise_for_status()
        time.sleep(1)
        idle=gpu()
        worker=threading.Thread(target=monitor,daemon=True)
        worker.start()
        try:
            for index, text in enumerate(samples):
                expected={s.lower() for s in SKILLS if re.search(r"(?<![A-Za-z0-9_])"+s+r"(?![A-Za-z0-9_])",text,re.I)}
                messages=[dict(role="system",content=INSTRUCTION+", ".join(SKILLS)),
                          dict(role="user",content=text)]
                start=time.perf_counter()
                response=client.post("/api/chat",json=dict(
                    model=model, messages=messages, think=False, stream=False, format="json",
                    options=dict(num_ctx=4096,temperature=0,seed=42,num_predict=1400)))
                payload=response.raise_for_status().json()
                latency=time.perf_counter()-start
                used.append(gpu())
                answer=payload["message"]["content"]
                try:
                    item=json.loads(answer)
                    if not (isinstance(item["skills"],list) and isinstance(item["summary"],str)
                            and "pay" in item and all(isinstance(s,str) for s in item["skills"])):
                        raise ValueError()
                    result={x.lower() for x in item["skills"]}
                    ok=True
                except (TypeError,KeyError,ValueError):
                    ok=False
                    result=set()
                    item={}
                numbers=dict(job=JOBS[index],seconds=round(latency,2),
                    load=round(payload.get("load_duration",0)/1e9,2),
                    tps=round(payload.get("eval_count",0)*1e9/max(1,payload.get("eval_duration",0)),2),
                    valid=ok,tp=len(expected & result),fp=len(result-expected),fn=len(expected-result),
                    pay_correct=ok and item.get("pay")==[None,None,300][index],
                    output=answer)
                print(json.dumps(numbers,ensure_ascii=False),flush=True)
                metrics.append(numbers)
        finally:
            done.set()
            worker.join()
            client.post("/api/generate",json=unload).raise_for_status()
    tp,fp,fn = [sum(m[k] for m in metrics) for k in ("tp","fp","fn")]
    stats=dict(model=model,idle_MiB=idle,peak_total_MiB=max(used),F1=round(2*tp/max(1,2*tp+fp+fn),3),
               avg_s=round(sum(m['seconds'] for m in metrics)/len(metrics),2))
    print(stats)
    (DATA/("eval-"+model.replace(":","-")+".json")).write_text(
        json.dumps(dict(**stats,results=metrics),ensure_ascii=False,indent=2),encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model")
    evaluate(parser.parse_args().model)

