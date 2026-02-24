# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Streamlit Web Dashboard
Tarama sonuçlarını canlı web arayüzünde görselleştirir.

Çalıştırma: streamlit run dashboard.py
"""

import os
import sys
import sqlite3
import pandas as pd
from datetime import datetime

try:
    import streamlit as st
except ImportError:
    print("❌ Streamlit yüklü değil. Yüklemek için: pip install streamlit")
    sys.exit(1)

# Proje kök dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import HISSELER, MIN_SINYAL_SKORU, KADEMELI_KAR_ALMA, STOP_LOSS, SERMAYE
from veritabani import DB_PATH, son_sinyaller, ai_guven_basari, son_backtest_sonuclari


# ============================================================
# SAYFA AYARLARI
# ============================================================
st.set_page_config(
    page_title="BİST Sinyal Sistemi",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# SIDEBAR
# ============================================================
with st.sidebar:
    st.title("📈 BİST Sinyal Sistemi")
    st.markdown("---")

    sayfa = st.radio(
        "📋 Menü",
        ["🏠 Genel Bakış", "📊 Canlı Sinyaller", "🤖 AI Performans", "📈 Backtest Sonuçları"],
        index=0,
    )

    st.markdown("---")
    st.markdown(f"**Takip Edilen:** {len(HISSELER)} hisse")
    st.markdown(f"**Min Skor:** {MIN_SINYAL_SKORU}")
    st.markdown(f"**İlk Hedef:** %{KADEMELI_KAR_ALMA[0]*100:.1f}")
    st.markdown(f"**Son Hedef:** %{KADEMELI_KAR_ALMA[-1]*100:.1f}")
    st.markdown(f"**Stop:** %{STOP_LOSS*100:.1f}")
    st.markdown(f"**Sermaye:** {SERMAYE:,.0f} TL")

    if st.button("🔄 Yenile"):
        st.rerun()


# ============================================================
# VERİ YÜKLEME
# ============================================================

@st.cache_data(ttl=60)
def _sinyal_df(limit: int = 200) -> pd.DataFrame:
    """Son sinyalleri DataFrame olarak döner."""
    rows = son_sinyaller(limit)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


@st.cache_data(ttl=300)
def _ai_basari() -> dict:
    return ai_guven_basari()


@st.cache_data(ttl=300)
def _backtest_df() -> pd.DataFrame:
    rows = son_backtest_sonuclari(50)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


# ============================================================
# SAYFALAR
# ============================================================

if sayfa == "🏠 Genel Bakış":
    st.title("🏠 Genel Bakış")

    df = _sinyal_df(500)

    if df.empty:
        st.info("Henüz sinyal verisi yok. Canlı taramayı başlatın.")
    else:
        # KPI kartları
        col1, col2, col3, col4 = st.columns(4)

        toplam = len(df)
        al_sayisi = len(df[df["karar"] == "AL"]) if "karar" in df.columns else 0
        sat_sayisi = len(df[df["karar"] == "SAT"]) if "karar" in df.columns else 0
        ort_skor = df["skor"].mean() if "skor" in df.columns else 0

        col1.metric("📊 Toplam Sinyal", toplam)
        col2.metric("🟢 AL Sinyali", al_sayisi)
        col3.metric("🔴 SAT Sinyali", sat_sayisi)
        col4.metric("📈 Ort. Skor", f"{ort_skor:.1f}")

        st.markdown("---")

        # Son 20 sinyal tablosu
        st.subheader("📋 Son Sinyaller")
        son20 = df.head(20)[["zaman", "hisse", "skor", "karar", "son_fiyat",
                              "hedef_fiyat", "stop_loss", "ai_karar", "ai_guven"]].copy()
        if not son20.empty:
            st.dataframe(
                son20,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "skor": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100),
                    "son_fiyat": st.column_config.NumberColumn("Fiyat", format="%.2f"),
                    "hedef_fiyat": st.column_config.NumberColumn("Hedef", format="%.2f"),
                    "stop_loss": st.column_config.NumberColumn("Stop", format="%.2f"),
                }
            )

        # Skor dağılımı
        if "skor" in df.columns and len(df) > 1:
            st.subheader("📊 Skor Dağılımı")
            st.bar_chart(df["skor"].value_counts().sort_index())


elif sayfa == "📊 Canlı Sinyaller":
    st.title("📊 Canlı Sinyaller")

    df = _sinyal_df(100)

    if df.empty:
        st.info("Henüz sinyal verisi yok.")
    else:
        # Filtreler
        col1, col2, col3 = st.columns(3)
        with col1:
            karar_filtre = st.multiselect("Karar", ["AL", "SAT", "NÖTR"], default=["AL"])
        with col2:
            min_skor = st.slider("Min Skor", 0, 100, 50)
        with col3:
            hisse_filtre = st.multiselect("Hisse", sorted(df["hisse"].unique().tolist()) if "hisse" in df.columns else [])

        # Filtreleme
        mask = pd.Series([True] * len(df))
        if karar_filtre and "karar" in df.columns:
            mask = mask & df["karar"].isin(karar_filtre)
        if "skor" in df.columns:
            mask = mask & (df["skor"] >= min_skor)
        if hisse_filtre and "hisse" in df.columns:
            mask = mask & df["hisse"].isin(hisse_filtre)

        filtered = df[mask]

        st.markdown(f"**{len(filtered)} sinyal bulundu**")

        if not filtered.empty:
            for _, row in filtered.iterrows():
                karar = row.get("karar", "?")
                color = "green" if karar == "AL" else ("red" if karar == "SAT" else "orange")
                hisse = str(row.get("hisse", "?")).replace(".IS", "")

                with st.expander(f":{color}[{karar}] **{hisse}** — Skor: {row.get('skor', '?')} | "
                                 f"Fiyat: {row.get('son_fiyat', '?')} TL"):
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Fiyat", f"{row.get('son_fiyat', 0):.2f} TL")
                    c2.metric("Hedef", f"{row.get('hedef_fiyat', 0):.2f} TL")
                    c3.metric("Stop", f"{row.get('stop_loss', 0):.2f} TL")
                    c4.metric("RSI", f"{row.get('rsi', 0):.1f}")

                    st.markdown(f"**MACD:** {row.get('macd_durum', '?')}")
                    st.markdown(f"**EMA:** {row.get('ema_durum', '?')}")
                    st.markdown(f"**Hacim:** {row.get('hacim_orani', 0):.1f}x")

                    if row.get("rejim") and row.get("rejim") != "BILINMIYOR":
                        st.markdown(f"**Rejim:** {row.get('rejim')} (Skorları Etkiler)")

                    if row.get("ai_karar"):
                        st.markdown(f"**🤖 AI:** {row.get('ai_karar', '?')} "
                                    f"(Güven: {row.get('ai_guven', '?')}/10)")
                        if row.get("ai_gerekce"):
                            st.info(row.get("ai_gerekce", ""))

                    if row.get("trend_1h"):
                        st.markdown(f"**📈 1H Trend:** {row.get('trend_1h', '?')}")


elif sayfa == "🤖 AI Performans":
    st.title("🤖 AI Güven vs Başarı Analizi")
    st.markdown("AI'ın verdiği güven skoruna göre sinyallerin başarı oranları.")

    basari = _ai_basari()

    if not basari or all(v["toplam"] == 0 for v in basari.values()):
        st.info("Henüz yeterli veri yok. Sinyallerin sonuçları güncellendikçe burada görünecek.")
    else:
        # Tablo
        rows = []
        for guven, data in sorted(basari.items()):
            if data["toplam"] > 0:
                rows.append({
                    "Güven": f"{guven}/10",
                    "Toplam": data["toplam"],
                    "Başarılı": data["basarili"],
                    "Oran (%)": data["oran"],
                })
        if rows:
            tablo_df = pd.DataFrame(rows)
            st.dataframe(tablo_df, use_container_width=True, hide_index=True)

            # Grafik
            st.bar_chart(tablo_df.set_index("Güven")["Oran (%)"])


elif sayfa == "📈 Backtest Sonuçları":
    st.title("📈 Backtest Sonuçları")

    bt_df = _backtest_df()

    if bt_df.empty:
        st.info("Henüz backtest sonucu yok.")
    else:
        st.dataframe(
            bt_df[["zaman", "hisse", "toplam_islem", "kazanan", "kaybeden",
                   "kazanma_yuzdesi", "toplam_kar_zarar", "sharpe_orani",
                   "profit_factor", "max_drawdown"]],
            use_container_width=True,
            hide_index=True,
            column_config={
                "kazanma_yuzdesi": st.column_config.NumberColumn("Kazanma %", format="%.1f%%"),
                "toplam_kar_zarar": st.column_config.NumberColumn("K/Z %", format="%.2f%%"),
                "sharpe_orani": st.column_config.NumberColumn("Sharpe", format="%.2f"),
                "profit_factor": st.column_config.NumberColumn("Profit Factor", format="%.2f"),
                "max_drawdown": st.column_config.NumberColumn("Max DD", format="%.2f%%"),
            }
        )


# Footer
st.markdown("---")
st.caption(f"Son güncelleme: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
