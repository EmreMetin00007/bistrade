# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Veri Çekme Modülü
yfinance ile BIST hisse verilerini çeker.
"""

import time
import yfinance as yf
import pandas as pd
from logger import hata_logla, bilgi_logla


import json
import os
from pathlib import Path

from typing import Optional

def _ws_fiyat_bul(hisse: str) -> Optional[float]:
    """canli_fiyatlar.json içinden hissenin en son fiyatını bulmaya çalışır."""
    from config import WS_VERI_ZAMAN_ASIMI
    
    # THYAO.IS -> THYAO:TR donusumu
    ws_hisse = hisse.replace(".IS", ":TR")
    dosya = Path(__file__).parent / "data" / "canli_fiyatlar.json"
    
    if not dosya.exists():
        return None
        
    try:
        with open(dosya, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        if ws_hisse not in data:
            return None
            
        hisse_data = data[ws_hisse]
        
        # Zaman asimi kontrolu
        if time.time() - hisse_data.get("ts", 0) > WS_VERI_ZAMAN_ASIMI:
            bilgi_logla(f"[SİSTEM] {hisse} canlı verisi {WS_VERI_ZAMAN_ASIMI} saniyeden eski. yfinance kullanılacak.")
            return None
            
        # Raw payload icinden fiyati bul (Ornek yapilara gore heuristik)
        raw = str(hisse_data.get("raw", ""))
        # Basit regex veya string arama ile fiyati cikarabiliriz ama 
        # dictionary parse etmek daha guvenli.
        import re
        # "P": 320.5 veya "P":320.5 formatini ara
        match = re.search(r'["\']P["\']\s*:\s*([\d\.]+)', raw)
        if match:
            return float(match.group(1))
            
    except Exception as e:
        hata_logla(f"WS fiyat okuma hatası ({hisse}): {e}", e)
        
    return None

def veri_cek(hisse: str, period: str = "5d", interval: str = "15m") -> Optional[pd.DataFrame]:
    """
    Tek bir hisse için yfinance'den OHLCV verisi çeker.
    Eğer canlı WebSocket verisi taze ise, son mumu canlı fiyatla günceller (Fallback).
    """
    for deneme in range(1, 4):
        try:
            ticker = yf.Ticker(hisse)
            df = ticker.history(period=period, interval=interval)

            if df is None or df.empty:
                bilgi_logla(f"[UYARI] {hisse} için veri boş geldi (deneme {deneme}/3)")
                time.sleep(2)
                continue

            # Sütun isimlerini standartlaştır
            df.columns = [col.lower().replace(" ", "_") for col in df.columns]

            # Gerekli sütunları kontrol et
            gerekli = ["open", "high", "low", "close", "volume"]
            for s in gerekli:
                if s not in df.columns:
                    bilgi_logla(f"[UYARI] {hisse} verisinde '{s}' sütunu eksik")
                    return None

            # NaN satırları temizle
            df = df.dropna(subset=["close", "volume"])

            if len(df) < 20:
                bilgi_logla(f"[UYARI] {hisse} verisi yetersiz: {len(df)} satır")
                return None
                
            # UTC olan zaman dilimini Türkiye saatine (Europe/Istanbul) çevir
            if df.index.tz is not None:
                df.index = df.index.tz_convert('Europe/Istanbul')
            else:
                df.index = df.index.tz_localize('UTC').tz_convert('Europe/Istanbul')

            # --- FALLBACK: CANLI WS VERİSİ İLE GÜNCELLEME ---
            canli_fiyat = _ws_fiyat_bul(hisse)
            if canli_fiyat is not None:
                son_kapanis = df['close'].iloc[-1]
                # Sadece mantikli sinirlar icindeyse guncelle (hatali parse'i engelle)
                if abs(canli_fiyat - son_kapanis) / son_kapanis < 0.10: 
                    df.iloc[-1, df.columns.get_loc('close')] = canli_fiyat
                    # High ve Low ayari
                    if canli_fiyat > df['high'].iloc[-1]:
                        df.iloc[-1, df.columns.get_loc('high')] = canli_fiyat
                    if canli_fiyat < df['low'].iloc[-1]:
                        df.iloc[-1, df.columns.get_loc('low')] = canli_fiyat
                    bilgi_logla(f"[OK] {hisse} verisi çekildi: {len(df)} mum (⚡ WS CANLI: {canli_fiyat})")
                else:
                    bilgi_logla(f"[OK] {hisse} verisi çekildi: {len(df)} mum (🐢 YFinance)")
            else:
                bilgi_logla(f"[OK] {hisse} verisi çekildi: {len(df)} mum (🐢 YFinance)")
            # ------------------------------------------------
            
            return df

        except Exception as e:
            hata_logla(f"{hisse} veri çekme hatası (deneme {deneme}/3): {e}", e)
            time.sleep(2)

    bilgi_logla(f"[HATA] {hisse} verisi 3 denemede çekilemedi, atlanıyor.")
    return None


def tum_hisseleri_cek(hisse_listesi: list, period: str = "5d", interval: str = "15m") -> dict:
    """
    Tüm hisse listesi için verileri çeker.

    Args:
        hisse_listesi: Hisse sembollerinin listesi
        period: Veri periyodu
        interval: Mum aralığı

    Returns:
        Dict: {hisse_sembolü: DataFrame}
    """
    veriler = {}
    toplam = len(hisse_listesi)

    for i, hisse in enumerate(hisse_listesi, 1):
        try:
            bilgi_logla(f"Veri çekiliyor: {hisse} ({i}/{toplam})")
            df = veri_cek(hisse, period, interval)

            if df is not None:
                veriler[hisse] = df
            else:
                bilgi_logla(f"[ATLA] {hisse} verisi alınamadı")

            # Rate limit koruması — her istek arasında 0.5 saniye bekle
            if i < toplam:
                time.sleep(0.5)

        except Exception as e:
            hata_logla(f"{hisse} çekilirken beklenmeyen hata: {e}", e)
            continue

    bilgi_logla(f"Toplam {len(veriler)}/{toplam} hisse verisi başarıyla çekildi.")
    return veriler


def hisse_bilgi(hisse: str) -> dict:
    """
    Hisse hakkında temel bilgileri döner.

    Args:
        hisse: Hisse sembolü (ör: "THYAO.IS")

    Returns:
        Dict: {"ad": str, "sektor": str, "piyasa_degeri": float}
    """
    try:
        ticker = yf.Ticker(hisse)
        info = ticker.info

        return {
            "ad": info.get("longName", info.get("shortName", hisse)),
            "sektor": info.get("sector", "Bilinmiyor"),
            "piyasa_degeri": info.get("marketCap", 0),
        }
    except Exception as e:
        hata_logla(f"{hisse} bilgi çekme hatası: {e}", e)
        return {
            "ad": hisse.replace(".IS", ""),
            "sektor": "Bilinmiyor",
            "piyasa_degeri": 0,
        }
