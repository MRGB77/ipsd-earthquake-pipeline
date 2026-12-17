# Time-Windowed Earthquake Data Platform

USGS FDSN API → PySpark (Google Colab) → Supabase PostgreSQL (Session Pooler) → Streamlit Community Cloud

## Link (isi sebelum dikumpulkan)
- Repository GitHub: `<URL>`
- Aplikasi Streamlit: `<URL>`
- Kelompok / anggota / NIM: `<isi>`

## Struktur
| Path | Isi |
|---|---|
| `ETL_Earthquake_Pipeline.ipynb` | Ingestion, quality gate, enrichment, load, audit, analisis |
| `sql/schema.sql` | DDL tabel, index, RLS, role read-only |
| `sql/verification.sql` | Query bukti verifikasi |
| `app.py`, `requirements.txt` | Dashboard |
| `.streamlit/secrets.toml.example` | Contoh secrets |

## Cara menjalankan
1. **Supabase**: buat project. Buka `sql/schema.sql`, ganti `GANTI_PASSWORD_INI`, jalankan di SQL Editor. Ambil host/user dari *Connect → Session pooler* (port 5432).
2. **Colab**: upload notebook, isi 🔑 Secrets `SUPABASE_HOST`, `SUPABASE_PORT`, `SUPABASE_DB`, `SUPABASE_USER` (`postgres.<project-ref>`), `SUPABASE_PASSWORD`. *Run all*, lalu *File → Download → .ipynb* agar output tersimpan.
3. **Verifikasi**: jalankan `sql/verification.sql` satu query per satu query dan screenshot.
4. **GitHub**: buat repo publik, upload folder ini.
5. **Streamlit Cloud**: *New app* → pilih repo → `app.py`; tempel secrets (user `dashboard_reader.<project-ref>`).

## Aturan data
- Magnitudo: Minor <4 ≤ Light <5 ≤ Moderate <6 ≤ Strong
- Kedalaman: Shallow <70 km ≤ Intermediate ≤300 km < Deep
- Window: inklusif sampai detik terakhir `WINDOW_END`
- Record ditolak: tersimpan di `earthquakes_rejected` beserta alasannya
