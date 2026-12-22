"""Source-grounded skill extraction shared by offline indexing and profile matching."""
import csv
from pathlib import Path
import re
import tempfile

TERMS = """Python Go Java JavaScript TypeScript Node.js C++ C# Swift Rust PHP Kotlin MATLAB
SQL MySQL PostgreSQL MongoDB SQLite Redis Oracle Linux Git Docker Kubernetes Spark Hadoop
Vue React Angular Spring SpringBoot Django FastAPI Flask CSS HTML Scala Kafka Flink
PyTorch TensorFlow LangChain LangGraph RAG Agent LLM Prompt MCP LoRA Transformer BERT NLP
OpenCV FAISS Milvus CUDA ONNX VLLM Pandas NumPy Scikit-learn Tableau PowerBI Excel PowerPoint
Word Photoshop Illustrator Figma AutoCAD SolidWorks Revit SAP ERP CRM SPSS SAS
数据分析 机器学习 深度学习 微调 工具调用 数据挖掘 数据仓库 数据可视化 计算机视觉
知识图谱 向量数据库 推荐系统 强化学习 多模态 产品设计 用户研究 项目管理 新媒体运营
视频剪辑 直播运营 文案策划 供应链管理 财务分析 成本核算 电气设计 机械设计
嵌入式开发 网络运维 英语 日语 韩语 法语 德语 普通话 驾驶证 教师资格证""".split()
ALIASES = {s.lower():s for s in TERMS}
ALIASES.update({'js':'JavaScript','golang':'Go','nodejs':'Node.js','k8s':'Kubernetes',
    'vue3':'Vue','vue2':'Vue','spring boot':'SpringBoot','power bi':'PowerBI','ppt':'PowerPoint',
    '智能体':'Agent','智能代理':'Agent','agents':'Agent','agentic':'Agent','大模型':'LLM',
    '大语言模型':'LLM','llms':'LLM','检索增强':'RAG','提示词':'Prompt','qlora':'LoRA',
    'function calling':'工具调用','自然语言处理':'NLP','transformers':'Transformer',
    'fine-tuning':'微调','deep learning':'深度学习','machine learning':'机器学习',
    'sklearn':'Scikit-learn','驾照':'驾驶证','英语四级':'英语','英语六级':'英语'})
def choices(cn):
    return '|'.join(re.escape(t) for t in sorted(ALIASES,key=len,reverse=True) if t.isascii()!=cn)

TOKEN = re.compile(r'(?:'+choices(True)+r')|(?<![a-z0-9_])(?:'+choices(False)+r')(?![a-z0-9_])',re.ASCII)
SPLIT = re.compile(r'[\n。；;]+')
PREFERRED = re.compile('优先|加分|更佳|优选|preferred|nice to have',re.I)
REQUIRED = re.compile('必须|必备|要求掌握|熟练掌握|精通|须具备|required',re.I)


def extract(requirements, description=''):
    hits = {}
    for from_description,text in enumerate((requirements,description)):
        for line in SPLIT.split(text or ''):
            line=line.strip()
            for m in TOKEN.finditer(line.lower()):
                name=ALIASES[m.group()]
                if name in hits:
                    continue
                category='preferred' if PREFERRED.search(line) else 'required' if REQUIRED.search(line) else 'mentioned'
                # One literal excerpt per skill and job. Never expand a description into a requirement.
                if from_description:
                    category='mentioned'
                hits[name]=(category,line[max(0,m.start()-110):m.end()+125])
    return hits


def materialize(db,reuse=False):
    if reuse:
        db.execute("""CREATE TEMP TABLE same_text AS SELECT j.job_id FROM job_snapshot j
            JOIN search_jobs s USING(job_id) JOIN frozen.search_jobs f USING(job_id)
            JOIN frozen.job_snapshot b USING(job_id)
            WHERE b.source='radar' AND j.requirements IS NOT DISTINCT FROM b.requirements
              AND j.description IS NOT DISTINCT FROM b.description""")
        db.execute("""INSERT INTO job_skill SELECT j.source,j.version,j.job_id,b.skill,b.requirement,b.evidence
            FROM same_text JOIN job_snapshot j USING(job_id) JOIN frozen.job_skill b USING(job_id)""")
    else:
        db.execute('CREATE TEMP TABLE same_text(job_id VARCHAR)')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'skills.csv'
        cursor=db.execute("""SELECT j.job_id, requirements,description FROM job_snapshot j
            JOIN search_jobs s USING(job_id) ANTI JOIN same_text USING(job_id) WHERE j.source='radar'""")
        with path.open('w',encoding='utf8',newline='') as stream:
            writer=csv.writer(stream)
            writer.writerow(['id','skill','kind','excerpt'])
            while batch:=cursor.fetchmany(4096):
                for key,req,desc in batch:
                    for name,(kind,quote) in extract(req,desc).items():
                        writer.writerow([key,name,kind,quote])
        db.read_csv(str(path),header=True,columns={'id':'VARCHAR','skill':'VARCHAR','kind':'VARCHAR','excerpt':'VARCHAR'}).create_view('skill_import')
        db.execute("""INSERT INTO job_skill SELECT 'radar',b.version,id,skill,kind,excerpt
                    FROM skill_import,source_batch b WHERE b.source='radar'""")
        db.execute("DROP VIEW skill_import")
        db.execute("""CREATE TABLE skill_profiles AS
            SELECT j.job_id,coalesce(length(trim(concat(j.requirements,j.description))),0)>0 AS has_text,
                   coalesce(s.skills,[]::varchar[]) AS skills
            FROM job_snapshot j JOIN search_jobs a USING(job_id)
            LEFT JOIN (SELECT job_id,list(skill ORDER BY skill) skills FROM job_skill GROUP BY job_id) s USING(job_id)
            WHERE j.source='radar'""")
        print('Skill records / distinct jobs',db.execute('select count(*),count(distinct job_id) from job_skill').fetchone(),flush=True)

