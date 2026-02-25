# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Ana Modül
Canlı tarama döngüsü, menü ve zamanlayıcı.
"""

import os
import sys
import time
import schedule
from datetime import datetime

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    COLORAMA_OK = True
except ImportError:
    COLORAMA_OK = False


# ============================================================
# BAŞLANGIÇ KONTROLLERİ
# ============================================================

def kutuphane_kontrol():
    """Gerekli kütüphanelerin yüklü olup olmadığını kontrol eder."""
    gerekli = {
        "yfinance": "yfinance",
        "pandas": "pandas",
        "ta": "ta",
        "schedule": "schedule",
        "colorama": "colorama",
    }
    opsiyonel = {
        "anthropic": "anthropic",
        "telegram": "python-telegram-bot",
        "streamlit": "streamlit",
    }

    eksik = []
    for modul, paket in gerekli.items():
        try:
            __import__(modul)
        except ImportError:
            eksik.append(paket)

    if eksik:
        print(f"\n❌ Eksik kütüphaneler: {', '.join(eksik)}")
        print(f"Yüklemek için: pip install {' '.join(eksik)}")
        sys.exit(1)

    for modul, paket in opsiyonel.items():
        try:
            __import__(modul)
        except ImportError:
            print(f"⚠️  Opsiyonel kütüphane bulunamadı: {paket} — ilgili özellik devre dışı")


def config_kontrol():
    """Config ayarlarının geçerli olup olmadığını kontrol eder."""
    from config import OPENROUTER_API_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, HISSELER

    uyarilar = []

    if not OPENROUTER_API_KEY or OPENROUTER_API_KEY.strip() == "":
        uyarilar.append("⚠️  OPENROUTER_API_KEY boş — AI analizi devre dışı kalacak")

    if not TELEGRAM_TOKEN or TELEGRAM_TOKEN.strip() == "":
        uyarilar.append("⚠️  TELEGRAM_TOKEN boş — Telegram bildirimleri devre dışı")

    if not TELEGRAM_CHAT_ID or str(TELEGRAM_CHAT_ID).strip() == "":
        uyarilar.append("⚠️  TELEGRAM_CHAT_ID boş — Telegram bildirimleri devre dışı")

    if not HISSELER or len(HISSELER) == 0:
        print("❌ HISSELER listesi boş! config.py dosyasını kontrol edin.")
        sys.exit(1)

    if uyarilar:
        print("\n".join(uyarilar))
        print("📝 Bu değerleri config.py dosyasından ayarlayabilirsiniz.\n")


def seans_kontrolu() -> bool:
    """BİST seans saatleri içinde olup olmadığını kontrol eder."""
    from config import SEANS_BASLANGIC, SEANS_BITIS

    simdi = datetime.now()

    # Hafta sonu kontrolü: Cumartesi=5, Pazar=6
    if simdi.weekday() >= 5:
        return False

    baslangic = datetime.strptime(SEANS_BASLANGIC, "%H:%M").time()
    bitis = datetime.strptime(SEANS_BITIS, "%H:%M").time()

    return baslangic <= simdi.time() <= bitis


# ============================================================
# ANA TARAMA FONKSİYONU
# ============================================================

def tarama_yap():
    """
    Tüm hisseleri tarar, sinyalleri üretir ve bildirir.
    Schedule tarafından periyodik olarak çağrılır.
    """
    from config import HISSELER, INTERVAL, PERIOD, MIN_HACIM_TL, MIN_SINYAL_SKORU
    from veri import tum_hisseleri_cek
    from analiz import indikator_hesapla, hacim_filtresi, ust_zaman_dilimi_trend
    from sinyal import sinyal_uret, sektor_kontrol, sektor_pozisyon_ac
    from ai_analiz import claude_analiz
    from bildirim import terminal_bildirim, telegram_bildirim
    from logger import tarama_logla, bilgi_logla, hata_logla
    from veritabani import sinyal_kaydet

    try:
        # Seans kontrolü
        if not seans_kontrolu():
            _renkli_print("⏸️  Borsa kapalı, bekleniyor...", "sari")
            return

        zaman = datetime.now().strftime("%H:%M:%S")
        print(f"\n{'='*55}")
        _renkli_print(f"🔍 TARAMA BAŞLADI — {zaman}", "mavi")
        print(f"{'='*55}")

        # 1. Tüm hisseleri çek
        bilgi_logla("Tüm hisseler için veri çekiliyor...")
        veriler = tum_hisseleri_cek(HISSELER, period=PERIOD, interval=INTERVAL)

        if not veriler:
            _renkli_print("❌ Hiçbir hisse verisi çekilemedi!", "kirmizi")
            return

        _renkli_print(f"✅ {len(veriler)}/{len(HISSELER)} hisse verisi alındı", "yesil")

        sinyal_sayisi = 0
        sinyaller = []
        mtf_filtrelenen = 0
        sektor_filtrelenen = 0

        for hisse, df in veriler.items():
            try:
                # 2. Hacim filtresi
                if not hacim_filtresi(df, MIN_HACIM_TL):
                    continue

                # 3. İndikatör hesapla
                df_ind = indikator_hesapla(df)
                if df_ind is None:
                    continue

                # 4. Sinyal üret
                sinyal = sinyal_uret(hisse, df_ind)
                if sinyal is None:
                    continue

                sinyaller.append(sinyal)

                # 5. Yüksek skorlu sinyaller
                if sinyal["skor"] >= MIN_SINYAL_SKORU:

                    # 5a. Multi-Timeframe Filtre (1H EMA200)
                    if sinyal["karar"] == "AL":
                        trend = ust_zaman_dilimi_trend(hisse)
                        sinyal["trend_1h"] = trend

                        if trend == "DUSUS":
                            _renkli_print(
                                f"⚠️  {hisse} — 1H EMA200 altında (AYI trendi), AL sinyali filtrelendi",
                                "sari"
                            )
                            sinyal["karar"] = "NÖTR"  # Trende karşı işlem engellendi
                            mtf_filtrelenen += 1
                            tarama_logla(sinyal)
                            sinyal_kaydet(sinyal, trend_1h=trend, sektor=sinyal.get("sektor", ""))
                            continue
                    else:
                        sinyal["trend_1h"] = ""

                    # 5b. Sektör Korelasyon Kontrolü
                    if sinyal["karar"] == "AL":
                        izin, sektor = sektor_kontrol(hisse)
                        if not izin:
                            _renkli_print(
                                f"⚠️  {hisse} ({sektor}) — sektörde zaten pozisyon var, AL reddedildi",
                                "sari"
                            )
                            sektor_filtrelenen += 1
                            tarama_logla(sinyal)
                            sinyal_kaydet(sinyal, trend_1h=sinyal.get("trend_1h", ""), sektor=sektor)
                            continue

                    sinyal_sayisi += 1

                    # OpenRouter/Gemini AI analizi
                    ai_sonuc = claude_analiz(sinyal)

                    # Terminal bildirimi
                    terminal_bildirim(sinyal, ai_sonuc)

                    # Telegram bildirimi (sadece AL sinyallerinde)
                    telegram_bildirim(sinyal, ai_sonuc)

                    # Log'a yaz
                    tarama_logla(sinyal, ai_sonuc)

                    # Veritabanına kaydet
                    sinyal_kaydet(
                        sinyal, ai_sonuc,
                        trend_1h=sinyal.get("trend_1h", ""),
                        sektor=sinyal.get("sektor", "")
                    )

                    # Sektör sayacını güncelle
                    if sinyal["karar"] == "AL":
                        sektor_pozisyon_ac(hisse)

                else:
                    # Düşük skorlu sinyalleri de logla
                    tarama_logla(sinyal)

            except Exception as e:
                hata_logla(f"{hisse} tarama hatası: {e}", e)
                continue

        # Özet
        print(f"\n{'─'*55}")
        _renkli_print(
            f"📊 Tarama tamamlandı: {len(veriler)} hisse tarandı, "
            f"{sinyal_sayisi} sinyal bulundu",
            "mavi"
        )
        if mtf_filtrelenen > 0:
            _renkli_print(f"📉 MTF filtre (1H EMA200): {mtf_filtrelenen} AL sinyali engellendi", "sari")
        if sektor_filtrelenen > 0:
            _renkli_print(f"🏦 Sektör filtre: {sektor_filtrelenen} AL sinyali engellendi", "sari")

        # Tüm sinyalleri skora göre sırala ve özet tablo
        if sinyaller:
            sinyaller.sort(key=lambda x: x["skor"], reverse=True)
            print(f"\n📋 Sinyal Tablosu (Skora göre sıralı):")
            print(f"{'Hisse':<12} {'Skor':>5} {'Karar':>8} {'Fiyat':>10} {'RSI':>6}")
            print(f"{'─'*45}")
            for s in sinyaller[:15]:  # İlk 15'i göster
                isim = s['hisse'].replace('.IS', '')
                karar_renk = ""
                if COLORAMA_OK:
                    if s['karar'] == 'AL':
                        karar_renk = Fore.GREEN
                    elif s['karar'] == 'SAT':
                        karar_renk = Fore.RED
                    else:
                        karar_renk = Fore.YELLOW
                reset = Style.RESET_ALL if COLORAMA_OK else ""
                print(
                    f"{isim:<12} {s['skor']:>5} "
                    f"{karar_renk}{s['karar']:>8}{reset} "
                    f"{s['son_fiyat']:>10.2f} {s['rsi']:>6.1f}"
                )

        print(f"{'─'*55}\n")

    except Exception as e:
        from logger import hata_logla
        hata_logla(f"Tarama hatası: {e}", e)
        _renkli_print(f"❌ Tarama hatası: {e}", "kirmizi")


# ============================================================
# TEK HİSSE ANALİZİ
# ============================================================

def tek_hisse_analiz():
    """Kullanıcıdan hisse kodu alır ve detaylı analiz yapar."""
    from config import INTERVAL, PERIOD
    from veri import veri_cek, hisse_bilgi
    from analiz import indikator_hesapla
    from sinyal import sinyal_uret
    from ai_analiz import claude_analiz
    from bildirim import terminal_bildirim

    hisse = input("\n📝 Hisse kodu girin (ör: THYAO): ").strip().upper()
    if not hisse:
        print("❌ Geçersiz hisse kodu!")
        return

    if not hisse.endswith(".IS"):
        hisse = f"{hisse}.IS"

    print(f"\n🔍 {hisse} analiz ediliyor...\n")

    # Bilgi çek
    bilgi = hisse_bilgi(hisse)
    print(f"📌 Şirket  : {bilgi['ad']}")
    print(f"🏢 Sektör  : {bilgi['sektor']}")
    if bilgi['piyasa_degeri'] > 0:
        print(f"💎 Piy.Değ : {bilgi['piyasa_degeri']:,.0f} TL")

    # Veri çek
    df = veri_cek(hisse, period=PERIOD, interval=INTERVAL)
    if df is None:
        print(f"❌ {hisse} verisi çekilemedi!")
        return

    # İndikatör hesapla
    df_ind = indikator_hesapla(df)
    if df_ind is None:
        print(f"❌ {hisse} indikatörleri hesaplanamadı!")
        return

    # Sinyal üret
    sinyal = sinyal_uret(hisse, df_ind)
    if sinyal is None:
        print(f"❌ {hisse} sinyali üretilemedi!")
        return

    # AI analizi
    ai_sonuc = claude_analiz(sinyal)

    # Terminal çıktısı
    terminal_bildirim(sinyal, ai_sonuc)


# ============================================================
# YARDIMCI
# ============================================================

def _renkli_print(mesaj: str, renk: str = ""):
    """Renkli terminal çıktısı."""
    if COLORAMA_OK:
        renkler = {
            "yesil": Fore.GREEN,
            "kirmizi": Fore.RED,
            "sari": Fore.YELLOW,
            "mavi": Fore.CYAN,
        }
        r = renkler.get(renk, "")
        print(f"{r}{mesaj}{Style.RESET_ALL}")
    else:
        print(mesaj)


def banner():
    """Başlangıç banner'ı."""
    if COLORAMA_OK:
        c = Fore.CYAN
        g = Fore.GREEN
        y = Fore.YELLOW
        r = Style.RESET_ALL
        b = Style.BRIGHT
    else:
        c = g = y = r = b = ""

    print(f"""
{c}{b}╔══════════════════════════════════════════════════╗
║                                                  ║
║   {g}📈 BİST ALIM-SATIM SİNYAL SİSTEMİ 📉{c}          ║
║                                                  ║
║   {y}Teknik Analiz + AI Destekli Karar Motoru{c}       ║
║                                                  ║
╚══════════════════════════════════════════════════╝{r}
""")


# ============================================================
# ANA MENÜ
# ============================================================

def ana_menu():
    """Ana menüyü gösterir ve kullanıcı seçimini işler."""
    from config import TARAMA_SIKLIK, HISSELER

    while True:
        print(f"\n{'─'*40}")
        _renkli_print("📋 ANA MENÜ", "mavi")
        print(f"{'─'*40}")
        print(f"  [1] 🔄 Canlı tarama başlat ({TARAMA_SIKLIK}dk aralıkla)")
        print(f"  [2] 📊 Backtest yap")
        print(f"  [3] 🔍 Tek hisse analiz et")
        print(f"  [4] 🌐 Web Dashboard başlat")
        print(f"  [5] 🗄️  Veritabanı istatistikleri")
        print(f"  [6] 🏦 TCMB Makro Veriler")
        print(f"  [7] 📰 Finans Haberleri")
        print(f"  [8] 🌍 Global Veriler (FRED)")
        print(f"  [9] 🚪 Çıkış")
        print(f"{'─'*40}")

        secim = input("Seçiminiz (1-9): ").strip()

        if secim == "1":
            canli_tarama_baslat()
        elif secim == "2":
            backtest_menu()
        elif secim == "3":
            tek_hisse_analiz()
        elif secim == "4":
            dashboard_baslat()
        elif secim == "5":
            db_istatistik()
        elif secim == "6":
            tcmb_menu()
        elif secim == "7":
            haber_menu()
        elif secim == "8":
            global_menu()
        elif secim == "9":
            _renkli_print("\n👋 Sistem kapatılıyor. İyi kazançlar!", "yesil")
            sys.exit(0)
        else:
            print("❌ Geçersiz seçim, lütfen 1-9 arası girin.")


def canli_tarama_baslat():
    """Schedule ile canlı tarama döngüsünü başlatır."""
    from config import TARAMA_SIKLIK

    _renkli_print(f"\n🚀 Canlı tarama başlatılıyor ({TARAMA_SIKLIK}dk aralıkla)...", "yesil")
    _renkli_print("⏹️  Durdurmak için Ctrl+C tuşlayın.\n", "sari")

    # İlk taramayı hemen yap
    tarama_yap()

    # Periyodik tarama zamanlayıcısı
    schedule.every(TARAMA_SIKLIK).minutes.do(tarama_yap)

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        _renkli_print("\n⏹️  Canlı tarama durduruldu.", "sari")
        schedule.clear()


def backtest_menu():
    """Backtest menüsünü gösterir."""
    from config import HISSELER
    from backtesting import backtest_yap, toplu_backtest

    print(f"\n{'─'*40}")
    _renkli_print("📊 BACKTEST MENÜSÜ", "mavi")
    print(f"{'─'*40}")
    print(f"  [1] Tek hisse backtest")
    print(f"  [2] Tüm hisseler toplu backtest")
    print(f"  [3] Geri dön")
    print(f"{'─'*40}")

    secim = input("Seçiminiz (1-3): ").strip()

    if secim == "1":
        hisse = input("Hisse kodu (ör: THYAO): ").strip().upper()
        if not hisse.endswith(".IS"):
            hisse = f"{hisse}.IS"
        period = input("Periyot (varsayılan: 60d): ").strip() or "60d"
        backtest_yap(hisse, period=period)
    elif secim == "2":
        period = input("Periyot (varsayılan: 60d): ").strip() or "60d"
        toplu_backtest(HISSELER, period=period)
    elif secim == "3":
        return
    else:
        print("❌ Geçersiz seçim.")


# ============================================================
# TCMB MAKRO VERİ MENÜSÜ
# ============================================================

def tcmb_menu():
    """TCMB Merkez Bankası makroekonomik veri menüsü."""
    from tcmb_veri import tcmb_veri_goster, doviz_kurlari_cek, faiz_bilgisi_cek, enflasyon_cek, tcmb_verileri_kaydet

    while True:
        print(f"\n{'─'*40}")
        _renkli_print("🏦 TCMB MAKRO VERİLER", "mavi")
        print(f"{'─'*40}")
        print(f"  [1] 📋 Tüm makro verileri göster")
        print(f"  [2] 💱 Sadece döviz kurları")
        print(f"  [3] 📊 Sadece faiz oranları")
        print(f"  [4] 📈 Sadece enflasyon")
        print(f"  [5] 💾 Verileri veritabanına kaydet")
        print(f"  [6] 🔙 Ana menüye dön")
        print(f"{'─'*40}")

        secim = input("Seçiminiz (1-6): ").strip()

        if secim == "1":
            tcmb_veri_goster()
        elif secim == "2":
            doviz = doviz_kurlari_cek()
            print(f"\n  💱 DÖVİZ KURLARI")
            print(f"  {'─'*35}")
            for para in ["USD", "EUR", "GBP"]:
                a = doviz[para]["alis"]
                s = doviz[para]["satis"]
                print(f"  {para}/TRY  Alış: {a if a else '—':>8}  Satış: {s if s else '—':>8}")
            if doviz["tarih"]:
                print(f"  📅 {doviz['tarih']}")
        elif secim == "3":
            faiz = faiz_bilgisi_cek()
            print(f"\n  📊 FAİZ ORANLARI")
            print(f"  {'─'*35}")
            pf = faiz["politika_faizi"]
            fm = faiz["fonlama_maliyeti"]
            print(f"  Politika Faizi   : {f'%{pf:.2f}' if pf else '—'}")
            print(f"  Fonlama Maliyeti : {f'%{fm:.2f}' if fm else '—'}")
        elif secim == "4":
            enf = enflasyon_cek()
            print(f"\n  📈 ENFLASYON (Yıllık)")
            print(f"  {'─'*35}")
            t = enf["tufe_yillik"]
            u = enf["ufe_yillik"]
            print(f"  TÜFE : {f'%{t:.2f}' if t else '—'}")
            print(f"  ÜFE  : {f'%{u:.2f}' if u else '—'}")
        elif secim == "5":
            _renkli_print("  💾 Veriler kaydediliyor...", "sari")
            tcmb_verileri_kaydet()
            _renkli_print("  ✅ Kaydedildi!", "yesil")
        elif secim == "6":
            return
        else:
            print("❌ Geçersiz seçim.")


# ============================================================
# HABER MENÜSÜ
# ============================================================

def haber_menu():
    """Finans haberleri menüsü — NewsAPI + RSS."""
    from haberler import (
        finans_gundem, borsa_gundem, hisse_haber_ara,
        rss_gundem, rss_kaynak_goster, rss_arama_goster
    )
    from config import RSS_KAYNAKLAR

    while True:
        print(f"\n{'─'*45}")
        _renkli_print("📰 FİNANS HABERLERİ", "mavi")
        print(f"{'─'*45}")
        _renkli_print("  NewsAPI:", "sari")
        print(f"  [1] 🇹🇷 Türkiye finans gündemi")
        print(f"  [2] 📈 Borsa & piyasa haberleri")
        print(f"  [3] 🔍 Hisse bazlı haber ara")
        _renkli_print("  RSS Feed (Sıfır Maliyet):", "sari")
        print(f"  [4] 📡 RSS tüm kaynaklar (gündem)")
        print(f"  [5] 📌 RSS tek kaynak seç")
        print(f"  [6] 🔎 RSS'lerde kelime ara")
        print(f"  [7] 🔙 Ana menüye dön")
        print(f"{'─'*45}")

        secim = input("Seçiminiz (1-7): ").strip()

        if secim == "1":
            finans_gundem()
        elif secim == "2":
            borsa_gundem()
        elif secim == "3":
            hisse = input("Hisse kodu (ör: THYAO): ").strip().upper()
            if hisse:
                hisse_haber_ara(hisse)
            else:
                print("❌ Geçersiz hisse kodu.")
        elif secim == "4":
            rss_gundem()
        elif secim == "5":
            print("\n  📌 RSS Kaynakları:")
            kaynaklar = list(RSS_KAYNAKLAR.keys())
            for i, k in enumerate(kaynaklar, 1):
                print(f"    [{i}] {k}")
            idx = input(f"  Kaynak seçin (1-{len(kaynaklar)}): ").strip()
            try:
                secilen = kaynaklar[int(idx) - 1]
                rss_kaynak_goster(secilen)
            except (ValueError, IndexError):
                print("❌ Geçersiz seçim.")
        elif secim == "6":
            kelime = input("Aranacak kelime: ").strip()
            if kelime:
                rss_arama_goster(kelime)
            else:
                print("❌ Boş kelime girilemez.")
        elif secim == "7":
            return
        else:
            print("❌ Geçersiz seçim.")


# ============================================================
# GLOBAL VERİ MENÜSÜ
# ============================================================

def global_menu():
    """FRED global makroekonomik veri menüsü."""
    from global_veri import global_veri_goster

    while True:
        print(f"\n{'─'*40}")
        _renkli_print("🌍 GLOBAL MAKRO VERİLER", "mavi")
        print(f"{'─'*40}")
        print(f"  [1] 📊 Tüm global verileri göster")
        print(f"  [2] 🔙 Ana menüye dön")
        print(f"{'─'*40}")

        secim = input("Seçiminiz (1-2): ").strip()

        if secim == "1":
            global_veri_goster()
        elif secim == "2":
            return
        else:
            print("❌ Geçersiz seçim.")


# ============================================================
# ENTRY POINT
# ============================================================

def dashboard_baslat():
    """Streamlit dashboard'ı başlatır."""
    import subprocess
    dashboard_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard.py")

    try:
        __import__("streamlit")
    except ImportError:
        _renkli_print("❌ Streamlit yüklü değil. Yüklemek için: pip install streamlit", "kirmizi")
        return

    _renkli_print("🌐 Streamlit Dashboard başlatılıyor...", "yesil")
    _renkli_print(f"   Adres: http://localhost:8501", "mavi")
    _renkli_print("⏹️  Durdurmak için Ctrl+C\n", "sari")

    try:
        subprocess.run([sys.executable, "-m", "streamlit", "run", dashboard_path], check=True)
    except KeyboardInterrupt:
        _renkli_print("\n⏹️  Dashboard durduruldu.", "sari")
    except Exception as e:
        _renkli_print(f"❌ Dashboard başlatılamadı: {e}", "kirmizi")


def db_istatistik():
    """Veritabanı istatistiklerini gösterir."""
    from veritabani import son_sinyaller, ai_guven_basari, hisse_basari

    print(f"\n{'─'*50}")
    _renkli_print("🗄️  VERİTABANI İSTATİSTİKLERİ", "mavi")
    print(f"{'─'*50}")

    # Son 10 sinyal
    sinyaller = son_sinyaller(10)
    if sinyaller:
        print(f"\n📋 Son 10 Sinyal:")
        print(f"{'Zaman':<20} {'Hisse':<10} {'Skor':>5} {'Karar':>8} {'AI':>10}")
        print(f"{'─'*55}")
        for s in sinyaller:
            print(
                f"{s.get('zaman', '?'):<20} {s.get('hisse', '?'):<10} "
                f"{s.get('skor', '?'):>5} {s.get('karar', '?'):>8} "
                f"{s.get('ai_karar', '-'):>10}"
            )
    else:
        print("   Henüz kayıtlı sinyal yok.")

    # AI güven başarı tablosu
    basari = ai_guven_basari()
    if basari:
        veri_var = any(v["toplam"] > 0 for v in basari.values())
        if veri_var:
            print(f"\n🤖 AI Güven vs Başarı:")
            print(f"{'Güven':>7} | {'Toplam':>7} | {'Başarılı':>9} | {'Oran':>8}")
            print(f"{'─'*40}")
            for guven in range(1, 11):
                v = basari[guven]
                if v["toplam"] > 0:
                    print(f"{guven:>5}/10 | {v['toplam']:>7} | {v['basarili']:>9} | %{v['oran']:>6.1f}")

    print(f"{'─'*50}\n")


# ============================================================
# OTONOM MOD 
# ============================================================

def _gunluk_rapor_gonder():
    """TCMB verilerini günceller ve Telegram üzerinden özet gönderir."""
    from bildirim import telegram_mesaj_gonder
    from tcmb_veri import doviz_kurlari_cek
    
    _renkli_print("📰 Günlük rapor hazırlanıyor ve gönderiliyor...", "mavi")
    try:
        doviz = doviz_kurlari_cek()
        msg = "🌅 <b>GÜNLÜK PİYASA ÖZETİ</b>\n\n"
        
        msg += "💱 <b>Döviz Kurları:</b>\n"
        if doviz and "USD" in doviz:
            msg += f"💵 USD/TRY: {doviz['USD']['satis']}\n"
            msg += f"💶 EUR/TRY: {doviz['EUR']['satis']}\n"
            msg += f"💷 GBP/TRY: {doviz['GBP']['satis']}\n\n"

        msg += "🤖 <i>BİST Otonom Sistem Taramaya Başladı!</i>"
        telegram_mesaj_gonder(msg)
    except Exception as e:
        _renkli_print(f"Rapor gönderilirken hata: {e}", "kirmizi")


def otonom_mod_baslat():
    """Sistemi tam otonom (insan müdahalesi olmadan) çalıştırır."""
    import subprocess
    from config import (TARAMA_SIKLIK, OTONOM_MOD, SABAH_RAPORU_SAATI,
                        TCMB_GUNCELLEME_SAATI, OGLEN_RAPORU_SAATI)

    print(f"\n{'='*60}")
    _renkli_print("🤖 SİSTEM TAM OTONOM MODDA BAŞLATILDI 🤖", "yesil")
    print(f"{'='*60}\n")

    # 1. Arka planda Canlı Veri WebSocket betiğini çalıştır
    _renkli_print("🔌 Canlı Veri (WebSocket) arka planda başlatılıyor...", "mavi")
    ws_script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "canli_veri_ws.py")
    
    # Kimlik kontrolü - subprocess ile çalışırken input()'ta takılmasını engellemek için
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    has_credentials = False
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            content = f.read()
            if ("HB_TC_KIMLIK=" in content and "HB_SIFRE=" in content) or "HB_JSESSIONID=" in content:
                has_credentials = True
                
    if not has_credentials:
        _renkli_print("❌ [DURDURULDU] Canlı Veri WebSocket başlatılamadı!", "kirmizi")
        _renkli_print("💡 .env dosyasında Herkeseborsa TC/Şifre bulunamadı.", "sari")
        _renkli_print("💡 Lütfen otonom modu ilk kez çalıştırmadan önce terminalde 'python canli_veri_ws.py' yazarak giriş bilgilerinizi bir defa kaydedin.", "sari")
        return

    try:
        subprocess.Popen([sys.executable, ws_script_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _renkli_print("✅ WebSocket canlı veri bağlantısı aktif.", "yesil")
    except Exception as e:
        _renkli_print(f"❌ WebSocket başlatılamadı: {e} (yfinance kullanılacak)", "kirmizi")

    # 2. Görevleri zamanlayıcıya ekle
    # -- Periyodik Tarama
    schedule.every(TARAMA_SIKLIK).minutes.do(tarama_yap)
    _renkli_print(f"⏰ Tarama Döngüsü: Her {TARAMA_SIKLIK} dakikada bir.", "sari")

    # -- Makro Veri Görevleri
    try:
        from tcmb_veri import tcmb_verileri_kaydet
        schedule.every().day.at(TCMB_GUNCELLEME_SAATI).do(tcmb_verileri_kaydet)
        _renkli_print(f"⏰ TCMB Güncellemesi: Her gün saat {TCMB_GUNCELLEME_SAATI}.", "sari")
    except ImportError:
        pass

    # -- ML Feedback Değerlendirici Görevi (Her Akşam)
    try:
        from degerlendirici import gecmis_sinyalleri_degerlendir
        ML_DEGERLENDIRME_SAATI = "18:30"
        schedule.every().day.at(ML_DEGERLENDIRME_SAATI).do(gecmis_sinyalleri_degerlendir)
        _renkli_print(f"⏰ ML Performans Değerlendirmesi: Her gün saat {ML_DEGERLENDIRME_SAATI}.", "sari")
    except ImportError as e:
        _renkli_print(f"⚠️ ML Değerlendirici yüklenirken hata: {e}", "kirmizi")

    # -- Rapor Görevleri
    schedule.every().day.at(SABAH_RAPORU_SAATI).do(_gunluk_rapor_gonder)
    schedule.every().day.at(OGLEN_RAPORU_SAATI).do(_gunluk_rapor_gonder)
    _renkli_print(f"⏰ Günlük Bülten: {SABAH_RAPORU_SAATI} ve {OGLEN_RAPORU_SAATI}.", "sari")


    # Başlangıç telegram mesajı
    from bildirim import telegram_mesaj_gonder
    telegram_mesaj_gonder("🤖 <b>Otonom Al-Sat Sistemi Başlatıldı!</b>\n\nSistem şu andan itibaren piyasayı kendi başına izleyip fırsat yakaladığında bildirecek.")

    # 3. Sonsuz Döngü
    _renkli_print("\n⏳ Sistem ayakta, görevler bekleniyor... (Çıkış için Ctrl+C)", "mavi")
    
    # Sistemin açıldığı an piyasa açıksa hemen ilk taramayı yap (opsiyonel)
    if seans_kontrolu():
        tarama_yap()

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        _renkli_print("\n⏹️ Otonom Mod durduruldu.", "sari")
        schedule.clear()

def main():
    """Program giriş noktası."""
    # Veritabanı başlat
    try:
        from veritabani import db_baslat
        db_baslat()
    except Exception:
        pass

    banner()

    # Kontroller
    kutuphane_kontrol()
    config_kontrol()

    _renkli_print("✅ Sistem hazır!", "yesil")
    print(f"📅 Tarih: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    # Aktif özellikler
    from config import TRAILING_STOP_AKTIF, MTF_AKTIF, REJIM_FILTRESI_AKTIF, HACIM_KALITE_AKTIF, SQUEEZE_AKTIF, ADX_FILTER_AKTIF, RS_BIST100_AKTIF, BREAK_EVEN_STOP_AKTIF
    if TRAILING_STOP_AKTIF:
        _renkli_print("🟢 Trailing Stop: AKTİF (ATR bazlı)", "yesil")
    if BREAK_EVEN_STOP_AKTIF:
        _renkli_print("🟢 Break-Even Stop: AKTİF", "yesil")
    if MTF_AKTIF:
        _renkli_print("🟢 Multi-Timeframe: AKTİF (1H EMA200)", "yesil")
    if REJIM_FILTRESI_AKTIF:
        _renkli_print("🟢 Rejim Filtresi: AKTİF (Trend/Range)", "yesil")
    if ADX_FILTER_AKTIF:
        _renkli_print("🟢 ADX Trend Filtresi: AKTİF", "yesil")
    if SQUEEZE_AKTIF:
        _renkli_print("🟢 Squeeze Kırılım Filtresi: AKTİF", "yesil")
    if HACIM_KALITE_AKTIF:
        _renkli_print("🟢 Hacim Kalitesi (OBV/MFI): AKTİF", "yesil")
    if RS_BIST100_AKTIF:
        _renkli_print("🟢 Relative Strength (BIST100): AKTİF", "yesil")
    _renkli_print("🟢 Sektör Korelasyon: AKTİF", "yesil")
    _renkli_print("🟢 Veritabanı: AKTİF (SQLite)", "yesil")

    from config import TCMB_API_KEY
    if TCMB_API_KEY and TCMB_API_KEY.strip():
        _renkli_print("🟢 TCMB EVDS API: AKTİF (Merkez Bankası Verileri)", "yesil")
    else:
        _renkli_print("🔴 TCMB EVDS API: DEVRE DIŞI (API anahtarı yok)", "kirmizi")

    from config import NEWS_API_KEY
    if NEWS_API_KEY and NEWS_API_KEY.strip():
        _renkli_print("🟢 NewsAPI: AKTİF (Finans Haberleri)", "yesil")
    else:
        _renkli_print("🔴 NewsAPI: DEVRE DIŞI (API anahtarı yok)", "kirmizi")

    from config import FRED_API_KEY
    if FRED_API_KEY and FRED_API_KEY.strip():
        _renkli_print("🟢 FRED API: AKTİF (Global Veriler)", "yesil")
    else:
        _renkli_print("🔴 FRED API: DEVRE DIŞI (API anahtarı yok)", "kirmizi")

    if seans_kontrolu():
        _renkli_print("🟢 BİST seans saatleri içinde — Borsa açık", "yesil")
    else:
        _renkli_print("🔴 BİST seans saatleri dışında — Borsa kapalı", "kirmizi")

    from config import OTONOM_MOD
    if OTONOM_MOD:
        otonom_mod_baslat()
    else:
        # Ana menüyü göster (Manuel mod)
        ana_menu()


if __name__ == "__main__":
    main()
