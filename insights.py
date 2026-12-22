"""Aggregates for the searchable Radar snapshot only."""


def degree_bucket(column='education'):
    """Single definition shared by breakdowns and filters, including legacy spellings."""
    return f"""CASE WHEN {column} IS NOT NULL THEN CASE
        WHEN starts_with({column},'本科') OR starts_with({column},'大学本科') THEN '本科'
        WHEN starts_with({column},'硕士') THEN '硕士'
        WHEN starts_with({column},'博士') THEN '博士'
        WHEN starts_with({column},'大专') OR starts_with({column},'专科') THEN '大专'
        ELSE '其他' END END"""


def overview(rows,city,kind,degree,role,skill):
    clauses,params=['true'],[]
    for value,expr in [(city,'list_contains(cities,?)'),(kind,'recruit_type=?'),
                       (degree,degree_bucket()+'=?'),(role,'role_category=?'),
                       (skill,'list_contains(skills,?)')]:
        if value:
            clauses.append(expr)
            params.append(value)
    # Use the same population for all breakdowns. A multi-city job counts once
    # in the totals, once per listed location, and once per distinct skill.
    def ranking(field,limit=8,exclude=''):
        return f"""(SELECT coalesce(list(t ORDER BY n DESC,label),[]) FROM
              (SELECT label,count(*) n FROM (SELECT {field} AS label FROM population)
              WHERE label IS NOT NULL {exclude} GROUP BY label
              ORDER BY n DESC,label LIMIT {limit}) t)"""
    return rows(f"""WITH population AS MATERIALIZED (
        SELECT company,cities,recruit_type,role_category,education,has_text,skills
        FROM search_jobs JOIN skill_profiles USING(job_id)
        WHERE {' AND '.join(clauses)}
    )
    SELECT count(*) AS total,count(distinct company) AS employers,
           count(*) FILTER (WHERE has_text) AS descriptions,
           count(role_category) AS classified,count(education) AS educated,
           {ranking('unnest(cities)',10,"AND label NOT IN ('全国','不限','海外')")} AS cities,
           {ranking('role_category')} AS roles,
           {ranking('unnest(skills)',10)} AS skills,
           {ranking('recruit_type')} AS kinds,
           {ranking(degree_bucket())} AS degrees
    FROM population""",params)[0]


def featured(rows,kind):
    return rows("""SELECT j.job_id,title,company,cities[1] AS city,education,role_category,
             skills[:3] AS skills,published_on FROM search_jobs j JOIN skill_profiles USING(job_id)
        WHERE recruit_type=? AND len(cities)=1 AND cities[1] NOT IN ('全国','不限','海外')
          AND company IS NOT NULL AND role_category IS NOT NULL AND published_on IS NOT NULL
          AND published_on <= (SELECT observed FROM current_release) AND len(skills)>=2 AND length(title) BETWEEN 4 AND 22
        QUALIFY row_number() OVER (PARTITION BY company ORDER BY published_on DESC,last_seen DESC,job_id)=1
        ORDER BY published_on DESC,last_seen DESC,job_id LIMIT 8""",[kind])

