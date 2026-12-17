"""Dashboard analitik gempa - membaca dari Supabase PostgreSQL (tidak memanggil API USGS)."""
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

st.set_page_config(page_title="Earthquake Data Platform", page_icon="🌍", layout="wide")

MAG_ORDER = ["Minor", "Light", "Moderate", "Strong"]
DEPTH_ORDER = ["Shallow", "Intermediate", "Deep"]
MAG_COLORS = {"Minor": "#9ecae1", "Light": "#4292c6", "Moderate": "#fd8d3c", "Strong": "#cb181d"}
DEPTH_COLORS = {"Shallow": "#d95f02", "Intermediate": "#7570b3", "Deep": "#1b9e77"}
SUMMARY_TABLES = ["summary_magnitude", "summary_depth", "summary_hourly", "summary_country", "summary_cross"]


@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]
    url = URL.create(
        "postgresql+psycopg2",
        username=cfg["user"], password=cfg["password"],
        host=cfg["host"], port=int(cfg["port"]), database=cfg["dbname"],
        query={"sslmode": cfg.get("sslmode", "require")},
    )
    return create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=1,
                         connect_args={"options": "-c timezone=UTC"})


@st.cache_data(ttl=300, show_spinner="Memuat data dari Supabase...")
def load_data():
    with get_engine().connect() as conn:
        read = lambda q: pd.read_sql(text(q), conn)
        fact = read("SELECT * FROM public.earthquakes_clean ORDER BY event_time DESC")
        runs = read("SELECT * FROM public.pipeline_runs ORDER BY started_at DESC LIMIT 100")
        summaries = {t: read(f"SELECT * FROM public.{t}") for t in SUMMARY_TABLES}
    fact["event_time"] = pd.to_datetime(fact["event_time"], utc=True).dt.tz_localize(None)  # naive = UTC
    fact["alert"] = fact["alert"].fillna("none")
    fact["event_type"] = fact["event_type"].fillna("unknown")
    return fact, runs, summaries


st.title("🌍 Global Earthquake Data Platform")
st.caption("USGS API → PySpark (Google Colab) → Supabase PostgreSQL → Streamlit Cloud · semua waktu dalam UTC")

if st.button("🔄 Muat ulang data"):
    load_data.clear()

try:
    df, runs, summaries = load_data()
except Exception as exc:
    st.error(f"Gagal terhubung ke database ({type(exc).__name__}). Periksa Streamlit Secrets dan status proyek Supabase.")
    st.stop()

if df.empty:
    st.warning("Tabel earthquakes_clean masih kosong. Jalankan notebook ETL terlebih dahulu.")
    st.stop()

# ---------------- Filter ----------------
sb = st.sidebar
sb.header("Filter")

t_min = df["event_time"].min().floor("h").to_pydatetime()
t_max = df["event_time"].max().ceil("h").to_pydatetime()
if t_min == t_max:
    t_max = t_min + pd.Timedelta(hours=1)
t_from, t_to = sb.slider("Rentang waktu (UTC)", min_value=t_min, max_value=t_max,
                         value=(t_min, t_max), step=pd.Timedelta(hours=1).to_pytimedelta(),
                         format="DD MMM HH:mm")

countries = sb.multiselect("Negara / wilayah", sorted(df["country"].unique()), placeholder="Semua")

mag_hi = float(max(df["magnitude"].max(), 0.1))
mag_range = sb.slider("Magnitudo", 0.0, mag_hi, (0.0, mag_hi))
mag_cats = sb.multiselect("Kategori magnitudo", MAG_ORDER, default=MAG_ORDER,
                          help="Minor <4 · Light 4–4.9 · Moderate 5–5.9 · Strong ≥6")

depth_hi = float(max(df["depth_km"].max(), 1.0))
depth_range = sb.slider("Kedalaman (km)", 0.0, depth_hi, (0.0, depth_hi))
depth_cats = sb.multiselect("Kategori kedalaman", DEPTH_ORDER, default=DEPTH_ORDER,
                            help="Shallow <70 km · Intermediate 70–300 km · Deep >300 km")

sb.subheader("Risiko")
tsunami = sb.radio("Flag tsunami", ["Semua", "Ya", "Tidak"], horizontal=True)
alerts = sb.multiselect("Alert PAGER", sorted(df["alert"].unique()), placeholder="Semua")
types = sb.multiselect("Tipe event", sorted(df["event_type"].unique()), placeholder="Semua")

mask = (
    df["event_time"].between(t_from, t_to)
    & df["magnitude"].between(*mag_range)
    & df["depth_km"].between(*depth_range)
    & df["magnitude_category"].isin(mag_cats)
    & df["depth_category"].isin(depth_cats)
)
if countries:
    mask &= df["country"].isin(countries)
if tsunami != "Semua":
    mask &= df["tsunami"].eq(1 if tsunami == "Ya" else 0)
if alerts:
    mask &= df["alert"].isin(alerts)
if types:
    mask &= df["event_type"].isin(types)
f = df[mask]

# ---------------- KPI ----------------
k = st.columns(5)
k[0].metric("Event (terfilter)", f"{len(f):,}")
k[1].metric("Total di database", f"{len(df):,}")
k[2].metric("Rata-rata magnitudo", f"{f['magnitude'].mean():.2f}" if len(f) else "–")
k[3].metric("Magnitudo maksimum", f"{f['magnitude'].max():.1f}" if len(f) else "–")
k[4].metric("Event flag tsunami", int(f["tsunami"].sum()))

tab_trend, tab_dist, tab_geo, tab_map, tab_data, tab_wh, tab_runs = st.tabs(
    ["📈 Tren", "📊 Distribusi", "🏳️ Wilayah", "🗺️ Peta", "🔎 Data", "🧱 Summary", "🧾 Riwayat run"])

if f.empty:
    for tab in (tab_trend, tab_dist, tab_geo, tab_map, tab_data):
        tab.info("Tidak ada event yang cocok dengan filter.")
else:
    with tab_trend:
        unit = st.radio("Granularitas", ["Harian", "Per jam"], horizontal=True)
        freq = "D" if unit == "Harian" else "h"
        bucket = f.assign(waktu=f["event_time"].dt.floor(freq))
        counts = bucket.groupby(["waktu", "magnitude_category"]).size().reset_index(name="event")
        st.plotly_chart(px.bar(counts, x="waktu", y="event", color="magnitude_category",
                               category_orders={"magnitude_category": MAG_ORDER}, color_discrete_map=MAG_COLORS,
                               title="Jumlah event per waktu (UTC)"), key="trend")
        hours = f.groupby("event_hour").size().reindex(range(24), fill_value=0).reset_index(name="event")
        st.plotly_chart(px.bar(hours, x="event_hour", y="event", title="Pola jam dalam sehari (UTC)"), key="hours")

    with tab_dist:
        a, b = st.columns(2)
        a.plotly_chart(px.histogram(f, x="magnitude", nbins=40, title="Distribusi magnitudo"), key="h_mag")
        b.plotly_chart(px.histogram(f, x="depth_km", nbins=40, title="Distribusi kedalaman (km)"), key="h_dep")
        cross = f.groupby(["depth_category", "magnitude_category"]).size().reset_index(name="event")
        st.plotly_chart(px.bar(cross, x="depth_category", y="event", color="magnitude_category", barmode="group",
                               log_y=True, title="Kedalaman × magnitudo (skala log)",
                               category_orders={"depth_category": DEPTH_ORDER, "magnitude_category": MAG_ORDER},
                               color_discrete_map=MAG_COLORS),
                        key="cross")
        st.dataframe(f.groupby("depth_category").agg(
            event=("id", "size"), rata_magnitudo=("magnitude", "mean"),
            rata_significance=("significance", "mean"), tsunami=("tsunami", "sum")).round(2))

    with tab_geo:
        by_country = f.groupby("country").agg(
            event=("id", "size"), magnitudo_maks=("magnitude", "max"),
            rata_significance=("significance", "mean"), tsunami=("tsunami", "sum")).reset_index()
        rank = st.selectbox("Urutkan berdasarkan", ["event", "magnitudo_maks", "rata_significance", "tsunami"])
        top = by_country.nlargest(15, rank)
        st.plotly_chart(px.bar(top, x=rank, y="country", orientation="h", title="15 wilayah paling terdampak")
                        .update_yaxes(autorange="reversed", title=None), key="countries")
        st.dataframe(by_country.sort_values(rank, ascending=False).round(2), hide_index=True)

    with tab_map:
        fig = px.scatter_map(f, lat="latitude", lon="longitude", color="depth_category",
                             size=f["magnitude"].clip(lower=0.5) ** 2, size_max=20, zoom=0.7,
                             hover_name="place", map_style="carto-positron", height=600,
                             category_orders={"depth_category": DEPTH_ORDER}, color_discrete_map=DEPTH_COLORS,
                             hover_data={"magnitude": True, "depth_km": True, "event_time": True,
                                         "latitude": False, "longitude": False})
        st.plotly_chart(fig.update_layout(margin=dict(l=0, r=0, t=0, b=0)), key="map")

    with tab_data:
        q = st.text_input("Cari tempat atau ID")
        view = f
        if q:
            view = f[f["place"].str.contains(q, case=False, na=False, regex=False)
                     | f["id"].str.contains(q, case=False, regex=False)]
        st.caption(f"{len(view):,} baris")
        st.dataframe(view.drop(columns=["last_run_id"]), hide_index=True)
        st.download_button("Unduh CSV", view.to_csv(index=False), "earthquakes_filtered.csv", "text/csv")

with tab_wh:
    st.caption("Tabel agregat yang dihitung PySpark atas SELURUH data (tidak terpengaruh filter).")
    name = st.selectbox("Tabel summary", SUMMARY_TABLES)
    st.dataframe(summaries[name], hide_index=True)

with tab_runs:
    st.dataframe(runs, hide_index=True)
