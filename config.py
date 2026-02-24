# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Konfigürasyon Dosyası
Tüm ayarlar tek yerde.
"""

import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ============================================================
# API ANAHTARLARI (Kullanıcı dolduracak)
# ============================================================
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")          # (Eski) Anthropic Claude API anahtarı
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")  # OpenRouter API anahtarı
AI_MODEL = os.getenv("AI_MODEL", "google/gemini-2.5-flash")  # Kullanılacak AI modeli
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")          # Telegram Bot Token (@BotFather'dan al)
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")        # Telegram Chat ID

# ============================================================
# TCMB EVDS API (Merkez Bankası Verileri)
# ============================================================
TCMB_API_KEY = os.getenv("TCMB_API_KEY", "")  # TCMB EVDS API anahtarı
TCMB_BASE_URL = "https://evds2.tcmb.gov.tr/service/evds/"

TCMB_SERI_KODLARI = {
    # DÖVİZ KURLARI
    "USD_ALIS":    "TP.DK.USD.A.YTL",
    "USD_SATIS":   "TP.DK.USD.S.YTL",
    "EUR_ALIS":    "TP.DK.EUR.A.YTL",
    "EUR_SATIS":   "TP.DK.EUR.S.YTL",
    "GBP_ALIS":    "TP.DK.GBP.A.YTL",
    "GBP_SATIS":   "TP.DK.GBP.S.YTL",
    # FAİZ ORANLARI
    "POLITIKA_FAIZI": "TP.PF.PF.GLP",
    "FONLAMA_MALIYETI": "TP.APIFON4",
    # ENFLASYON
    "TUFE_YILLIK":  "TP.FG.J0",
    "UFE_YILLIK":   "TP.FG.J1",
}

# ============================================================
# NEWS API (Finans Haberleri)
# ============================================================
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
NEWS_API_URL = "https://newsapi.org/v2/"
NEWS_ANAHTAR_KELIMELER = ["borsa", "BIST", "faiz", "enflasyon", "döviz", "merkez bankası"]

# RSS Feed kaynakları (Sıfır maliyet)
RSS_KAYNAKLAR = {
    "BloombergHT":  "https://www.bloomberght.com/rss",
    "Ekonomim":     "https://www.ekonomim.com/rss",
    "ParaAnaliz":   "https://www.paraanaliz.com/feed",
    "BigPara":      "https://bigpara.hurriyet.com.tr/rss/",
}

# ============================================================
# FRED API (Global Makroekonomik Veriler — St. Louis Fed)
# ============================================================
FRED_API_KEY = os.getenv("FRED_API_KEY", "")
FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

FRED_SERI_KODLARI = {
    "FED_FUNDS_RATE": "DFF",          # Fed Funds Rate (günlük)
    "ABD_CPI":        "CPIAUCSL",     # ABD CPI (aylık)
    "DOLAR_ENDEKSI":  "DTWEXBGS",     # Trade Weighted USD Index
    "SP500":          "SP500",        # S&P 500 (günlük)
    "VIX":            "VIXCLS",       # VIX Korku Endeksi (günlük)
    "PETROL_BRENT":   "DCOILBRENTEU", # Brent Petrol (günlük)
    "ABD_10Y_TAHVIL": "DGS10",       # 10-Year Treasury (günlük)
    "ALTIN":          "GOLDPMGBD228NLBM",  # Altın London PM Fix (günlük)
}
# SERMAYE & RİSK YÖNETİMİ
# ============================================================
SERMAYE = 100_000            # TL cinsinden toplam sermaye
POZISYON_YUZDE = 0.10        # Her işlem için sermayenin %10'u
MAX_AYNI_ANDA_POZISYON = 3   # Aynı anda max açık pozisyon sayısı
GUNLUK_ZARAR_LIMITI = 0.03   # %3 günlük zarar limiti

# ============================================================
# KÂR HEDEFİ & STOP LOSS & YENİ ÇIKIŞ MOTORU
# ============================================================
KADEMELI_KAR_ALMA = [0.015, 0.025, 0.04] # Kademeli TP seviyeleri (TP1, TP2, TP3)
STOP_LOSS = 0.015            # %1.5 stop loss
BREAK_EVEN_STOP_AKTIF = True # TP1'e ulaşınca stop giriş fiyatına çekilsin mi?

# ============================================================
# GELİŞMİŞ FİLTRELER / REJİM
# ============================================================
ADX_FILTER_AKTIF = True
SQUEEZE_AKTIF = True
HACIM_KALITE_AKTIF = True
RS_BIST100_AKTIF = True
REJIM_FILTRESI_AKTIF = True

# ============================================================
# VERİ AYARLARI
# ============================================================
INTERVAL = "15m"             # 15 dakikalık mumlar
PERIOD = "5d"                # Son 5 gün
TARAMA_SIKLIK = 15           # Kaç dakikada bir tara (dakika)

# ============================================================
# FİLTRE AYARLARI
# ============================================================
MIN_HACIM_TL = 10_000_000    # Günlük min 10M TL hacim filtresi
MIN_SINYAL_SKORU = 70        # 70 üzeri skor sinyal sayılır

# ============================================================
# HİSSE LİSTESİ (Genişletilmiş BIST - Likit ve güvenilir)
# ============================================================
HISSELER = [
    # ---- BANKACILIK & FİNANS ----
    "AKBNK.IS", "GARAN.IS", "ISCTR.IS", "YKBNK.IS", "HALKB.IS", "VAKBN.IS", "ALBRK.IS", "SKBNK.IS", "DSTKF.IS",
    # ---- HOLDİNG ----
    "KCHOL.IS", "SAHOL.IS", "DOHOL.IS", "ENJSA.IS", "TKFEN.IS", "AGHOL.IS", "RALYH.IS",
    # ---- ENERJİ & PETROKİMYA ----
    "TUPRS.IS", "PETKM.IS", "ASTOR.IS", "ALFAS.IS", "CWENE.IS", "GWIND.IS", "ODAS.IS", "ZOREN.IS", "AKSEN.IS",
    # ---- METALÜRJİ & MADENCİLİK ----
    "EREGL.IS", "KRDMD.IS", "KOZAA.IS", "KOZAL.IS", "IPEKE.IS",
    # ---- OTOMOTİV & YAN SANAYİ ----
    "FROTO.IS", "TOASO.IS", "DOAS.IS", "TTRAK.IS", "ASUZU.IS",
    # ---- TEKNOLOJİ & SAVUNMA & BİLİŞİM ----
    "ASELS.IS", "LOGO.IS", "MIATK.IS", "KONTK.IS", "HTMAC.IS",
    # ---- HAVACILIK & ULAŞTIRMA ----
    "THYAO.IS", "PGSUS.IS", "TAVHL.IS",
    # ---- PERAKENDE & GIDA & İÇECEK ----
    "BIMAS.IS", "MGROS.IS", "SOKM.IS", "ULKER.IS", "CCOLA.IS", "AEFES.IS",
    # ---- TELEKOM ----
    "TCELL.IS", "TTKOM.IS",
    # ---- GAYRİMENKUL & GYO ----
    "EKGYO.IS", "ISGYO.IS", "TRGYO.IS",
    # ---- CAM, ÇİMENTO & YAPI ----
    "SISE.IS", "AKCNS.IS", "CIMSA.IS",
    # ---- ELEKTRONİK & DAYANIKLI TÜKETİM ----
    "ARCLK.IS", "VESTL.IS",
    # ---- DİĞER (Tekstil, İlaç, Giyim vs.) ----
    "MAVI.IS", "HEKTS.IS", "SASA.IS"
]

# ============================================================
# SEANS SAATLERİ
# ============================================================
SEANS_BASLANGIC = "10:00"
SEANS_BITIS = "17:30"

# ============================================================
# TRAİLİNG STOP AYARLARI (ATR bazlı dinamik stop)
# ============================================================
TRAILING_STOP_AKTIF = True       # Trailing stop'u aktifleştir
TRAILING_ATR_CARPAN = 2.0        # Stop = Fiyat - (ATR * çarpan)

# ============================================================
# MULTI-TIMEFRAME ANALİZ (1H EMA200)
# ============================================================
MTF_AKTIF = True                 # Multi-timeframe filtreyi aktifleştir
MTF_INTERVAL = "1h"             # Üst zaman dilimi
MTF_PERIOD = "60d"              # Üst zaman dilimi veri periyodu
MTF_EMA_LENGTH = 200            # EMA periyodu

# ============================================================
# SEKTÖR HARİTASI (Korelasyon kontrolü için)
# ============================================================
MAX_AYNI_SEKTOR_POZISYON = 1     # Aynı sektörden max pozisyon

SEKTOR_HARITASI = {
    # BANKACILIK & FİNANS
    "GARAN.IS": "Bankacılık", "AKBNK.IS": "Bankacılık", "YKBNK.IS": "Bankacılık", 
    "HALKB.IS": "Bankacılık", "VAKBN.IS": "Bankacılık", "ISCTR.IS": "Bankacılık",
    "ALBRK.IS": "Bankacılık", "SKBNK.IS": "Bankacılık", "DSTKF.IS": "Finans/Faktoring",

    # HOLDİNG
    "KCHOL.IS": "Holding", "SAHOL.IS": "Holding", "DOHOL.IS": "Holding", 
    "ENJSA.IS": "Holding", "TKFEN.IS": "Holding", "AGHOL.IS": "Holding", "RALYH.IS": "Holding",

    # ENERJİ & PETROKİMYA
    "TUPRS.IS": "Enerji", "PETKM.IS": "Enerji", "ASTOR.IS": "Enerji", 
    "ALFAS.IS": "Enerji", "CWENE.IS": "Enerji", "GWIND.IS": "Enerji", 
    "ODAS.IS": "Enerji", "ZOREN.IS": "Enerji", "AKSEN.IS": "Enerji", "SASA.IS": "Enerji",

    # METALÜRJİ
    "EREGL.IS": "Metalürji", "KRDMD.IS": "Metalürji", 
    "KOZAL.IS": "Metalürji", "KOZAA.IS": "Metalürji", "IPEKE.IS": "Metalürji",

    # OTOMOTİV
    "FROTO.IS": "Otomotiv", "TOASO.IS": "Otomotiv", "DOAS.IS": "Otomotiv", 
    "TTRAK.IS": "Otomotiv", "ASUZU.IS": "Otomotiv",

    # TEKNOLOJİ & SAVUNMA
    "ASELS.IS": "Teknoloji", "LOGO.IS": "Teknoloji", "MIATK.IS": "Teknoloji", 
    "KONTK.IS": "Teknoloji", "HTMAC.IS": "Teknoloji",

    # HAVACILIK & ULAŞTIRMA
    "THYAO.IS": "Havacılık", "PGSUS.IS": "Havacılık", "TAVHL.IS": "Havacılık",

    # PERAKENDE & GIDA & İÇECEK
    "BIMAS.IS": "Perakende", "MGROS.IS": "Perakende", "SOKM.IS": "Perakende", 
    "ULKER.IS": "Perakende", "MAVI.IS": "Perakende", "CCOLA.IS": "Perakende", "AEFES.IS": "Perakende",

    # TELEKOM
    "TCELL.IS": "Telekom", "TTKOM.IS": "Telekom",

    # GAYRİMENKUL & YAPI
    "EKGYO.IS": "Gayrimenkul", "ISGYO.IS": "Gayrimenkul", "TRGYO.IS": "Gayrimenkul",
    "SISE.IS": "Cam & Yapı", "AKCNS.IS": "Cam & Yapı", "CIMSA.IS": "Cam & Yapı",

    # ELEKTRONİK
    "ARCLK.IS": "Elektronik", "VESTL.IS": "Elektronik",

    # DİĞER
    "HEKTS.IS": "Tarım/İlaç",
}

# ============================================================
# OTONOM SİSTEM & YEDEK (FALLBACK) AYARLARI
# ============================================================
OTONOM_MOD = True                     # Sistemi ana menüsüz, tam otonom başlat
SABAH_RAPORU_SAATI = "09:45"          # Sabah bülteni (haberler) gönderim saati
OGLEN_RAPORU_SAATI = "14:00"          # Öğlen bülteni gönderim saati
TCMB_GUNCELLEME_SAATI = "09:30"       # TCMB verilerini çekme saati
GLOBAL_GUNCELLEME_SAATI = "09:35"     # FRED verilerini çekme saati
WS_VERI_ZAMAN_ASIMI = 300             # WebSocket verisi x saniye eskiyse yfinance'a geç (5 dk)
