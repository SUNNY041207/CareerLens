-- Only this catalog is writable. frozen is the read-only analytics file.
CREATE TABLE IF NOT EXISTS releases (
    id BIGINT PRIMARY KEY, parent BIGINT, source VARCHAR, filename VARCHAR,
    digest VARCHAR, imported TIMESTAMP DEFAULT timezone('UTC',current_timestamp), observed DATE,
    actor BIGINT, summary JSON, mapping JSON, issues JSON
);
INSERT OR IGNORE INTO releases(id,source,filename,observed,summary)
    SELECT 0,'Job Radar','career.duckdb',observed_on,'{}' FROM frozen.source_batch WHERE source='radar';
CREATE TABLE IF NOT EXISTS settings (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1), active BIGINT, revision BIGINT,
    auto_source VARCHAR, auto_owner BIGINT
);
INSERT OR IGNORE INTO settings VALUES (1,0,0,NULL,NULL);
CREATE TABLE IF NOT EXISTS update_events (
    at_time TIMESTAMP DEFAULT timezone('UTC',current_timestamp), actor BIGINT, action VARCHAR,
    release_id BIGINT, message VARCHAR, digest VARCHAR
);
CREATE TABLE IF NOT EXISTS changes (
    batch BIGINT, job_id VARCHAR, signature VARCHAR, fingerprint VARCHAR, title VARCHAR,
    company VARCHAR, cities VARCHAR[], recruit_type VARCHAR, role_category VARCHAR,
    education VARCHAR, published_on DATE, apply_end DATE, job_url VARCHAR, description VARCHAR,
    requirements VARCHAR, closed BOOLEAN, skills VARCHAR[], PRIMARY KEY(batch,job_id)
);
CREATE TABLE IF NOT EXISTS evidence_log (
    batch BIGINT, job_id VARCHAR, skill VARCHAR, requirement VARCHAR, evidence VARCHAR
);
CREATE TABLE IF NOT EXISTS selected (job_id VARCHAR PRIMARY KEY, batch BIGINT);
CREATE OR REPLACE VIEW current_release AS
    SELECT r.id,r.observed,s.revision FROM releases r JOIN settings s ON s.active=r.id;
CREATE OR REPLACE VIEW imports AS
    SELECT c.*,r.source,r.observed FROM changes c JOIN selected USING(job_id,batch)
    JOIN releases r ON r.id=c.batch;
CREATE OR REPLACE VIEW current_imports AS
    SELECT * FROM imports WHERE NOT closed AND (apply_end IS NULL OR apply_end >= (SELECT observed FROM current_release));
CREATE TABLE IF NOT EXISTS feed_map (id BIGINT PRIMARY KEY, filename VARCHAR);
CREATE OR REPLACE VIEW salaries AS SELECT * FROM frozen.salaries;
