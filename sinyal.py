# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Sinyal Üretme Modülü
İndikatörlere dayalı skor hesaplama, trailing stop ve sektör korelasyon kontrolü.
"""

from datetime import datetime
import pandas as pd
from config import (
    KADEMELI_KAR_ALMA, STOP_LOSS,
    TRAILING_STOP_AKTIF, TRAILING_ATR_CARPAN,
    SEKTOR_HARITASI, MAX_AYNI_SEKTOR_POZISYON,
)
from logger import hata_logla, bilgi_logla


# Global açık pozisyon sektör takibi
_acik_sektor_sayisi: dict[str, int] = {}


def trailing_stop_hesapla(fiyat: float, atr: float) -> float:
    """
    ATR bazlı dinamik trailing stop hesaplar.
    Stop Seviyesi = Fiyat - (ATR × çarpan)
    Fiyat yükseldikçe stop yükselir ama asla aşağı çekilmez.

    Args:
        fiyat: Mevcut fiyat
        atr: ATR(14) değeri

    Returns:
        float: Trailing stop seviyesi
    """
    if not TRAILING_STOP_AKTIF or atr <= 0:
        return fiyat * (1 - STOP_LOSS)

    trailing = fiyat - (atr * TRAILING_ATR_CARPAN)
    sabit_stop = fiyat * (1 - STOP_LOSS)

    # Daha koruyucu olanı seç (daha yüksek olan)
    return max(trailing, sabit_stop)


def sektor_kontrol(hisse: str) -> tuple[bool, str]:
    """
    Portföy korelasyon kontrolü yapar.
    Aynı sektörden çok fazla pozisyon açılmasını engeller.

    Args:
        hisse: Hisse sembolü

    Returns:
        (izin_var, sektor): (True/False, sektör adı)
    """
    sektor = SEKTOR_HARITASI.get(hisse, "Diğer")
    mevcut = _acik_sektor_sayisi.get(sektor, 0)

    if mevcut >= MAX_AYNI_SEKTOR_POZISYON:
        bilgi_logla(
            f"[SEKTÖR] {hisse} ({sektor}) REDDEDİLDİ — "
            f"sektörde zaten {mevcut} pozisyon var"
        )
        return False, sektor

    return True, sektor


def sektor_pozisyon_ac(hisse: str):
    """Sektör pozisyon sayacını artırır."""
    sektor = SEKTOR_HARITASI.get(hisse, "Diğer")
    _acik_sektor_sayisi[sektor] = _acik_sektor_sayisi.get(sektor, 0) + 1
    bilgi_logla(f"[SEKTÖR] {sektor} pozisyon açıldı → toplam: {_acik_sektor_sayisi[sektor]}")


def sektor_pozisyon_kapat(hisse: str):
    """Sektör pozisyon sayacını azaltır."""
    sektor = SEKTOR_HARITASI.get(hisse, "Diğer")
    mevcut = _acik_sektor_sayisi.get(sektor, 0)
    _acik_sektor_sayisi[sektor] = max(0, mevcut - 1)
    bilgi_logla(f"[SEKTÖR] {sektor} pozisyon kapatıldı → toplam: {_acik_sektor_sayisi[sektor]}")


def sektor_sayaci_sifirla():
    """Tüm sektör sayaçlarını sıfırlar (gün sonu vb.)."""
    _acik_sektor_sayisi.clear()


def sinyal_skoru_hesapla(df: pd.DataFrame) -> int:
    """
    Son mum verisine göre 0-100 arası sinyal skoru hesaplar.

    Puanlama:
        RSI          → -20 ile +20 arası
        MACD         → -15 ile +15 arası
        EMA          → -15 ile +15 arası
        Bollinger    → -10 ile +10 arası
        Hacim        → -5  ile +15 arası

    50 baz puan + toplam değişim → 0-100 arasına kırpılır.

    Args:
        df: İndikatörleri hesaplanmış DataFrame

    Returns:
        int: 0-100 arası sinyal skoru
    """
    try:
        if df is None or df.empty:
            return 50  # Nötr

        son = df.iloc[-1]
        onceki = df.iloc[-2] if len(df) >= 2 else son

        puan = 50  # Baz puan (nötr)

        # ————————————————————————————————————————
        # RSI PUANLAMA
        # ————————————————————————————————————————
        rsi = son.get("rsi")
        if rsi is not None and not pd.isna(rsi):
            if rsi < 30:
                puan += 20     # Aşırı satım → güçlü AL
            elif 30 <= rsi < 45:
                puan += 10
            elif 55 <= rsi < 70:
                puan -= 10
            elif rsi >= 70:
                puan -= 20     # Aşırı alım → güçlü SAT

        # ————————————————————————————————————————
        # MACD PUANLAMA
        # ————————————————————————————————————————
        macd_hist = son.get("macd_hist")
        macd_hist_onceki = onceki.get("macd_hist")
        macd = son.get("macd")
        macd_sinyal = son.get("macd_sinyal")

        if macd_hist is not None and not pd.isna(macd_hist):
            # Histogram sıfırı geçti mi?
            if macd_hist_onceki is not None and not pd.isna(macd_hist_onceki):
                if macd_hist > 0 and macd_hist_onceki <= 0:
                    puan += 15   # Pozitife döndü
                elif macd_hist < 0 and macd_hist_onceki >= 0:
                    puan -= 15   # Negatife döndü

            # MACD > sinyal ve artıyor mu?
            if macd is not None and macd_sinyal is not None:
                if not pd.isna(macd) and not pd.isna(macd_sinyal):
                    if macd > macd_sinyal and macd_hist > 0:
                        puan += 10
                    elif macd < macd_sinyal and macd_hist < 0:
                        puan -= 10

        # ————————————————————————————————————————
        # EMA PUANLAMA
        # ————————————————————————————————————————
        ema9 = son.get("ema9")
        ema21 = son.get("ema21")
        ema50 = son.get("ema50")

        if all(v is not None and not pd.isna(v) for v in [ema9, ema21, ema50]):
            if ema9 > ema21 > ema50:
                puan += 15     # Güçlü yükseliş trendi
            elif ema9 > ema21:
                puan += 8
            elif ema9 < ema21 < ema50:
                puan -= 15     # Güçlü düşüş trendi
            elif ema9 < ema21:
                puan -= 8

        # ————————————————————————————————————————
        # BOLLİNGER BANDS PUANLAMA
        # ————————————————————————————————————————
        close = son.get("close")
        bb_ust = son.get("bb_ust")
        bb_alt = son.get("bb_alt")
        bb_orta = son.get("bb_orta")

        if close is not None and not pd.isna(close):
            if bb_alt is not None and not pd.isna(bb_alt):
                if close <= bb_alt:
                    puan += 10     # Alt banda değdi
            if bb_ust is not None and not pd.isna(bb_ust):
                if close >= bb_ust:
                    puan -= 10     # Üst banda değdi
            if bb_orta is not None and not pd.isna(bb_orta):
                if close > bb_orta and (bb_alt is None or pd.isna(bb_alt) or close > bb_alt):
                    puan += 5      # Orta bandın üstünde

        # ————————————————————————————————————————
        # HACİM PUANLAMA
        # ————————————————————————————————————————
        hacim_orani = son.get("hacim_orani")
        if hacim_orani is not None and not pd.isna(hacim_orani):
            fiyat_degisim = 0
            if close is not None and not pd.isna(close):
                onceki_close = onceki.get("close")
                if onceki_close is not None and not pd.isna(onceki_close) and onceki_close > 0:
                    fiyat_degisim = (close - onceki_close) / onceki_close

            if hacim_orani > 2.0 and fiyat_degisim > 0:
                puan += 15     # Yüksek hacimle fiyat artışı
            elif hacim_orani > 1.5:
                puan += 8
            elif hacim_orani < 0.5:
                puan -= 5

        # ————————————————————————————————————————
        # GELİŞMİŞ FİLTRELER (ADX, SQUEEZE, HACİM KALİTESİ, RS)
        # ————————————————————————————————————————
        from config import ADX_FILTER_AKTIF, SQUEEZE_AKTIF, HACIM_KALITE_AKTIF, RS_BIST100_AKTIF, REJIM_FILTRESI_AKTIF

        # Rejim Ağırlıkları
        rejim = son.get("rejim", "BILINMIYOR")
        if REJIM_FILTRESI_AKTIF:
            # RANGE piyasasında trend indikatörlerine (MACD/EMA) dayalı alımları cezalandır
            if rejim == "RANGE" and puan > 50:
                puan -= 10
            # Yüksek Vola piyasasında riskleri azalt
            if rejim == "YUKSEK_VOLATILITE" and puan > 50:
                puan -= 5

        # ADX Trend Filtresi (Trend zayıfsa trend alımlarını zayıflat)
        if ADX_FILTER_AKTIF:
            adx = son.get("adx")
            if adx is not None and not pd.isna(adx):
                if adx < 20 and puan > 60:
                    puan -= 15
                elif adx > 25 and son.get("plus_di", 0) > son.get("minus_di", 0):
                    puan += 5

        # Squeeze (Sıkışma Kırılımı)
        if SQUEEZE_AKTIF:
            squeeze_on_onceki = onceki.get("squeeze_on")
            squeeze_on = son.get("squeeze_on")
            if squeeze_on_onceki is not None and squeeze_on is not None:
                # Sıkışmadan ÇIKIŞ (Patlama öncesi/anı) + Fiyat BB Orta bandın üzerinde
                if squeeze_on_onceki and not squeeze_on and close > bb_orta:
                    puan += 15

        # Hacim Kalitesi (MFI ve OBV)
        if HACIM_KALITE_AKTIF:
            mfi = son.get("mfi")
            obv = son.get("obv")
            obv_onceki = onceki.get("obv")
            if mfi is not None and not pd.isna(mfi):
                # AL sinyali var ama para çıkışı var
                if puan > 60 and mfi < 40:
                    puan -= 10
            if obv is not None and obv_onceki is not None:
                # Fiyat artıyor ama OBV düşüyorsa (Negatif Uyumsuzluk)
                fiyat_artis = close > onceki.get("close", close)
                if fiyat_artis and obv < obv_onceki and puan > 60:
                    puan -= 10

        # Relative Strength (RS vs BIST100)
        if RS_BIST100_AKTIF:
            rs = son.get("rs")
            rs_ema = son.get("rs_ema10")
            if rs is not None and rs_ema is not None and not pd.isna(rs) and not pd.isna(rs_ema):
                # BIST100'den daha zayıf performans gösteren hisseleri alma
                if rs < rs_ema and puan > 60:
                    puan -= 10

        # 0-100 arasına kırp
        puan = max(0, min(100, puan))
        return puan

    except Exception as e:
        hata_logla(f"Sinyal skoru hesaplama hatası: {e}", e)
        return 50


def sinyal_uret(hisse: str, df: pd.DataFrame) -> dict | None:
    """
    Hisse için tam sinyal bilgisi üretir.

    Args:
        hisse: Hisse sembolü
        df: İndikatörleri hesaplanmış DataFrame

    Returns:
        Sinyal dict'i veya hata durumunda None
    """
    try:
        if df is None or df.empty:
            return None

        son = df.iloc[-1]
        skor = sinyal_skoru_hesapla(df)

        # Karar
        if skor >= 70:
            karar = "AL"
        elif skor <= 49:
            karar = "SAT"
        else:
            karar = "NÖTR"

        # Son fiyat
        son_fiyat = float(son.get("close", 0))

        # RSI
        rsi = son.get("rsi")
        rsi = round(float(rsi), 2) if rsi is not None and not pd.isna(rsi) else 0.0

        # MACD durumu
        macd = son.get("macd")
        macd_sinyal = son.get("macd_sinyal")
        if macd is not None and macd_sinyal is not None and not pd.isna(macd) and not pd.isna(macd_sinyal):
            if macd > macd_sinyal:
                macd_durum = "Yükseliş (MACD > Sinyal)"
            else:
                macd_durum = "Düşüş (MACD < Sinyal)"
        else:
            macd_durum = "Belirsiz"

        # EMA durumu
        ema9 = son.get("ema9")
        ema21 = son.get("ema21")
        ema50 = son.get("ema50")
        if all(v is not None and not pd.isna(v) for v in [ema9, ema21, ema50]):
            if ema9 > ema21 > ema50:
                ema_durum = "Güçlü Yükseliş (EMA9>21>50)"
            elif ema9 > ema21:
                ema_durum = "Yükseliş (EMA9>21)"
            elif ema9 < ema21 < ema50:
                ema_durum = "Güçlü Düşüş (EMA9<21<50)"
            elif ema9 < ema21:
                ema_durum = "Düşüş (EMA9<21)"
            else:
                ema_durum = "Nötr"
        else:
            ema_durum = "Hesaplanamadı"

        # Hacim oranı
        hacim_orani = son.get("hacim_orani")
        hacim_orani = round(float(hacim_orani), 2) if hacim_orani is not None and not pd.isna(hacim_orani) else 0.0

        # ATR
        atr = son.get("atr")
        atr = round(float(atr), 2) if atr is not None and not pd.isna(atr) else 0.0

        # Hedef ve stop
        from config import KADEMELI_KAR_ALMA, STOP_LOSS
        hedef_fiyat = round(son_fiyat * (1 + KADEMELI_KAR_ALMA[-1]), 2) # Son hedef
        hedef_fiyatlar = [round(son_fiyat * (1 + tp), 2) for tp in KADEMELI_KAR_ALMA]

        # Trailing Stop (ATR bazlı) veya sabit stop
        if TRAILING_STOP_AKTIF and atr > 0:
            stop_loss = round(trailing_stop_hesapla(son_fiyat, atr), 2)
        else:
            stop_loss = round(son_fiyat * (1 - STOP_LOSS), 2)

        # Sektör bilgisi
        sektor = SEKTOR_HARITASI.get(hisse, "Diğer")
        
        # Piyasa Rejimi
        rejim = son.get("rejim", "BILINMIYOR")

        sinyal = {
            "hisse": hisse,
            "skor": skor,
            "karar": karar,
            "son_fiyat": round(son_fiyat, 2),
            "rsi": rsi,
            "macd_durum": macd_durum,
            "ema_durum": ema_durum,
            "hacim_orani": hacim_orani,
            "atr": atr,
            "hedef_fiyat": hedef_fiyat,
            "hedef_fiyatlar": hedef_fiyatlar,
            "stop_loss": stop_loss,
            "trailing_stop": TRAILING_STOP_AKTIF,
            "sektor": sektor,
            "rejim": rejim,
            "zaman": datetime.now(),
        }

        bilgi_logla(f"{hisse} → Skor: {skor}, Karar: {karar}, Fiyat: {son_fiyat}, Stop: {stop_loss} ({'trailing' if TRAILING_STOP_AKTIF else 'sabit'})")
        return sinyal

    except Exception as e:
        hata_logla(f"{hisse} sinyal üretme hatası: {e}", e)
        return None
