CREATE OR REPLACE VIEW base_batch AS SELECT * FROM RADAR_CATALOG.source_batch WHERE source='radar';
CREATE OR REPLACE VIEW base_search AS SELECT * FROM RADAR_CATALOG.search_jobs;
CREATE OR REPLACE VIEW base_snapshot AS SELECT * FROM RADAR_CATALOG.job_snapshot WHERE source='radar';
CREATE OR REPLACE VIEW search_jobs AS
    SELECT * FROM base_search WHERE apply_end IS NULL OR apply_end >= (SELECT observed FROM current_release)
    UNION ALL
    SELECT job_id,title,company,recruit_type,role_category,education,NULL::INTEGER,published_on,
        timezone('Asia/Shanghai',observed::TIMESTAMP),apply_end,cities,lower(title || ' ' || company)
    FROM current_imports;
CREATE OR REPLACE VIEW job_snapshot AS
    SELECT source,job_id,title,company,job_url,description,requirements,version FROM base_snapshot
    UNION ALL SELECT source,job_id,title,company,job_url,description,requirements,batch::VARCHAR FROM imports;
CREATE OR REPLACE VIEW skill_profiles AS
    SELECT * FROM RADAR_CATALOG.skill_profiles
    UNION ALL SELECT job_id,length(trim(concat(requirements,description)))>0,skills FROM current_imports;
CREATE OR REPLACE VIEW job_skill AS
    SELECT job_id,skill,requirement,evidence FROM RADAR_CATALOG.job_skill
    UNION ALL SELECT job_id,skill,requirement,evidence FROM evidence_log JOIN current_imports USING(job_id,batch);
