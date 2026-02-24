from __future__ import annotations
# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Global Veri Modülü
FRED (Federal Reserve Economic Data) API üzerinden global makroekonomik veriler.

Çekilen veriler:
    - Fed Funds Rate (ABD politika faizi)
    - ABD Enflasyonu (CPI)
    - Dolar Endeksi (DXY / Trade Weighted)
    - S&P 500
    - VIX (Korku Endeksi)
    - Brent Petrol
    - ABD 10 Yıllık Tahvil Faizi
    - Altın (London Fix)
"""

import requests
from datetime import datetime, timedelta
from logger import hata_logla, bilgi_logla

try:
    from colorama import Fore, Style
    COLORAMA_OK = True
except ImportError:
    COLORAMA_OK = False


# ============================================================
# FRED API — TEMEL FONKSİYON
# ============================================================

def _fred_son_deger(series_id: str, lookback_days: int = 90) -> tuple:
    """
    FRED API'den bir serinin son değerini çeker.

    Args:
        series_id: FRED seri kodu
        lookback_days: Geriye bakılacak gün sayısı

    Returns:
        (value: float|None, date: str)
    """
    from config import FRED_API_KEY, FRED_BASE_URL

    if not FRED_API_KEY or FRED_API_KEY.strip() == "":
        return None, ""

    baslangic = (datetime.now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d")

    params = {
        "series_id": series_id,
        "api_key": FRED_API_KEY,
        "file_type": "json",
        "observation_start": baslangic,
        "sort_order": "desc",
        "limit": 5,
    }

    try:
        response = requests.get(FRED_BASE_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        observations = data.get("observations", [])
        for obs in observations:
            val = obs.get("value", ".")
            if val != ".":
                return float(val), obs.get("date", "")

    except (requests.exceptions.RequestException, ValueError, KeyError) as e:
        hata_logla(f"[FRED] {series_id} çekilemedi: {e}", e)
    except Exception as e:
        hata_logla(f"[FRED] {series_id} beklenmeyen hata: {e}", e)

    return None, ""


# ============================================================
# VERİ ÇEKME FONKSİYONLARI
# ============================================================

def abd_faiz_cek() -> dict:
    """ABD Federal Funds Rate (politika faizi)."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["FED_FUNDS_RATE"])
    return {"deger": val, "tarih": tarih, "birim": "%"}


def abd_enflasyon_cek() -> dict:
    """ABD Tüketici Fiyat Endeksi (CPI) — yıllık değişim hesaplanır."""
    from config import FRED_SERI_KODLARI

    # Son ve 12 ay önceki CPI'yı çek
    params_son = {
        "series_id": FRED_SERI_KODLARI["ABD_CPI"],
        "api_key": "",
        "file_type": "json",
        "sort_order": "desc",
        "limit": 13,
    }

    from config import FRED_API_KEY, FRED_BASE_URL
    params_son["api_key"] = FRED_API_KEY

    try:
        r = requests.get(FRED_BASE_URL, params=params_son, timeout=10)
        r.raise_for_status()
        obs = r.json().get("observations", [])

        if len(obs) >= 2:
            son_cpi = float(obs[0]["value"])
            onceki_cpi = float(obs[-1]["value"])
            yillik = ((son_cpi - onceki_cpi) / onceki_cpi) * 100
            return {"deger": round(yillik, 2), "tarih": obs[0]["date"], "birim": "%"}
    except Exception as e:
        hata_logla(f"[FRED] CPI hesaplama hatası: {e}", e)

    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["ABD_CPI"])
    return {"deger": val, "tarih": tarih, "birim": "index"}


def dolar_endeksi_cek() -> dict:
    """ABD Dolar Endeksi (Trade Weighted)."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["DOLAR_ENDEKSI"])
    return {"deger": val, "tarih": tarih, "birim": "index"}


def sp500_cek() -> dict:
    """S&P 500 endeksi."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["SP500"])
    return {"deger": val, "tarih": tarih, "birim": "puan"}


def vix_cek() -> dict:
    """VIX Korku Endeksi."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["VIX"])
    return {"deger": val, "tarih": tarih, "birim": "puan"}


def petrol_cek() -> dict:
    """Brent Petrol fiyatı (USD/bbl)."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["PETROL_BRENT"])
    return {"deger": val, "tarih": tarih, "birim": "$/bbl"}


def tahvil_10y_cek() -> dict:
    """ABD 10 Yıllık Tahvil Faizi."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["ABD_10Y_TAHVIL"])
    return {"deger": val, "tarih": tarih, "birim": "%"}


def altin_cek() -> dict:
    """Altın fiyatı (USD/oz — London Fix)."""
    from config import FRED_SERI_KODLARI
    val, tarih = _fred_son_deger(FRED_SERI_KODLARI["ALTIN"])
    return {"deger": val, "tarih": tarih, "birim": "$/oz"}


# ============================================================
# GLOBAL MAKRO ÖZET
# ============================================================

def global_makro_ozet() -> dict:
    """Tüm global verileri tek dict olarak döner."""
    bilgi_logla("[FRED] Global veriler çekiliyor...")

    ozet = {
        "fed_faiz": abd_faiz_cek(),
        "abd_cpi": abd_enflasyon_cek(),
        "dolar_endeksi": dolar_endeksi_cek(),
        "sp500": sp500_cek(),
        "vix": vix_cek(),
        "petrol": petrol_cek(),
        "tahvil_10y": tahvil_10y_cek(),
        "altin": altin_cek(),
        "guncelleme": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    bilgi_logla("[FRED] Global veriler tamamlandı.")
    return ozet


# ============================================================
# TERMİNAL ÇIKTISI
# ============================================================

def _renkli(mesaj: str, renk: str = "") -> str:
    if not COLORAMA_OK:
        return mesaj
    renkler = {
        "yesil": Fore.GREEN, "kirmizi": Fore.RED,
        "sari": Fore.YELLOW, "mavi": Fore.CYAN,
        "beyaz": Fore.WHITE, "magenta": Fore.MAGENTA,
    }
    r = renkler.get(renk, "")
    return f"{r}{mesaj}{Style.RESET_ALL}"


def _format_val(deger, birim: str = "") -> str:
    if deger is None:
        return "—"
    if birim == "%":
        return f"%{deger:.2f}"
    elif birim in ("$/bbl", "$/oz"):
        return f"${deger:,.2f}"
    elif birim == "puan":
        return f"{deger:,.2f}"
    elif birim == "index":
        return f"{deger:,.2f}"
    return str(deger)


def global_veri_goster():
    """Global makroekonomik verileri terminalde gösterir."""
    print(f"\n{'═'*60}")
    print(_renkli("  🌍 GLOBAL MAKRO VERİLER (FRED — St. Louis Fed)", "mavi"))
    print(f"{'═'*60}")

    ozet = global_makro_ozet()

    veriler = [
        ("🏛️  Fed Funds Rate",     ozet["fed_faiz"]),
        ("📊 ABD Enflasyon (CPI)", ozet["abd_cpi"]),
        ("💵 Dolar Endeksi",       ozet["dolar_endeksi"]),
        ("📈 S&P 500",             ozet["sp500"]),
        ("😱 VIX (Korku)",         ozet["vix"]),
        ("🛢️  Brent Petrol",       ozet["petrol"]),
        ("📃 ABD 10Y Tahvil",      ozet["tahvil_10y"]),
        ("🥇 Altın",               ozet["altin"]),
    ]

    print(f"\n  {'Gösterge':<25} {'Değer':>15} {'Tarih':>14}")
    print(f"  {'─'*55}")

    for isim, veri in veriler:
        val_str = _format_val(veri["deger"], veri["birim"])

        # VIX renklendirme
        if "VIX" in isim and veri["deger"]:
            if veri["deger"] > 30:
                val_str = _renkli(val_str, "kirmizi")
            elif veri["deger"] > 20:
                val_str = _renkli(val_str, "sari")
            else:
                val_str = _renkli(val_str, "yesil")

        print(f"  {isim:<25} {val_str:>15}  {veri['tarih']:>12}")

    print(f"\n{'═'*60}")
    print(f"  🔄 Güncelleme: {ozet['guncelleme']}")
    print(f"{'═'*60}\n")
