# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Backtesting Modülü
Trailing stop, Sharpe oranı ve gelişmiş performans metrikleri ile geçmiş veri testi.
"""

import os
import csv
import math
from datetime import datetime
import pandas as pd
import pandas as pd
from config import KADEMELI_KAR_ALMA, STOP_LOSS, BREAK_EVEN_STOP_AKTIF, INTERVAL, TRAILING_STOP_AKTIF, TRAILING_ATR_CARPAN
from veri import veri_cek
from analiz import indikator_hesapla
from sinyal import sinyal_skoru_hesapla, trailing_stop_hesapla
from logger import hata_logla, bilgi_logla


# ============================================================
# PERFORMANS METRİKLERİ
# ============================================================

def sharpe_orani_hesapla(getiriler: list, risksiz_oran: float = 0.0) -> float:
    """
    Sharpe Oranı: (Rp - Rf) / σp
    Portföy getirisinin, aldığı riske değip değmediğini ölçer.

    Args:
        getiriler: Her işlemin % getirisinin listesi
        risksiz_oran: Risksiz faiz oranı (varsayılan %0)

    Returns:
        float: Sharpe oranı (> 1 iyi, > 2 çok iyi)
    """
    if not getiriler or len(getiriler) < 2:
        return 0.0

    ortalama = sum(getiriler) / len(getiriler)
    varyans = sum((g - ortalama) ** 2 for g in getiriler) / (len(getiriler) - 1)
    std_sapma = math.sqrt(varyans) if varyans > 0 else 0.0001

    return (ortalama - risksiz_oran) / std_sapma


def profit_factor_hesapla(kazanclar: list, kayiplar: list) -> float:
    """
    Profit Factor: Toplam Kazanç / Toplam Kayıp
    > 1.5 iyi, > 2 mükemmel.

    Args:
        kazanclar: Kazançlı işlemlerin getiri listesi
        kayiplar: Kayıplı işlemlerin getiri listesi (pozitif değer)

    Returns:
        float: Profit factor
    """
    toplam_kazanc = sum(abs(k) for k in kazanclar) if kazanclar else 0
    toplam_kayip = sum(abs(k) for k in kayiplar) if kayiplar else 0.0001

    return toplam_kazanc / toplam_kayip if toplam_kayip > 0 else float('inf')


# ============================================================
# ANA BACKTEST
# ============================================================

def backtest_yap(hisse: str, period: str = "60d", interval: str = None):
    """
    Geçmiş veriler üzerinde sinyal sisteminin performansını test eder.
    Trailing stop + Sharpe oranı + Profit Factor dahil.

    Args:
        hisse: Hisse sembolü (ör: "THYAO.IS")
        period: Test periyodu (ör: "60d")
        interval: Mum aralığı (varsayılan: config.INTERVAL)
    """
    if interval is None:
        interval = INTERVAL

    try:
        stop_tipi = "Trailing (ATR×{:.0f})".format(TRAILING_ATR_CARPAN) if TRAILING_STOP_AKTIF else "Sabit"

        print(f"\n{'='*55}")
        print(f"📊 BACKTEST: {hisse}")
        print(f"📅 Periyot: {period} | Aralık: {interval}")
        print(f"🎯 Kademeli Hedefler: {KADEMELI_KAR_ALMA} | 🛑 Stop: {stop_tipi}")
        print(f"🛡️  Break-Even Stop: {'Açık' if BREAK_EVEN_STOP_AKTIF else 'Kapalı'}")
        print(f"{'='*55}\n")

        # Veri çek
        bilgi_logla(f"Backtest için {hisse} verisi çekiliyor...")
        df = veri_cek(hisse, period=period, interval=interval)

        if df is None or df.empty:
            print(f"[HATA] {hisse} için veri çekilemedi.")
            return

        # İndikatörleri hesapla
        df = indikator_hesapla(df)
        if df is None or df.empty:
            print(f"[HATA] {hisse} için indikatörler hesaplanamadı.")
            return

        # ————————————————————————————————————————
        # SİMÜLASYON (Kademeli TP + Break-Even + Trailing Stop)
        # ————————————————————————————————————————
        islemler = []
        pozisyonda = False
        giris_fiyat = 0
        giris_index = 0
        giris_zaman = None
        en_yuksek_fiyat = 0     # Trailing stop için
        aktif_stop = 0          # Mevcut stop seviyesi
        
        # Kademeli Kar Alma Durumu
        kalan_pozisyon = 1.0    # 1.0 = %100 pozisyon
        tp_index = 0            # Hangi TP seviyesindeyiz (0=TP1, 1=TP2, vs)
        toplam_gerceklesen_kar = 0.0

        for i in range(50, len(df)):  # İlk 50 satır indikatör ısınması
            mevcut = df.iloc[:i+1]
            son = df.iloc[i]
            fiyat = float(son["close"])
            zaman = son.name if hasattr(son, "name") else i

            if not pozisyonda:
                # Sinyal skoru hesapla
                skor = sinyal_skoru_hesapla(mevcut)

                if skor >= 70:  # AL sinyali
                    pozisyonda = True
                    giris_fiyat = fiyat
                    giris_index = i
                    giris_zaman = zaman
                    en_yuksek_fiyat = fiyat
                    kalan_pozisyon = 1.0
                    tp_index = 0
                    toplam_gerceklesen_kar = 0.0

                    # İlk stop hesapla
                    atr = float(son.get("atr", 0)) if not pd.isna(son.get("atr", 0)) else 0
                    if TRAILING_STOP_AKTIF and atr > 0:
                        aktif_stop = trailing_stop_hesapla(fiyat, atr)
                    else:
                        aktif_stop = fiyat * (1 - STOP_LOSS)

            else:
                # Pozisyondayız
                # Güncel Hedef Fiyat:
                if tp_index < len(KADEMELI_KAR_ALMA):
                    hedef_fiyat = giris_fiyat * (1 + KADEMELI_KAR_ALMA[tp_index])
                else:
                    hedef_fiyat = float('inf') # Tüm hedefler vurulmuşsa trailing stoun takip etmesi beklenir

                # Trailing stop güncelleme: fiyat yükselince stop da yükselir
                if TRAILING_STOP_AKTIF:
                    atr = float(son.get("atr", 0)) if not pd.isna(son.get("atr", 0)) else 0
                    if fiyat > en_yuksek_fiyat:
                        en_yuksek_fiyat = fiyat
                        if atr > 0:
                            yeni_stop = trailing_stop_hesapla(fiyat, atr)
                            # Stop asla aşağı çekilmez
                            aktif_stop = max(aktif_stop, yeni_stop)
                else:
                    # Trailing kapalı, ama break-even aktifse giriş fiyatına çekme durumu daha önce TP1'de yapıldıysa korunur
                    pass

                # Kademeli TP Vuruldu mu?
                if tp_index < len(KADEMELI_KAR_ALMA) and fiyat >= hedef_fiyat:
                    # Bir TP seviyesi vuruldu. Pozisyonun 1/N kadarını sat (N = Toplam Hedef Sayısı)
                    satilacak_isim_orani = 1.0 / len(KADEMELI_KAR_ALMA)
                    # Eğer son TP ise kalanın tamamını sat
                    if tp_index == len(KADEMELI_KAR_ALMA) - 1:
                        satilacak_oran = kalan_pozisyon
                    else:
                        satilacak_oran = satilacak_isim_orani

                    kar_zarar = (fiyat - giris_fiyat) / giris_fiyat
                    toplam_gerceklesen_kar += (kar_zarar * satilacak_oran)
                    kalan_pozisyon -= satilacak_oran
                    
                    # Break-Even Stop (TP1 vurulunca stopu giriş fiyatına çek)
                    if BREAK_EVEN_STOP_AKTIF and tp_index == 0:
                        aktif_stop = max(aktif_stop, giris_fiyat * 1.002) # Komisyon payı için çok hafif üstü
                        bilgi_logla(f"[TR] Break-even stop aktif: {aktif_stop}")

                    tp_index += 1

                    # Eğer pozisyon bittiyse (Tüm TP'ler vuruldu) işlemi bitir
                    if kalan_pozisyon <= 0.001:
                        islemler.append({
                            "giris_zaman": str(giris_zaman),
                            "cikis_zaman": str(zaman),
                            "giris_fiyat": round(giris_fiyat, 2),
                            "cikis_fiyat": round(fiyat, 2),
                            "kar_zarar_yuzde": round(toplam_gerceklesen_kar * 100, 2),
                            "sonuc": "KAZANÇ",
                            "sure_mum": i - giris_index,
                            "stop_tipi": "kademeli_tp_full",
                        })
                        pozisyonda = False

                # Stop'a çarptı mı?
                elif fiyat <= aktif_stop:
                    # Stop'a çarptı
                    kar_zarar = (fiyat - giris_fiyat) / giris_fiyat
                    # Stop olan kısım = kalan_pozisyon
                    toplam_gerceklesen_kar += (kar_zarar * kalan_pozisyon)
                    
                    son_yuzde = toplam_gerceklesen_kar * 100
                    islemler.append({
                        "giris_zaman": str(giris_zaman),
                        "cikis_zaman": str(zaman),
                        "giris_fiyat": round(giris_fiyat, 2),
                        "cikis_fiyat": round(fiyat, 2),
                        "kar_zarar_yuzde": round(son_yuzde, 2),
                        "sonuc": "KAZANÇ" if son_yuzde > 0 else "KAYIP",
                        "sure_mum": i - giris_index,
                        "stop_tipi": "stop_out_kalan",
                    })
                    pozisyonda = False

        # Açık pozisyon kaldıysa kapat
        if pozisyonda:
            son_fiyat = float(df.iloc[-1]["close"])
            kar_zarar = (son_fiyat - giris_fiyat) / giris_fiyat
            toplam_gerceklesen_kar += (kar_zarar * kalan_pozisyon)
            son_yuzde = toplam_gerceklesen_kar * 100
            
            islemler.append({
                "giris_zaman": str(giris_zaman),
                "cikis_zaman": "AÇIK",
                "giris_fiyat": round(giris_fiyat, 2),
                "cikis_fiyat": round(son_fiyat, 2),
                "kar_zarar_yuzde": round(son_yuzde, 2),
                "sonuc": "AÇIK",
                "sure_mum": len(df) - giris_index,
                "stop_tipi": "acik",
            })

        # ————————————————————————————————————————
        # METRİKLER
        # ————————————————————————————————————————
        if not islemler:
            print("📭 Hiç işlem sinyali üretilmedi.")
            return

        toplam = len(islemler)
        kazanan = [x for x in islemler if x["sonuc"] == "KAZANÇ"]
        kaybeden = [x for x in islemler if x["sonuc"] == "KAYIP"]
        acik = [x for x in islemler if x["sonuc"] == "AÇIK"]

        kazanan_sayisi = len(kazanan)
        kaybeden_sayisi = len(kaybeden)
        tamamlanan = kazanan_sayisi + kaybeden_sayisi
        kazanma_yuzdesi = (kazanan_sayisi / tamamlanan * 100 if tamamlanan > 0 else 0)

        kapanan_getiriler = [x["kar_zarar_yuzde"] for x in islemler if x["sonuc"] != "AÇIK"]
        toplam_kar = sum(kapanan_getiriler)

        kazanc_listesi = [x["kar_zarar_yuzde"] for x in kazanan]
        kayip_listesi = [x["kar_zarar_yuzde"] for x in kaybeden]

        ort_kazanc = sum(kazanc_listesi) / kazanan_sayisi if kazanan_sayisi > 0 else 0
        ort_kayip = sum(kayip_listesi) / kaybeden_sayisi if kaybeden_sayisi > 0 else 0

        # ————— GELİŞMİŞ METRİKLER —————

        # Sharpe Oranı
        sharpe = sharpe_orani_hesapla(kapanan_getiriler, risksiz_oran=0.0)

        # Profit Factor
        pf = profit_factor_hesapla(kazanc_listesi, kayip_listesi)

        # Maksimum drawdown (ardışık kayıp toplamı)
        max_drawdown = 0
        current_drawdown = 0
        for islem in islemler:
            if islem["sonuc"] == "KAYIP":
                current_drawdown += abs(islem["kar_zarar_yuzde"])
                max_drawdown = max(max_drawdown, current_drawdown)
            else:
                current_drawdown = 0

        # Beklenen değer (Expectancy)
        beklenen_deger = 0
        if tamamlanan > 0:
            beklenen_deger = (kazanma_yuzdesi / 100 * ort_kazanc) + ((1 - kazanma_yuzdesi / 100) * ort_kayip)

        # Seriler
        en_uzun_kazanma = 0
        en_uzun_kaybetme = 0
        mevcut_kazanma = 0
        mevcut_kaybetme = 0
        for islem in islemler:
            if islem["sonuc"] == "KAZANÇ":
                mevcut_kazanma += 1
                mevcut_kaybetme = 0
                en_uzun_kazanma = max(en_uzun_kazanma, mevcut_kazanma)
            elif islem["sonuc"] == "KAYIP":
                mevcut_kaybetme += 1
                mevcut_kazanma = 0
                en_uzun_kaybetme = max(en_uzun_kaybetme, mevcut_kaybetme)

        # Ekrana yazdır
        print(f"{'─'*55}")
        print(f"📋 BACKTEST SONUÇLARI — {hisse}")
        print(f"{'─'*55}")
        print(f"📊 Toplam İşlem       : {toplam}")
        print(f"✅ Kazanan İşlem      : {kazanan_sayisi} (%{kazanma_yuzdesi:.1f})")
        print(f"❌ Kaybeden İşlem     : {kaybeden_sayisi}")
        if acik:
            print(f"🔄 Açık Pozisyon      : {len(acik)}")
        print(f"{'─'*55}")
        print(f"💰 Toplam Kâr/Zarar   : %{toplam_kar:.2f}")
        print(f"📈 Ort. Kazanç        : %{ort_kazanc:.2f}")
        print(f"📉 Ort. Kayıp         : %{ort_kayip:.2f}")
        print(f"📉 Maks. Drawdown     : %{max_drawdown:.2f}")
        print(f"{'─'*55}")
        print(f"📐 Sharpe Oranı       : {sharpe:.2f}  {'✅' if sharpe > 1 else '⚠️' if sharpe > 0 else '❌'}")
        print(f"📐 Profit Factor      : {pf:.2f}  {'✅' if pf > 1.5 else '⚠️' if pf > 1 else '❌'}")
        print(f"📐 Beklenen Değer     : %{beklenen_deger:.3f} / işlem")
        print(f"{'─'*55}")
        print(f"🔥 En Uzun Kazanma    : {en_uzun_kazanma} işlem")
        print(f"❄️  En Uzun Kaybetme   : {en_uzun_kaybetme} işlem")
        print(f"🛑 Stop Tipi          : {stop_tipi}")
        print(f"{'─'*55}")

        # İşlem detayları
        print(f"\n📝 İşlem Detayları:")
        print(f"{'No':>3} | {'Giriş':>10} | {'Çıkış':>10} | {'K/Z %':>8} | {'Sonuç':>8} | {'Süre':>5}")
        print(f"{'─'*60}")
        for idx, islem in enumerate(islemler, 1):
            sonuc_emoji = "✅" if islem["sonuc"] == "KAZANÇ" else ("❌" if islem["sonuc"] == "KAYIP" else "🔄")
            print(
                f"{idx:>3} | {islem['giris_fiyat']:>10.2f} | {islem['cikis_fiyat']:>10.2f} | "
                f"{islem['kar_zarar_yuzde']:>+7.2f}% | {sonuc_emoji} {islem['sonuc']:>6} | "
                f"{islem['sure_mum']:>4}m"
            )

        # ————————————————————————————————————————
        # CSV KAYDET
        # ————————————————————————————————————————
        csv_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest_sonuclari")
        os.makedirs(csv_dir, exist_ok=True)

        tarih = datetime.now().strftime("%Y%m%d_%H%M")
        dosya = os.path.join(csv_dir, f"backtest_{hisse.replace('.IS', '')}_{tarih}.csv")

        with open(dosya, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=islemler[0].keys())
            writer.writeheader()
            writer.writerows(islemler)

        print(f"\n💾 Sonuçlar kaydedildi: {dosya}")

        # ————————————————————————————————————————
        # VERİTABANINA KAYDET
        # ————————————————————————————————————————
        try:
            from veritabani import backtest_kaydet
            backtest_kaydet(hisse, period, interval, {
                "toplam_islem": toplam,
                "kazanan": kazanan_sayisi,
                "kaybeden": kaybeden_sayisi,
                "kazanma_yuzdesi": kazanma_yuzdesi,
                "toplam_kar_zarar": toplam_kar,
                "ort_kazanc": ort_kazanc,
                "ort_kayip": ort_kayip,
                "max_drawdown": max_drawdown,
                "sharpe_orani": sharpe,
                "profit_factor": pf,
                "en_uzun_kazanma": en_uzun_kazanma,
                "en_uzun_kaybetme": en_uzun_kaybetme,
            })
            print("💾 Backtest sonuçları veritabanına kaydedildi.")
        except Exception as e:
            hata_logla(f"Backtest DB kayıt hatası: {e}", e)

    except Exception as e:
        hata_logla(f"Backtest hatası: {e}", e)
        print(f"[HATA] Backtest sırasında hata oluştu: {e}")


def toplu_backtest(hisse_listesi: list, period: str = "60d"):
    """
    Birden fazla hisse için toplu backtest yapar.

    Args:
        hisse_listesi: Hisse sembollerinin listesi
        period: Test periyodu
    """
    print(f"\n{'='*60}")
    print(f"📊 TOPLU BACKTEST — {len(hisse_listesi)} hisse")
    print(f"{'='*60}")

    for i, hisse in enumerate(hisse_listesi, 1):
        print(f"\n[{i}/{len(hisse_listesi)}] {hisse} test ediliyor...")
        try:
            backtest_yap(hisse, period=period)
        except Exception as e:
            hata_logla(f"Toplu backtest — {hisse} hatası: {e}", e)
            print(f"[HATA] {hisse} backtest başarısız: {e}")

    print(f"\n{'='*60}")
    print(f"✅ Toplu backtest tamamlandı!")
    print(f"{'='*60}")
