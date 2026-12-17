-- =============================================================
-- Time-Windowed Earthquake Data Platform - DDL Supabase (PostgreSQL)
-- Jalankan sekali di Supabase > SQL Editor. Aman dijalankan ulang.
-- =============================================================

-- 1. Fact table: satu baris per event valid
CREATE TABLE IF NOT EXISTS public.earthquakes_clean (
    id                 text PRIMARY KEY,
    magnitude          double precision NOT NULL CHECK (magnitude >= 0),
    place              text,
    country            text NOT NULL,
    region_detail      text,
    event_time         timestamptz NOT NULL,
    event_date         date NOT NULL,
    event_hour         smallint NOT NULL CHECK (event_hour BETWEEN 0 AND 23),
    day_of_week        text NOT NULL,
    longitude          double precision NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    latitude           double precision NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    depth_km           double precision NOT NULL CHECK (depth_km >= 0),
    magnitude_category text NOT NULL CHECK (magnitude_category IN ('Minor','Light','Moderate','Strong')),
    depth_category     text NOT NULL CHECK (depth_category IN ('Shallow','Intermediate','Deep')),
    magnitude_type     text,
    alert              text,
    tsunami            smallint NOT NULL DEFAULT 0,
    significance       integer,
    event_type         text,
    updated_at         timestamptz,
    last_run_id        uuid NOT NULL,
    loaded_at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_clean_time     ON public.earthquakes_clean (event_time);
CREATE INDEX IF NOT EXISTS ix_clean_country  ON public.earthquakes_clean (country);
CREATE INDEX IF NOT EXISTS ix_clean_mag      ON public.earthquakes_clean (magnitude);

-- 2. Quarantine: record yang ditolak beserta alasannya
CREATE TABLE IF NOT EXISTS public.earthquakes_rejected (
    record_key       text PRIMARY KEY,
    id               text,
    reject_reasons   text NOT NULL,
    raw_record       jsonb NOT NULL,
    event_time       timestamptz,
    window_start_utc timestamptz NOT NULL,
    window_end_utc   timestamptz NOT NULL,
    last_run_id      uuid NOT NULL,
    rejected_at      timestamptz NOT NULL DEFAULT now()
);

-- 3. Summary tables (dihitung ulang dari seluruh fact table pada setiap run)
CREATE TABLE IF NOT EXISTS public.summary_magnitude (
    magnitude_category text PRIMARY KEY,
    total_events bigint NOT NULL, avg_magnitude double precision,
    max_magnitude double precision, avg_significance double precision, tsunami_events bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS public.summary_depth (
    depth_category text PRIMARY KEY,
    total_events bigint NOT NULL, avg_magnitude double precision,
    max_magnitude double precision, avg_significance double precision, tsunami_events bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS public.summary_hourly (
    event_date date NOT NULL, event_hour smallint NOT NULL,
    total_events bigint NOT NULL, avg_magnitude double precision,
    max_magnitude double precision, avg_significance double precision, tsunami_events bigint NOT NULL,
    PRIMARY KEY (event_date, event_hour)
);
CREATE TABLE IF NOT EXISTS public.summary_country (
    country text PRIMARY KEY,
    total_events bigint NOT NULL, avg_magnitude double precision,
    max_magnitude double precision, avg_significance double precision, tsunami_events bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS public.summary_cross (
    country text NOT NULL, depth_category text NOT NULL, magnitude_category text NOT NULL,
    total_events bigint NOT NULL, avg_magnitude double precision,
    max_magnitude double precision, avg_significance double precision, tsunami_events bigint NOT NULL,
    PRIMARY KEY (country, depth_category, magnitude_category)
);

-- 4. Audit: satu baris per eksekusi pipeline
CREATE TABLE IF NOT EXISTS public.pipeline_runs (
    run_id                 uuid PRIMARY KEY,
    started_at             timestamptz NOT NULL,
    window_start_utc       timestamptz NOT NULL,
    window_end_utc         timestamptz NOT NULL,
    raw_count              integer NOT NULL DEFAULT 0,
    clean_count            integer NOT NULL DEFAULT 0,
    rejected_count         integer NOT NULL DEFAULT 0,
    inserted_count         integer NOT NULL DEFAULT 0,
    updated_count          integer NOT NULL DEFAULT 0,
    removed_count          integer NOT NULL DEFAULT 0,
    reject_breakdown       jsonb,
    execution_duration_sec double precision NOT NULL,
    status                 text NOT NULL CHECK (status IN ('SUCCESS','FAILED')),
    error_message          text
);

-- 5. Keamanan: aktifkan RLS agar tabel tidak terbuka lewat Data API (anon key).
--    Pipeline memakai role postgres (pemilik tabel) sehingga tidak terpengaruh.
--    Dashboard memakai role read-only. GANTI password di bawah sebelum dijalankan.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dashboard_reader') THEN
        CREATE ROLE dashboard_reader LOGIN PASSWORD 'GANTI_PASSWORD_INI';
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO dashboard_reader;

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['earthquakes_clean','earthquakes_rejected','summary_magnitude','summary_depth',
                             'summary_hourly','summary_country','summary_cross','pipeline_runs']
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('GRANT SELECT ON public.%I TO dashboard_reader', t);
        EXECUTE format('DROP POLICY IF EXISTS dashboard_read ON public.%I', t);
        EXECUTE format('CREATE POLICY dashboard_read ON public.%I FOR SELECT TO dashboard_reader USING (true)', t);
    END LOOP;
END $$;
