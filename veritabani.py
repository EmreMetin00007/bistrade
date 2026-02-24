# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Veritabanı Modülü
SQLite ile sinyal, işlem ve performans kayıtları.
"""

import os
import sqlite3
from datetime import datetime
from logger import hata_logla, bilgi_logla


DB_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, "bist_sinyaller.db")


# ============================================================
# VERİTABANI BAŞLATMA
# ============================================================

def db_baslat():
    """Veritabanı tablolarını oluşturur (yoksa)."""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()

        # Sinyal kayıtları
        c.execute("""
            CREATE TABLE IF NOT EXISTS sinyaller (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zaman TEXT NOT NULL,
                hisse TEXT NOT NULL,
                skor INTEGER,
                karar TEXT,
                son_fiyat REAL,
                hedef_fiyat REAL,
                stop_loss REAL,
                rsi REAL,
                macd_durum TEXT,
                ema_durum TEXT,
                hacim_orani REAL,
                atr REAL,
                ai_karar TEXT,
                ai_guven INTEGER,
                ai_gerekce TEXT,
                ai_risk TEXT,
                trend_1h TEXT,
                sektor TEXT,
                hedef_tuttu INTEGER DEFAULT NULL,
                kapama_fiyat REAL DEFAULT NULL,
                kapama_zaman TEXT DEFAULT NULL
            )
        """)

        # Backtest sonuçları
        c.execute("""
            CREATE TABLE IF NOT EXISTS backtest_sonuclari (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zaman TEXT NOT NULL,
                hisse TEXT NOT NULL,
                period TEXT,
                interval_val TEXT,
                toplam_islem INTEGER,
                kazanan INTEGER,
                kaybeden INTEGER,
                kazanma_yuzdesi REAL,
                toplam_kar_zarar REAL,
                ort_kazanc REAL,
                ort_kayip REAL,
                max_drawdown REAL,
                sharpe_orani REAL,
                profit_factor REAL,
                en_uzun_kazanma INTEGER,
                en_uzun_kaybetme INTEGER
            )
        """)

        # Performans özeti
        c.execute("""
            CREATE TABLE IF NOT EXISTS performans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zaman TEXT NOT NULL,
                toplam_sinyal INTEGER,
                basarili_sinyal INTEGER,
                basarisiz_sinyal INTEGER,
                toplam_kar REAL,
                ai_guven_ort REAL
            )
        """)

        # TCMB makroekonomik veriler
        c.execute("""
            CREATE TABLE IF NOT EXISTS tcmb_veriler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tarih TEXT NOT NULL,
                usd_alis REAL,
                usd_satis REAL,
                eur_alis REAL,
                eur_satis REAL,
                gbp_alis REAL,
                gbp_satis REAL,
                politika_faizi REAL,
                fonlama_maliyeti REAL,
                tufe_yillik REAL,
                ufe_yillik REAL
            )
        """)

        conn.commit()
        conn.close()
        bilgi_logla("Veritabanı başlatıldı.")

    except Exception as e:
        hata_logla(f"Veritabanı başlatma hatası: {e}", e)


def _conn():
    """SQLite bağlantısı döner."""
    return sqlite3.connect(DB_PATH)


# ============================================================
# SİNYAL KAYIT
# ============================================================

def sinyal_kaydet(sinyal: dict, ai_sonuc: dict = None, trend_1h: str = "", sektor: str = ""):
    """
    Üretilen sinyali veritabanına kaydeder.

    Args:
        sinyal: sinyal_uret() fonksiyonundan dönen dict
        ai_sonuc: claude_analiz() fonksiyonundan dönen dict
        trend_1h: 1 saatlik trend durumu
        sektor: Hissenin sektörü
    """
    try:
        conn = _conn()
        c = conn.cursor()

        zaman = sinyal.get("zaman", datetime.now())
        if isinstance(zaman, datetime):
            zaman = zaman.strftime("%Y-%m-%d %H:%M:%S")

        ai_karar = ""
        ai_guven = None
        ai_gerekce = ""
        ai_risk = ""
        if ai_sonuc and isinstance(ai_sonuc, dict):
            ai_karar = ai_sonuc.get("karar", "")
            ai_guven = ai_sonuc.get("guven")
            ai_gerekce = ai_sonuc.get("gerekce", "")
            ai_risk = ai_sonuc.get("risk", "")

        c.execute("""
            INSERT INTO sinyaller
            (zaman, hisse, skor, karar, son_fiyat, hedef_fiyat, stop_loss,
             rsi, macd_durum, ema_durum, hacim_orani, atr,
             ai_karar, ai_guven, ai_gerekce, ai_risk, trend_1h, sektor)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            zaman,
            sinyal.get("hisse", ""),
            sinyal.get("skor"),
            sinyal.get("karar", ""),
            sinyal.get("son_fiyat"),
            sinyal.get("hedef_fiyat"),
            sinyal.get("stop_loss"),
            sinyal.get("rsi"),
            sinyal.get("macd_durum", ""),
            sinyal.get("ema_durum", ""),
            sinyal.get("hacim_orani"),
            sinyal.get("atr"),
            ai_karar,
            ai_guven,
            ai_gerekce,
            ai_risk,
            trend_1h,
            sektor,
        ))

        conn.commit()
        conn.close()

    except Exception as e:
        hata_logla(f"Sinyal kayıt hatası: {e}", e)


def sinyal_sonuc_guncelle(sinyal_id: int, hedef_tuttu: bool, kapama_fiyat: float):
    """Sinyalin sonucunu günceller (hedef tuttu mu?)."""
    try:
        conn = _conn()
        c = conn.cursor()
        c.execute("""
            UPDATE sinyaller
            SET hedef_tuttu = ?, kapama_fiyat = ?, kapama_zaman = ?
            WHERE id = ?
        """, (1 if hedef_tuttu else 0, kapama_fiyat, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), sinyal_id))
        conn.commit()
        conn.close()
    except Exception as e:
        hata_logla(f"Sinyal güncelleme hatası: {e}", e)


# ============================================================
# BACKTEST KAYIT
# ============================================================

def backtest_kaydet(hisse: str, period: str, interval_val: str, metrikler: dict):
    """Backtest sonuçlarını veritabanına kaydeder."""
    try:
        conn = _conn()
        c = conn.cursor()
        c.execute("""
            INSERT INTO backtest_sonuclari
            (zaman, hisse, period, interval_val, toplam_islem, kazanan, kaybeden,
             kazanma_yuzdesi, toplam_kar_zarar, ort_kazanc, ort_kayip,
             max_drawdown, sharpe_orani, profit_factor,
             en_uzun_kazanma, en_uzun_kaybetme)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            hisse, period, interval_val,
            metrikler.get("toplam_islem", 0),
            metrikler.get("kazanan", 0),
            metrikler.get("kaybeden", 0),
            metrikler.get("kazanma_yuzdesi", 0),
            metrikler.get("toplam_kar_zarar", 0),
            metrikler.get("ort_kazanc", 0),
            metrikler.get("ort_kayip", 0),
            metrikler.get("max_drawdown", 0),
            metrikler.get("sharpe_orani", 0),
            metrikler.get("profit_factor", 0),
            metrikler.get("en_uzun_kazanma", 0),
            metrikler.get("en_uzun_kaybetme", 0),
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        hata_logla(f"Backtest kayıt hatası: {e}", e)


# ============================================================
# SORGULAR
# ============================================================

def son_sinyaller(limit: int = 50) -> list:
    """Son N sinyali döner."""
    try:
        conn = _conn()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM sinyaller ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        hata_logla(f"Son sinyaller sorgu hatası: {e}", e)
        return []

def acik_sinyalleri_getir() -> list:
    """Henüz sonucu belli olmayan (hedef_tuttu = NULL) sinyalleri döner."""
    try:
        conn = _conn()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM sinyaller WHERE hedef_tuttu IS NULL ORDER BY id ASC")
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        hata_logla(f"Açık sinyaller sorgu hatası: {e}", e)
        return []



def ai_guven_basari(min_guven: int = 7) -> dict:
    """
    AI güven seviyesine göre başarı oranını döner.
    'Claude'un 8/10 güven verdiği işlemlerin % kaçı başarılı?' sorusuna cevap verir.
    """
    try:
        conn = _conn()
        c = conn.cursor()

        sonuc = {}
        for guven in range(1, 11):
            c.execute("""
                SELECT
                    COUNT(*) as toplam,
                    SUM(CASE WHEN hedef_tuttu = 1 THEN 1 ELSE 0 END) as basarili
                FROM sinyaller
                WHERE ai_guven = ? AND hedef_tuttu IS NOT NULL
            """, (guven,))
            row = c.fetchone()
            toplam = row[0] if row[0] else 0
            basarili = row[1] if row[1] else 0
            oran = (basarili / toplam * 100) if toplam > 0 else 0
            sonuc[guven] = {"toplam": toplam, "basarili": basarili, "oran": round(oran, 1)}

        conn.close()
        return sonuc
    except Exception as e:
        hata_logla(f"AI güven başarı sorgu hatası: {e}", e)
        return {}


def hisse_basari(hisse: str) -> dict:
    """Belirli bir hissenin sinyal başarı istatistiklerini döner."""
    try:
        conn = _conn()
        c = conn.cursor()
        c.execute("""
            SELECT
                COUNT(*) as toplam,
                SUM(CASE WHEN hedef_tuttu = 1 THEN 1 ELSE 0 END) as basarili,
                SUM(CASE WHEN hedef_tuttu = 0 THEN 1 ELSE 0 END) as basarisiz,
                AVG(ai_guven) as ort_guven
            FROM sinyaller
            WHERE hisse = ? AND hedef_tuttu IS NOT NULL
        """, (hisse,))
        row = c.fetchone()
        conn.close()

        toplam = row[0] if row[0] else 0
        basarili = row[1] if row[1] else 0
        basarisiz = row[2] if row[2] else 0
        ort_guven = round(row[3], 1) if row[3] else 0

        return {
            "toplam": toplam,
            "basarili": basarili,
            "basarisiz": basarisiz,
            "basari_orani": round(basarili / toplam * 100, 1) if toplam > 0 else 0,
            "ort_guven": ort_guven,
        }
    except Exception as e:
        hata_logla(f"Hisse başarı sorgu hatası: {e}", e)
        return {}


def son_backtest_sonuclari(limit: int = 20) -> list:
    """Son N backtest sonucunu döner."""
    try:
        conn = _conn()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM backtest_sonuclari ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        hata_logla(f"Backtest sonuçları sorgu hatası: {e}", e)
        return []


# ============================================================
# TCMB VERİ KAYIT & SORGU
# ============================================================

def tcmb_veri_kaydet(kayit: dict):
    """TCMB makroekonomik verileri veritabanına kaydeder."""
    try:
        conn = _conn()
        c = conn.cursor()
        c.execute("""
            INSERT INTO tcmb_veriler
            (tarih, usd_alis, usd_satis, eur_alis, eur_satis,
             gbp_alis, gbp_satis, politika_faizi, fonlama_maliyeti,
             tufe_yillik, ufe_yillik)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            kayit.get("tarih", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            kayit.get("usd_alis"),
            kayit.get("usd_satis"),
            kayit.get("eur_alis"),
            kayit.get("eur_satis"),
            kayit.get("gbp_alis"),
            kayit.get("gbp_satis"),
            kayit.get("politika_faizi"),
            kayit.get("fonlama_maliyeti"),
            kayit.get("tufe_yillik"),
            kayit.get("ufe_yillik"),
        ))
        conn.commit()
        conn.close()
        bilgi_logla("TCMB verileri veritabanına kaydedildi.")
    except Exception as e:
        hata_logla(f"TCMB veri kayıt hatası: {e}", e)


def son_tcmb_verileri(limit: int = 10) -> list:
    """Son N TCMB veri kaydını döner."""
    try:
        conn = _conn()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM tcmb_veriler ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        hata_logla(f"TCMB verileri sorgu hatası: {e}", e)
        return []


# Uygulama başladığında tabloları oluştur
db_baslat()
