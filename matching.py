"""Two-stage local retrieval. Source text is never sent to a model here."""
from collections import Counter
from scripts.skills import extract


def distribution(rows,source,where,args):
    sql=f"""WITH matched AS (
        SELECT j.job_id, j.company, j.title FROM
        (SELECT job_id,title,company FROM {source} WHERE {where}) j
        JOIN skill_profiles USING(job_id) WHERE has_text
    ), ranked AS (
        SELECT skill AS name,count(*) AS count,count(distinct m.company) AS companies,
            arg_min(struct_pack(job_id:=m.job_id, company:=m.company, title:=m.title,
                     evidence:=s.evidence),m.job_id,3) AS hits
        FROM matched m JOIN job_skill s USING(job_id)
        GROUP BY skill ORDER BY count(*) DESC,skill LIMIT 20
    )
    SELECT (SELECT count(*) FROM matched) AS n,
           (SELECT count(distinct company) FROM matched) AS employers,
           coalesce((SELECT list(r ORDER BY r.count DESC,r.name) FROM ranked r),[]) AS groups"""
    return rows(sql,args)[0]


def recommend(rows,p):
    from sklearn.feature_extraction.text import TfidfVectorizer
    skills=sorted(extract(p.resume))
    result=dict(skills=skills,total=0,candidates=0,items=[],gaps=[])
    filters=['has_text']
    args=[skills]
    if p.city:
        filters.append('list_contains(cities,?)')
        args.append(p.city)
    if p.kind:
        filters.append('recruit_type=?')
        args.append(p.kind)
    aliases={'agent':'智能体','智能体':'agent','llm':'大模型','大模型':'llm'}
    for word in p.target.lower().split():
        filters.append('(contains(lower(title),?) or contains(lower(title),?))')
        args.extend([word,aliases.get(word,word)])
    data=rows(f"""WITH candidates AS (
        SELECT j.job_id,title,company,cities,education,recruit_type,skills,
            list_intersect(skills,?::varchar[]) AS hits, count(*) OVER() AS available
        FROM search_jobs j JOIN skill_profiles USING(job_id)
        WHERE {' AND '.join(filters)}
        ORDER BY len(hits) DESC,last_seen DESC,job_id LIMIT 300
    )
    SELECT c.*,left(concat_ws(' ',d.requirements,d.description),4000) AS body
    FROM candidates c JOIN job_snapshot d USING(job_id)
    ORDER BY c.job_id""",args)
    if not data:
        return result
    result.update(total=data[0]['available'],candidates=len(data))
    docs=[p.resume]+[r['title']+' '+r['body'] for r in data]
    features=TfidfVectorizer(analyzer='char',ngram_range=(2,3),sublinear_tf=True,max_features=40000)
    matrix=features.fit_transform(docs)
    similarities=(matrix[1:] @ matrix[0].T).toarray().ravel()
    for job,sim in zip(data,similarities):
        job.pop('body')
        job.pop('available')
        hits=sorted(job['hits'])
        job_skills=job.pop('skills')
        job['hits']=hits
        job['missing']=sorted(set(job_skills)-set(skills))
        total_skills=len(job_skills)+len(skills)
        overlap=(2*len(hits)/total_skills) if total_skills else 0.0
        job['score']=round(100*(0.6*overlap+0.4*float(sim) if skills else float(sim)),1)
        job['similarity']=round(float(sim)*100,1)
    firms=Counter()
    gaps=Counter()
    seen=set()
    for job in sorted(data,key=lambda j:-j['score']):
        firm=job['company']
        key=(firm,job['title'])
        if firms[firm]>=2 or key in seen or (not job['hits'] and job['similarity']<1):
            continue
        seen.add(key)
        firms[firm]+=1
        gaps.update(job['missing'])
        result['items'].append(job)
        if len(result['items'])>=8:
            break
    if result['items']:
        evidence=rows("""SELECT job_id,skill,evidence FROM job_skill
            WHERE list_contains(?,job_id) ORDER BY skill""",[[j['job_id'] for j in result['items']]])
        for job in result['items']:
            job['quotes']={r['skill']:r['evidence'] for r in evidence if r['job_id']==job['job_id']}
    result['gaps']=gaps.most_common(5)
    return result

