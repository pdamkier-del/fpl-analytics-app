-- Database connections used by archive requests assume this restricted role.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'fpl_archive_client') THEN
        CREATE ROLE fpl_archive_client NOLOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;
GRANT fpl_archive_client TO CURRENT_USER;

CREATE TABLE fpl_archive.records (
    owner_hash text NOT NULL CHECK (owner_hash ~ '^[0-9a-f]{64}$'),
    track text NOT NULL CHECK (track IN ('production', 'observation', 'model_lab')),
    kind text NOT NULL CHECK (kind ~ '^[a-z][a-z_]{0,39}$'),
    record_id text NOT NULL CHECK (record_id ~ '^[0-9a-f]{64}$'),
    payload bytea NOT NULL CHECK (octet_length(payload) <= 1048576),
    payload_sha256 text NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz,
    PRIMARY KEY (owner_hash, track, kind, record_id),
    CHECK (expires_at IS NULL OR created_at < expires_at)
);
ALTER TABLE fpl_archive.records ENABLE ROW LEVEL SECURITY;
ALTER TABLE fpl_archive.records FORCE ROW LEVEL SECURITY;
CREATE POLICY archive_read ON fpl_archive.records FOR SELECT TO fpl_archive_client
    USING (owner_hash = current_setting('fpl_archive.owner', true));
CREATE POLICY archive_insert ON fpl_archive.records FOR INSERT TO fpl_archive_client
    WITH CHECK (owner_hash = current_setting('fpl_archive.owner', true));
REVOKE ALL ON SCHEMA fpl_archive FROM PUBLIC;
REVOKE ALL ON fpl_archive.records FROM PUBLIC;
GRANT USAGE ON SCHEMA fpl_archive TO fpl_archive_client;
GRANT SELECT, INSERT ON fpl_archive.records TO fpl_archive_client;
