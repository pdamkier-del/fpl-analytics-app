CREATE TABLE fpl_archive.lab_objects (
    owner_hash text NOT NULL CHECK (owner_hash ~ '^[0-9a-f]{64}$'),
    kind text NOT NULL CHECK (kind IN ('model', 'function', 'experiment', 'result', 'conclusion')),
    object_id text NOT NULL CHECK (object_id = encode(sha256(payload), 'hex')),
    payload bytea NOT NULL CHECK (octet_length(payload) BETWEEN 1 AND 8388608),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (owner_hash, kind, object_id)
);

CREATE TABLE fpl_archive.lab_jobs (
    owner_hash text NOT NULL CHECK (owner_hash ~ '^[0-9a-f]{64}$'),
    job_id text NOT NULL CHECK (job_id = encode(sha256(request), 'hex')),
    request bytea NOT NULL CHECK (octet_length(request) BETWEEN 1 AND 65536),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'complete', 'failed', 'cancelled', 'timeout')),
    attempt integer NOT NULL DEFAULT 0 CHECK (attempt BETWEEN 0 AND 2),
    queued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    started_at timestamptz,
    lease_hash text CHECK (lease_hash ~ '^[0-9a-f]{64}$'),
    finished_at timestamptz,
    result_kind text GENERATED ALWAYS AS ('result') STORED,
    result_id text,
    PRIMARY KEY (owner_hash, job_id),
    FOREIGN KEY (owner_hash, result_kind, result_id) REFERENCES fpl_archive.lab_objects(owner_hash, kind, object_id),
    CHECK ((status = 'running') = (lease_hash IS NOT NULL)),
    CHECK ((status = 'complete') = (result_id IS NOT NULL))
);

CREATE INDEX lab_jobs_queue ON fpl_archive.lab_jobs (queued_at) WHERE status IN ('queued', 'running');

ALTER TABLE fpl_archive.lab_objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE fpl_archive.lab_objects FORCE ROW LEVEL SECURITY;
ALTER TABLE fpl_archive.lab_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE fpl_archive.lab_jobs FORCE ROW LEVEL SECURITY;

CREATE POLICY lab_objects_owner ON fpl_archive.lab_objects TO fpl_contract_client
    USING (owner_hash = current_setting('fpl_archive.owner', true) AND current_setting('fpl_archive.track', true) = 'model_lab')
    WITH CHECK (owner_hash = current_setting('fpl_archive.owner', true) AND current_setting('fpl_archive.track', true) = 'model_lab');
CREATE POLICY lab_jobs_owner ON fpl_archive.lab_jobs TO fpl_contract_client
    USING (owner_hash = current_setting('fpl_archive.owner', true) AND current_setting('fpl_archive.track', true) = 'model_lab')
    WITH CHECK (owner_hash = current_setting('fpl_archive.owner', true) AND current_setting('fpl_archive.track', true) = 'model_lab');

CREATE ROLE fpl_lab_queue NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT fpl_lab_queue TO CURRENT_USER;
GRANT USAGE ON SCHEMA fpl_archive TO fpl_lab_queue;
GRANT SELECT, INSERT ON fpl_archive.lab_objects TO fpl_contract_client;
GRANT SELECT, INSERT, UPDATE ON fpl_archive.lab_jobs TO fpl_contract_client;
GRANT SELECT, UPDATE ON fpl_archive.lab_jobs TO fpl_lab_queue;
CREATE POLICY lab_jobs_worker ON fpl_archive.lab_jobs TO fpl_lab_queue USING (true) WITH CHECK (true);
