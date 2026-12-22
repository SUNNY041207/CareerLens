-- DuckDB analytics schema. Each validated batch is immutable. Select the batch explicitly.
CREATE TABLE IF NOT EXISTS source_batch (
    source VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    source_url VARCHAR NOT NULL,
    observed_on DATE,
    imported_at TIMESTAMPTZ DEFAULT current_timestamp,
    PRIMARY KEY (source, version)
);

CREATE TABLE IF NOT EXISTS job_snapshot (
    source VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    job_id VARCHAR NOT NULL,
    title VARCHAR NOT NULL,
    company VARCHAR,
    job_url VARCHAR,
    recruit_type VARCHAR,
    role_category VARCHAR,
    industry VARCHAR,
    education VARCHAR,
    experience VARCHAR,
    grad_year INTEGER,
    published_on DATE,
    last_seen TIMESTAMPTZ,
    apply_end DATE,
    closed_at TIMESTAMPTZ,
    description VARCHAR,
    requirements VARCHAR,
    PRIMARY KEY (source, version, job_id),
    FOREIGN KEY (source, version) REFERENCES source_batch(source, version)
);

CREATE TABLE IF NOT EXISTS job_city (
    source VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    job_id VARCHAR NOT NULL,
    city VARCHAR NOT NULL,
    needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (source, version, job_id, city),
    FOREIGN KEY (source, version, job_id) REFERENCES job_snapshot(source, version, job_id)
);

CREATE TABLE IF NOT EXISTS job_salary (
    source VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    job_id VARCHAR NOT NULL,
    raw_salary VARCHAR NOT NULL,
    pay_period VARCHAR NOT NULL CHECK (pay_period IN ('hour','day','month','year','unknown')),
    low_cny DECIMAL(14,2) CHECK (low_cny >= 0),
    high_cny DECIMAL(14,2) CHECK (high_cny >= 0),
    salary_months SMALLINT CHECK (salary_months >= 1),
    CHECK (low_cny <= high_cny),
    PRIMARY KEY (source, version, job_id),
    FOREIGN KEY (source, version, job_id) REFERENCES job_snapshot(source, version, job_id)
);

CREATE TABLE IF NOT EXISTS job_skill (
    source VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    job_id VARCHAR NOT NULL,
    skill VARCHAR NOT NULL,
    requirement VARCHAR NOT NULL CHECK (requirement IN ('required','preferred','mentioned')),
    evidence VARCHAR NOT NULL CHECK (length(trim(evidence)) > 0),
    PRIMARY KEY (source, version, job_id, skill, requirement),
    FOREIGN KEY (source, version, job_id) REFERENCES job_snapshot(source, version, job_id)
);
