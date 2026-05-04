"""
Türkiye Deprem Haritası
=======================
USGS API'sinden son N günün deprem verisini çeker,
interaktif Folium haritası ve analiz grafikleri üretir.

Kullanım:
    python earthquake_map.py
    python earthquake_map.py --days 60 --min-mag 2.0
"""

import argparse
import os
import sys
from datetime import datetime, timedelta

import folium
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd
import requests
from folium.plugins import HeatMap, MarkerCluster

# ── Sabitler ─────────────────────────────────────────────────────────────────

TURKEY_BOUNDS = {
    "minlatitude": 35.5,
    "maxlatitude": 43.0,
    "minlongitude": 25.5,
    "maxlongitude": 45.0,
}

OUTPUT_DIR = "output"
USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"


# ── Renk Yardımcıları ─────────────────────────────────────────────────────────

def magnitude_color(mag: float) -> str:
    """Büyüklüğe göre marker rengi döndürür."""
    if mag < 2.5:
        return "#3498db"   # mavi   — küçük
    elif mag < 3.5:
        return "#2ecc71"   # yeşil  — orta-küçük
    elif mag < 4.5:
        return "#f39c12"   # turuncu — orta
    elif mag < 5.5:
        return "#e74c3c"   # kırmızı — büyük
    else:
        return "#8e44ad"   # mor     — çok büyük


def depth_color(depth: float) -> str:
    """Derinliğe göre marker rengi döndürür."""
    if depth < 10:
        return "#e74c3c"   # kırmızı — çok sığ
    elif depth < 35:
        return "#f39c12"   # turuncu — sığ
    elif depth < 70:
        return "#3498db"   # mavi    — orta
    else:
        return "#2c3e50"   # lacivert — derin


def magnitude_radius(mag: float) -> float:
    """Büyüklükten marker yarıçapı (px) hesaplar."""
    return max(3.0, (mag ** 2.5) * 0.8)


# ── Veri Çekme ────────────────────────────────────────────────────────────────

def fetch_earthquakes(days: int = 365, min_magnitude: float = 4.0) -> pd.DataFrame:
    """
    USGS Earthquake Catalog API'sinden Türkiye bölgesi depremlerini çeker.

    Args:
        days:          Kaç günlük geçmiş veri isteniyor
        min_magnitude: Minimum büyüklük eşiği

    Returns:
        Temizlenmiş deprem DataFrame'i
    """
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(days=days)

    params = {
        "format": "geojson",
        "starttime": start_time.strftime("%Y-%m-%d"),
        "endtime": end_time.strftime("%Y-%m-%d"),
        "minmagnitude": min_magnitude,
        "orderby": "time",
        **TURKEY_BOUNDS,
    }

    print(f"USGS API'den son {days} günlük veri çekiliyor...")
    try:
        response = requests.get(USGS_URL, params=params, timeout=30)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"HATA: API isteği başarısız — {e}", file=sys.stderr)
        sys.exit(1)

    features = response.json().get("features", [])
    print(f"  {len(features)} deprem kaydı bulundu.")

    records = []
    for feature in features:
        props = feature["properties"]
        lon, lat, depth = feature["geometry"]["coordinates"]
        records.append(
            {
                "magnitude": props.get("mag"),
                "place": props.get("place", "Bilinmiyor"),
                "time": datetime.utcfromtimestamp(props["time"] / 1000),
                "depth_km": round(depth, 2),
                "latitude": lat,
                "longitude": lon,
                "usgs_url": props.get("url", ""),
                "alert": props.get("alert"),
            }
        )

    df = pd.DataFrame(records).dropna(subset=["magnitude", "latitude", "longitude"])

    df["depth_category"] = pd.cut(
        df["depth_km"],
        bins=[0, 10, 35, 70, 1000],
        labels=["Çok Sığ (0-10 km)", "Sığ (10-35 km)", "Orta (35-70 km)", "Derin (70+ km)"],
    )

    return df


# ── İnteraktif Harita ─────────────────────────────────────────────────────────

def build_map(df: pd.DataFrame, days: int) -> str:
    """
    Folium ile çok katmanlı interaktif HTML haritası oluşturur.

    Katmanlar:
        - Büyüklüğe Göre  : Renk + boyut büyüklükle orantılı
        - Derinliğe Göre   : Renk derinliği temsil eder
        - Isı Haritası     : Aktivite yoğunluğu
        - Küme (M4+)       : M4.0 ve üzeri kümelenmiş markerlar
    """
    center_lat = df["latitude"].mean()
    center_lon = df["longitude"].mean()

    m = folium.Map(location=[center_lat, center_lon], zoom_start=6, tiles=None)

    # Temel harita katmanları
    folium.TileLayer("CartoDB positron",   name="Açık Harita",   control=True).add_to(m)
    folium.TileLayer("CartoDB dark_matter", name="Koyu Harita",  control=True).add_to(m)
    folium.TileLayer("OpenStreetMap",       name="OpenStreetMap", control=True).add_to(m)

    # ── Katman 1: Büyüklüğe göre ─────────────────────────────────────────────
    mag_group = folium.FeatureGroup(name="Büyüklüğe Göre", show=True)
    for _, row in df.iterrows():
        popup_html = f"""
        <div style="font-family:Arial,sans-serif; min-width:220px; font-size:13px;">
            <h4 style="margin:0 0 8px; color:#2c3e50;">M{row['magnitude']:.1f} Deprem</h4>
            <table style="width:100%; border-collapse:collapse;">
                <tr><td style="color:#666; padding:3px 0;"><b>Konum</b></td>
                    <td style="padding:3px 0;">{row['place']}</td></tr>
                <tr><td style="color:#666; padding:3px 0;"><b>Tarih (UTC)</b></td>
                    <td style="padding:3px 0;">{row['time'].strftime('%d.%m.%Y %H:%M')}</td></tr>
                <tr><td style="color:#666; padding:3px 0;"><b>Derinlik</b></td>
                    <td style="padding:3px 0;">{row['depth_km']:.1f} km — {row['depth_category']}</td></tr>
            </table>
            <a href="{row['usgs_url']}" target="_blank"
               style="display:inline-block; margin-top:8px; font-size:12px; color:#3498db;">
               USGS'de Detayları Gör →</a>
        </div>
        """
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=magnitude_radius(row["magnitude"]),
            color=magnitude_color(row["magnitude"]),
            fill=True,
            fill_color=magnitude_color(row["magnitude"]),
            fill_opacity=0.75,
            weight=0.8,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"M{row['magnitude']:.1f} | {row['depth_km']:.0f} km derinlik",
        ).add_to(mag_group)
    mag_group.add_to(m)

    # ── Katman 2: Derinliğe göre ──────────────────────────────────────────────
    depth_group = folium.FeatureGroup(name="Derinliğe Göre", show=False)
    for _, row in df.iterrows():
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=magnitude_radius(row["magnitude"]),
            color=depth_color(row["depth_km"]),
            fill=True,
            fill_color=depth_color(row["depth_km"]),
            fill_opacity=0.75,
            weight=0.8,
            tooltip=f"M{row['magnitude']:.1f} | {row['depth_km']:.0f} km derinlik",
        ).add_to(depth_group)
    depth_group.add_to(m)

    # ── Katman 3: Isı haritası ────────────────────────────────────────────────
    heat_group = folium.FeatureGroup(name="Isı Haritası", show=False)
    heat_data = [
        [row["latitude"], row["longitude"], row["magnitude"]]
        for _, row in df.iterrows()
    ]
    HeatMap(heat_data, radius=15, blur=12, max_zoom=9).add_to(heat_group)
    heat_group.add_to(m)

    # ── Katman 4: M4+ kümeleri ────────────────────────────────────────────────
    cluster_group = folium.FeatureGroup(name="Küme (M4.0+)", show=False)
    marker_cluster = MarkerCluster().add_to(cluster_group)
    big_quakes = df[df["magnitude"] >= 4.0]
    for _, row in big_quakes.iterrows():
        folium.Marker(
            location=[row["latitude"], row["longitude"]],
            popup=f"M{row['magnitude']:.1f} — {row['place']}",
            icon=folium.Icon(color="red", icon="exclamation-sign"),
        ).add_to(marker_cluster)
    cluster_group.add_to(m)

    # ── Açıklama kutusu (legend) ──────────────────────────────────────────────
    legend_html = f"""
    <div style="position:fixed; bottom:30px; left:30px; z-index:1000;
                background:white; border-radius:10px; padding:14px 18px;
                box-shadow:0 2px 10px rgba(0,0,0,0.18); font-family:Arial; font-size:12px;
                min-width:160px;">
        <b style="font-size:13px; color:#2c3e50;">Büyüklük Skalası</b>
        <div style="margin-top:10px; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="display:inline-block; width:10px; height:10px; border-radius:50%;
                      background:#3498db;"></span> &lt; 2.5
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="display:inline-block; width:13px; height:13px; border-radius:50%;
                      background:#2ecc71;"></span> 2.5 – 3.5
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="display:inline-block; width:17px; height:17px; border-radius:50%;
                      background:#f39c12;"></span> 3.5 – 4.5
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="display:inline-block; width:21px; height:21px; border-radius:50%;
                      background:#e74c3c;"></span> 4.5 – 5.5
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="display:inline-block; width:25px; height:25px; border-radius:50%;
                      background:#8e44ad;"></span> ≥ 5.5
            </div>
        </div>
        <div style="margin-top:10px; padding-top:8px; border-top:1px solid #eee;
                    font-size:10px; color:#999;">
            Kaynak: USGS Earthquake Catalog<br>
            Son {days} gün · Min M{df['magnitude'].min():.1f}
        </div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    folium.LayerControl(collapsed=False).add_to(m)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    map_path = os.path.join(OUTPUT_DIR, "turkey_earthquakes.html")
    m.save(map_path)
    print(f"  Harita kaydedildi → {map_path}")
    return map_path


# ── Analiz Grafikleri ─────────────────────────────────────────────────────────

def build_charts(df: pd.DataFrame, days: int) -> str:
    """
    4 panelli matplotlib analiz panosu oluşturur:
        1. Büyüklük dağılım histogramı
        2. Günlük deprem sayısı zaman serisi
        3. Derinlik kategorisi pasta grafiği
        4. En güçlü 10 deprem yatay çubuk grafiği
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        f"Türkiye Deprem Analizi — Son {days} Gün  ({df['time'].min().strftime('%d.%m.%Y')} – {df['time'].max().strftime('%d.%m.%Y')})",
        fontsize=15,
        fontweight="bold",
        y=0.99,
    )
    fig.patch.set_facecolor("#f4f6f8")
    for ax in axes.flat:
        ax.set_facecolor("#ffffff")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    bar_palette = ["#3498db", "#3498db", "#2ecc71", "#2ecc71",
                   "#f39c12", "#f39c12", "#e74c3c", "#e74c3c", "#8e44ad", "#8e44ad"]

    # ── Panel 1: Büyüklük histogramı ──────────────────────────────────────────
    ax1 = axes[0, 0]
    bins = np.arange(df["magnitude"].min() // 0.5 * 0.5, df["magnitude"].max() + 0.6, 0.5)
    n, bin_edges, patches = ax1.hist(df["magnitude"], bins=bins,
                                      edgecolor="white", linewidth=0.8)
    for patch in patches:
        mid = (patch.get_x() + patch.get_width() / 2)
        patch.set_facecolor(magnitude_color(mid))
        patch.set_alpha(0.9)
    ax1.set_xlabel("Büyüklük (Mw)", fontsize=11)
    ax1.set_ylabel("Deprem Sayısı", fontsize=11)
    ax1.set_title("Büyüklük Dağılımı", fontsize=12, fontweight="bold")
    ax1.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax1.grid(axis="y", alpha=0.3)
    total_text = f"n = {len(df)}"
    ax1.text(0.97, 0.95, total_text, transform=ax1.transAxes, ha="right",
             va="top", fontsize=10, color="#666")

    # ── Panel 2: Günlük zaman serisi ──────────────────────────────────────────
    ax2 = axes[0, 1]
    df["date"] = df["time"].dt.normalize()
    daily = df.groupby("date").size().rename("count").reset_index()
    all_dates = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    daily = daily.set_index("date").reindex(all_dates, fill_value=0).reset_index()
    daily.columns = ["date", "count"]

    ax2.fill_between(daily["date"], daily["count"], alpha=0.2, color="#3498db")
    ax2.plot(daily["date"], daily["count"], color="#3498db",
             linewidth=2, marker="o", markersize=4, markerfacecolor="white",
             markeredgewidth=1.5)
    ax2.set_xlabel("Tarih", fontsize=11)
    ax2.set_ylabel("Günlük Deprem Sayısı", fontsize=11)
    ax2.set_title("Zaman Serisi", fontsize=12, fontweight="bold")
    ax2.yaxis.set_major_locator(MaxNLocator(integer=True))
    if days <= 60:
        ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        ax2.xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
    else:
        ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax2.xaxis.set_major_locator(mdates.MonthLocator())
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=30, ha="right")
    ax2.grid(axis="y", alpha=0.3)

    # ── Panel 3: Derinlik pasta ───────────────────────────────────────────────
    ax3 = axes[1, 0]
    ax3.set_facecolor("#ffffff")
    depth_counts = df["depth_category"].value_counts()
    pie_colors = ["#e74c3c", "#f39c12", "#3498db", "#2c3e50"]
    wedges, texts, autotexts = ax3.pie(
        depth_counts.values,
        labels=depth_counts.index,
        autopct="%1.1f%%",
        colors=pie_colors[: len(depth_counts)],
        startangle=90,
        pctdistance=0.82,
        wedgeprops={"linewidth": 1.5, "edgecolor": "white"},
    )
    for text in texts:
        text.set_fontsize(9)
    for at in autotexts:
        at.set_fontsize(9)
        at.set_color("white")
        at.set_fontweight("bold")
    ax3.set_title("Derinlik Kategorisi Dağılımı", fontsize=12, fontweight="bold")

    # ── Panel 4: En güçlü 10 deprem ──────────────────────────────────────────
    ax4 = axes[1, 1]
    top10 = df.nlargest(10, "magnitude").copy()
    top10["label"] = top10["place"].str[:40]
    bar_colors = [magnitude_color(m) for m in top10["magnitude"]]
    bars = ax4.barh(
        range(len(top10)), top10["magnitude"],
        color=bar_colors, edgecolor="white", height=0.65, alpha=0.9,
    )
    ax4.set_yticks(range(len(top10)))
    ax4.set_yticklabels(top10["label"], fontsize=8.5)
    ax4.set_xlabel("Büyüklük (Mw)", fontsize=11)
    ax4.set_title("En Güçlü 10 Deprem", fontsize=12, fontweight="bold")
    for bar, mag in zip(bars, top10["magnitude"]):
        ax4.text(
            bar.get_width() + 0.03,
            bar.get_y() + bar.get_height() / 2,
            f"M{mag:.1f}",
            va="center", ha="left", fontsize=9, fontweight="bold",
        )
    ax4.set_xlim(0, top10["magnitude"].max() + 0.6)
    ax4.invert_yaxis()
    ax4.grid(axis="x", alpha=0.3)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    chart_path = os.path.join(OUTPUT_DIR, "analysis_charts.png")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    plt.savefig(chart_path, dpi=150, bbox_inches="tight", facecolor="#f4f6f8")
    plt.close()
    print(f"  Grafikler kaydedildi → {chart_path}")
    return chart_path


# ── Özet ──────────────────────────────────────────────────────────────────────

def print_summary(df: pd.DataFrame, days: int) -> None:
    m4_plus = len(df[df["magnitude"] >= 4.0])
    m5_plus = len(df[df["magnitude"] >= 5.0])
    print("\n" + "═" * 52)
    print("  ÖZET İSTATİSTİKLER")
    print("═" * 52)
    print(f"  Analiz dönemi         : Son {days} gün")
    print(f"  Toplam deprem sayısı  : {len(df)}")
    print(f"  En büyük deprem       : M{df['magnitude'].max():.1f}")
    print(f"  Ortalama büyüklük     : M{df['magnitude'].mean():.2f}")
    print(f"  Medyan büyüklük       : M{df['magnitude'].median():.2f}")
    print(f"  M4.0+ deprem sayısı   : {m4_plus}")
    print(f"  M5.0+ deprem sayısı   : {m5_plus}")
    print(f"  Ortalama derinlik     : {df['depth_km'].mean():.1f} km")
    print("═" * 52 + "\n")


# ── Giriş Noktası ─────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Türkiye Deprem Haritası — USGS verileriyle interaktif görselleştirme"
    )
    parser.add_argument("--days", type=int, default=365,
                        help="Kaç günlük veri çekilecek (varsayılan: 365)")
    parser.add_argument("--min-mag", type=float, default=4.0,
                        help="Minimum büyüklük eşiği (varsayılan: 4.0)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print("\nTürkiye Deprem Haritası")
    print("=" * 40)

    df = fetch_earthquakes(days=args.days, min_magnitude=args.min_mag)
    print_summary(df, days=args.days)

    print("Harita oluşturuluyor...")
    build_map(df, days=args.days)

    print("Grafikler oluşturuluyor...")
    build_charts(df, days=args.days)

    print("\nTamamlandı! Çıktılar:")
    print(f"  output/turkey_earthquakes.html  — tarayıcıda açın")
    print(f"  output/analysis_charts.png      — analiz grafikleri\n")


if __name__ == "__main__":
    main()