-- Optional Model Lab migration. The production migration ledger stays independent.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'fpl_contract_client') THEN
        CREATE ROLE fpl_contract_client NOLOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;
GRANT fpl_contract_client TO CURRENT_USER;

CREATE TABLE fpl_archive.contract_records (
    owner_hash text NOT NULL CHECK (owner_hash ~ '^[0-9a-f]{64}$'),
    track text NOT NULL CHECK (track IN ('production', 'observation', 'model_lab')),
    kind text NOT NULL CHECK (kind IN ('operator_version', 'configuration', 'composition', 'experiment', 'result')),
    record_id text NOT NULL CHECK (record_id = encode(sha256(payload), 'hex')),
    payload bytea NOT NULL CHECK (octet_length(payload) BETWEEN 1 AND 1048576),
    operator_key text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (owner_hash, track, kind, record_id),
    CHECK ((kind = 'operator_version') = (operator_key IS NOT NULL))
);
ALTER TABLE fpl_archive.contract_records ADD UNIQUE (owner_hash, track, operator_key);
ALTER TABLE fpl_archive.contract_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE fpl_archive.contract_records FORCE ROW LEVEL SECURITY;
CREATE POLICY contract_read ON fpl_archive.contract_records FOR SELECT TO fpl_contract_client
    USING (owner_hash = current_setting('fpl_archive.owner', true) AND track = current_setting('fpl_archive.track', true));
CREATE POLICY contract_insert ON fpl_archive.contract_records FOR INSERT TO fpl_contract_client
    WITH CHECK (owner_hash = current_setting('fpl_archive.owner', true) AND track = current_setting('fpl_archive.track', true));

CREATE FUNCTION fpl_archive.check_contract_record() RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
DECLARE
    content jsonb := convert_from(NEW.payload, 'UTF8')::jsonb;
    step jsonb;
    ref text;
    parent_kind text;
    version_key text;
BEGIN
    IF jsonb_typeof(content) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Contract record must contain a JSON object' USING ERRCODE = '23514';
    END IF;

    CASE NEW.kind
        WHEN 'operator_version' THEN
            IF content->>'operator_id' IS DISTINCT FROM NEW.operator_key
                OR NEW.operator_key !~ '^[a-z][a-z0-9._-]*@[0-9]+\.[0-9]+\.[0-9]+$'
                OR COALESCE(content->>'source_revision', '') !~ '^[0-9a-f]{40}$'
                OR COALESCE(content->>'port_sha256', '') !~ '^[0-9a-f]{64}$'
                OR COALESCE(content->>'adapter_sha256', '') !~ '^[0-9a-f]{64}$' THEN
                RAISE EXCEPTION 'Invalid operator version record' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        WHEN 'configuration' THEN
            ref := content->>'operator_ref';
            parent_kind := 'operator_version';
            IF jsonb_typeof(content->'parameters') IS DISTINCT FROM 'object' THEN
                RAISE EXCEPTION 'Configuration parameters must be an object' USING ERRCODE = '23514';
            END IF;
        WHEN 'composition' THEN
            IF jsonb_typeof(content->'steps') IS DISTINCT FROM 'array' THEN
                RAISE EXCEPTION 'Composition requires ordered steps' USING ERRCODE = '23514';
            END IF;
            IF jsonb_array_length(content->'steps') NOT BETWEEN 1 AND 32
                OR COALESCE(content->>'origin_forecast_sha256', '') !~ '^[0-9a-f]{64}$'
                OR COALESCE(content->>'rng_profile', '') = '' THEN
                RAISE EXCEPTION 'Composition is outside the supported scope' USING ERRCODE = '23514';
            END IF;
            IF (SELECT count(DISTINCT s->>'role') FROM jsonb_array_elements(content->'steps') AS steps(s))
                <> jsonb_array_length(content->'steps') THEN
                RAISE EXCEPTION 'Composition stage roles must be explicit and unique' USING ERRCODE = '23514';
            END IF;
            FOR step IN SELECT * FROM jsonb_array_elements(content->'steps') LOOP
                SELECT version.operator_key INTO version_key
                FROM fpl_archive.contract_records AS cfg
                JOIN fpl_archive.contract_records AS version
                  ON version.owner_hash = cfg.owner_hash AND version.track = cfg.track
                 AND version.kind = 'operator_version'
                 AND version.record_id = (convert_from(cfg.payload, 'UTF8')::jsonb)->>'operator_ref'
                WHERE cfg.owner_hash = NEW.owner_hash AND cfg.track = NEW.track
                  AND cfg.kind = 'configuration' AND cfg.record_id = step->>'configuration_ref';
                IF NOT FOUND OR version_key IS DISTINCT FROM step->>'operator_id' THEN
                    RAISE EXCEPTION 'Unresolved or incompatible stage configuration' USING ERRCODE = '23503';
                END IF;
            END LOOP;
            RETURN NEW;
        WHEN 'experiment' THEN
            ref := content->>'composition_ref';
            parent_kind := 'composition';
            IF COALESCE(content->>'synthetic_manager_sha256', '') !~ '^[0-9a-f]{64}$' THEN
                RAISE EXCEPTION 'Experiment requires a synthetic starting state digest' USING ERRCODE = '23514';
            END IF;
        WHEN 'result' THEN
            ref := content->>'experiment_ref';
            parent_kind := 'experiment';
            IF COALESCE(content->>'recommendation_sha256', '') !~ '^[0-9a-f]{64}$'
                OR COALESCE(content->>'output_forecast_sha256', '') !~ '^[0-9a-f]{64}$'
                OR jsonb_typeof(content->'decision_gw') IS DISTINCT FROM 'number'
                OR COALESCE(content->>'decision_gw', '') !~ '^([1-9]|[12][0-9]|3[0-8])$' THEN
                RAISE EXCEPTION 'Result requires recommendation and forecast digests and a decision gameweek' USING ERRCODE = '23514';
            END IF;
    END CASE;

    IF ref IS NULL OR NOT EXISTS (
        SELECT FROM fpl_archive.contract_records
         WHERE owner_hash = NEW.owner_hash AND track = NEW.track AND kind = parent_kind AND record_id = ref
    ) THEN
        RAISE EXCEPTION 'Unresolved contract reference within owner and track' USING ERRCODE = '23503';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER require_contract_references
    BEFORE INSERT ON fpl_archive.contract_records
    FOR EACH ROW EXECUTE FUNCTION fpl_archive.check_contract_record();

REVOKE ALL ON fpl_archive.contract_records FROM PUBLIC;
REVOKE ALL ON FUNCTION fpl_archive.check_contract_record() FROM PUBLIC;
GRANT USAGE ON SCHEMA fpl_archive TO fpl_contract_client;
GRANT SELECT, INSERT ON fpl_archive.contract_records TO fpl_contract_client;
GRANT EXECUTE ON FUNCTION fpl_archive.check_contract_record() TO fpl_contract_client;
