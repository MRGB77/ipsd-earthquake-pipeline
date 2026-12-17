-- Query bukti verifikasi (screenshot hasilnya untuk laporan bagian 5)

SET timezone = 'UTC';

-- A. Jumlah baris per tabel
SELECT 'earthquakes_clean' AS tabel, count(*) FROM public.earthquakes_clean
UNION ALL SELECT 'earthquakes_rejected', count(*) FROM public.earthquakes_rejected
UNION ALL SELECT 'summary_magnitude', count(*) FROM public.summary_magnitude
UNION ALL SELECT 'summary_depth', count(*) FROM public.summary_depth
UNION ALL SELECT 'summary_hourly', count(*) FROM public.summary_hourly
UNION ALL SELECT 'summary_country', count(*) FROM public.summary_country
UNION ALL SELECT 'pipeline_runs', count(*) FROM public.pipeline_runs;

-- B. Nol ID duplikat (jalankan setelah re-run window yang sama)
SELECT count(*) AS total_rows, count(DISTINCT id) AS distinct_ids,
       count(*) - count(DISTINCT id) AS duplicate_ids
FROM public.earthquakes_clean;

-- C. Riwayat run: re-run window yang sama harus menunjukkan inserted_count mendekati 0
SELECT started_at, window_start_utc, window_end_utc, raw_count, clean_count, rejected_count,
       inserted_count, updated_count, removed_count, execution_duration_sec, status
FROM public.pipeline_runs ORDER BY started_at DESC;

-- D. Batas window: event pertama dan terakhir
SELECT min(event_time) AS first_event, max(event_time) AS last_event FROM public.earthquakes_clean;

-- E. Konsistensi summary vs fact (ketiganya harus sama)
SELECT (SELECT count(*) FROM public.earthquakes_clean)        AS fact_rows,
       (SELECT sum(total_events) FROM public.summary_magnitude) AS sum_magnitude,
       (SELECT sum(total_events) FROM public.summary_country)   AS sum_country;

-- F. Alasan penolakan
SELECT reason, count(*) FROM public.earthquakes_rejected,
     LATERAL unnest(string_to_array(reject_reasons, ';')) AS reason
GROUP BY reason ORDER BY count(*) DESC;
