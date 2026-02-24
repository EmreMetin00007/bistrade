# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Teknik Analiz Modülü
pandas-ta ile indikatör hesaplama ve hacim filtresi.
"""

import pandas as pd
import ta
from typing import Optional
from logger import hata_logla, bilgi_logla

# Global Cache for BIST100
_bist100_cache = {}

def _bist100_verisi_getir() -> Optional[pd.DataFrame]:
    """
    BIST100 verisini çeker ve önbellekte (cache) tutar.
    Multitimeframe aramalarında her seferinde baştan çekmemek için.
    """
    from veri import veri_cek
    from config import PERIOD, INTERVAL
    
    cache_key = f"XU100_{PERIOD}_{INTERVAL}"
    
    if cache_key in _bist100_cache:
        return _bist100_cache[cache_key]
        
    try:
        bist_df = veri_cek("XU100.IS", period=PERIOD, interval=INTERVAL)
        if bist_df is not None and not bist_df.empty:
            _bist100_cache[cache_key] = bist_df
            return bist_df
    except Exception as e:
        hata_logla(f"BIST100 verisi çekilirken hata: {e}", e)
        
    return None

def piyasa_rejimi_belirle(df: pd.DataFrame) -> pd.DataFrame:
    """
    Piyasa rejimini Trend, Range veya High Volatility olarak belirler.
    Requires ADX and ATR.
    """
    if "adx" not in df.columns or "atr" not in df.columns:
        df["rejim"] = "BILINMIYOR"
        return df
        
    # ATR'nin 14 periyotluk hareketli ortalaması
    df["atr_sma14"] = df["atr"].rolling(window=14).mean()
    
    def _rejim_satir(row):
        adx = row.get("adx")
        atr = row.get("atr")
        atr_sma = row.get("atr_sma14")
        
        if pd.isna(adx) or pd.isna(atr) or pd.isna(atr_sma):
            return "BILINMIYOR"
            
        # Volatilite çok yüksek ve artışta ise
        if atr > atr_sma * 1.5:
            return "YUKSEK_VOLATILITE"
            
        if adx > 25:
            return "TREND"
        elif adx < 20:
            return "RANGE"
            
        return "GECIS"
        
    df["rejim"] = df.apply(_rejim_satir, axis=1)
    return df



def indikator_hesapla(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    DataFrame'e tüm teknik indikatörleri hesaplar ve sütun olarak ekler.

    Hesaplanan indikatörler:
        - RSI(14)
        - MACD(12, 26, 9)
        - Bollinger Bands(20, 2)
        - EMA(9), EMA(21), EMA(50)
        - ATR(14)
        - Hacim oranı (son hacim / 20 periyot ortalama)
        - Stochastic RSI
        - Williams %R

    Args:
        df: OHLCV verileri içeren DataFrame

    Returns:
        İndikatörler eklenmiş DataFrame veya hata durumunda None
    """
    try:
        if df is None or df.empty or len(df) < 50:
            bilgi_logla("[UYARI] İndikatör hesaplama için yeterli veri yok")
            return None

        result = df.copy()

        # ————— RSI(14) —————
        from ta.momentum import RSIIndicator
        rsi_ind = RSIIndicator(close=result["close"], window=14)
        result["rsi"] = rsi_ind.rsi()

        # ————— MACD(12, 26, 9) —————
        from ta.trend import MACD
        macd_ind = MACD(close=result["close"], window_fast=12, window_slow=26, window_sign=9)
        result["macd"] = macd_ind.macd()
        result["macd_sinyal"] = macd_ind.macd_signal()
        result["macd_hist"] = macd_ind.macd_diff()

        # ————— Bollinger Bands(20, 2) —————
        from ta.volatility import BollingerBands
        bb_ind = BollingerBands(close=result["close"], window=20, window_dev=2)
        result["bb_ust"] = bb_ind.bollinger_hband()
        result["bb_orta"] = bb_ind.bollinger_mavg()
        result["bb_alt"] = bb_ind.bollinger_lband()

        # ————— EMA(9, 21, 50) —————
        from ta.trend import EMAIndicator
        result["ema9"] = EMAIndicator(close=result["close"], window=9).ema_indicator()
        result["ema21"] = EMAIndicator(close=result["close"], window=21).ema_indicator()
        result["ema50"] = EMAIndicator(close=result["close"], window=50).ema_indicator()

        # ————— ATR(14) —————
        from ta.volatility import AverageTrueRange
        atr_ind = AverageTrueRange(high=result["high"], low=result["low"], close=result["close"], window=14)
        result["atr"] = atr_ind.average_true_range()

        # ————— Hacim Oranı —————
        if "volume" in result.columns:
            result["hacim_sma20"] = result["volume"].rolling(window=20).mean()
            result["hacim_orani"] = result["volume"] / result["hacim_sma20"]

        # ————— Stochastic RSI —————
        from ta.momentum import StochRSIIndicator
        stoch_ind = StochRSIIndicator(close=result["close"], window=14)
        result["stoch_rsi_k"] = stoch_ind.stochrsi_k()
        result["stoch_rsi_d"] = stoch_ind.stochrsi_d()

        # ————— Williams %R —————
        from ta.momentum import WilliamsRIndicator
        will_ind = WilliamsRIndicator(high=result["high"], low=result["low"], close=result["close"], lbp=14)
        result["williams_r"] = will_ind.williams_r()

        # ————— ADX(14) ve +/- DI —————
        from config import ADX_FILTER_AKTIF, SQUEEZE_AKTIF, HACIM_KALITE_AKTIF, RS_BIST100_AKTIF, REJIM_FILTRESI_AKTIF
        
        if ADX_FILTER_AKTIF or REJIM_FILTRESI_AKTIF:
            from ta.trend import ADXIndicator
            adx_ind = ADXIndicator(high=result["high"], low=result["low"], close=result["close"], window=14)
            result["adx"] = adx_ind.adx()
            result["plus_di"] = adx_ind.adx_pos()
            result["minus_di"] = adx_ind.adx_neg()

        # ————— Squeeze (Keltner Channel) —————
        if SQUEEZE_AKTIF:
            from ta.volatility import KeltnerChannel
            kc_ind = KeltnerChannel(high=result["high"], low=result["low"], close=result["close"], window=20, window_atr=10)
            result["kc_ust"] = kc_ind.keltner_channel_hband()
            result["kc_alt"] = kc_ind.keltner_channel_lband()
            
            # Squeeze Durumu: Bollinger Bantları Keltner Kanalının içine girmişse (daralma)
            if "bb_ust" in result.columns and "bb_alt" in result.columns:
                result["squeeze_on"] = (result["bb_ust"] < result["kc_ust"]) & (result["bb_alt"] > result["kc_alt"])

        # ————— Hacim Kalitesi (OBV ve MFI) —————
        if HACIM_KALITE_AKTIF and "volume" in result.columns:
            from ta.volume import OnBalanceVolumeIndicator, MFIIndicator
            obv_ind = OnBalanceVolumeIndicator(close=result["close"], volume=result["volume"])
            result["obv"] = obv_ind.on_balance_volume()
            
            mfi_ind = MFIIndicator(high=result["high"], low=result["low"], close=result["close"], volume=result["volume"], window=14)
            result["mfi"] = mfi_ind.money_flow_index()

        # ————— Relative Strength (RS vs BIST100) —————
        if RS_BIST100_AKTIF:
            bist_df = _bist100_verisi_getir()
            if bist_df is not None and not bist_df.empty:
                # Tarih/Index uyumu için merge veya map
                result["bist100_close"] = bist_df["close"]
                result["rs"] = result["close"] / result["bist100_close"]
                
                # RS'in 10 günlük EMA'sı (Eğimi hesaplamak için)
                if result["rs"].notna().sum() > 10:
                    from ta.trend import EMAIndicator
                    result["rs_ema10"] = EMAIndicator(close=result["rs"], window=10).ema_indicator()
                else:
                    result["rs_ema10"] = result["rs"]

        # ————— Rejim Belirleme —————
        if REJIM_FILTRESI_AKTIF:
            result = piyasa_rejimi_belirle(result)

        # Son satırdaki NaN'leri kontrol et
        son = result.iloc[-1]
        
        # Sadece temel indikatörlerin NaN kontrolünü yapalım, Squeeze/ADX yeni eklendiği için baştaki satırlarda daha çok NaN olabilir.
        if pd.isna(son.get("rsi")) or pd.isna(son.get("macd")):
            bilgi_logla("[UYARI] Son satırdaki temel indikatörlerde NaN var, veri yetersiz olabilir")

        return result

    except Exception as e:
        hata_logla(f"İndikatör hesaplama hatası: {e}", e)
        return None


def hacim_filtresi(df: pd.DataFrame, min_hacim_tl: float) -> bool:
    """
    Hissenin günlük ortalama hacmini TL cinsinden kontrol eder.

    Args:
        df: OHLCV verileri içeren DataFrame
        min_hacim_tl: Minumum kabul edilen günlük TL hacmi

    Returns:
        True = hacim yeterli, False = hacim yetersiz
    """
    try:
        if df is None or df.empty:
            return False

        # Günlük hacmi TL cinsinden hesapla: hacim * kapanış fiyatı
        df_copy = df.copy()
        df_copy["hacim_tl"] = df_copy["volume"] * df_copy["close"]

        # Ortalama günlük hacim TL
        ortalama_hacim_tl = df_copy["hacim_tl"].mean()

        if ortalama_hacim_tl >= min_hacim_tl:
            return True
        else:
            bilgi_logla(
                f"Hacim yetersiz: {ortalama_hacim_tl:,.0f} TL "
                f"(minimum: {min_hacim_tl:,.0f} TL)"
            )
            return False

    except Exception as e:
        hata_logla(f"Hacim filtresi hatası: {e}", e)
        return False


def ust_zaman_dilimi_trend(hisse: str) -> str:
    """
    Üst zaman diliminde (1H) EMA200 kontrolü yapar.
    Multi-Timeframe Analysis: Trende karşı işlem filtreleme.

    Args:
        hisse: Hisse sembolü (ör: "THYAO.IS")

    Returns:
        "YUKSELIS" — Fiyat EMA200 üstünde (AL sinyali geçerli)
        "DUSUS"   — Fiyat EMA200 altında (AL sinyali filtrelenmeli)
        "BELIRSIZ" — Veri yetersiz veya hata
    """
    try:
        from config import MTF_AKTIF, MTF_INTERVAL, MTF_PERIOD, MTF_EMA_LENGTH

        if not MTF_AKTIF:
            return "YUKSELIS"  # Filtre kapalıysa tümüne izin ver

        from veri import veri_cek

        # 1 saatlik veriyi çek
        df_1h = veri_cek(hisse, period=MTF_PERIOD, interval=MTF_INTERVAL)

        if df_1h is None or df_1h.empty or len(df_1h) < MTF_EMA_LENGTH:
            bilgi_logla(f"[MTF] {hisse} için 1H veri yetersiz — filtre atlanıyor")
            return "BELIRSIZ"

        # EMA200 hesapla
        from ta.trend import EMAIndicator
        ema200 = EMAIndicator(close=df_1h["close"], window=MTF_EMA_LENGTH).ema_indicator()

        if ema200 is None or ema200.empty or pd.isna(ema200.iloc[-1]):
            return "BELIRSIZ"

        son_fiyat = float(df_1h["close"].iloc[-1])
        ema200_deger = float(ema200.iloc[-1])

        if son_fiyat > ema200_deger:
            bilgi_logla(f"[MTF] {hisse} → 1H EMA200 üstünde (BOĞA trendi)")
            return "YUKSELIS"
        else:
            bilgi_logla(f"[MTF] {hisse} → 1H EMA200 altında (AYI trendi)")
            return "DUSUS"

    except Exception as e:
        hata_logla(f"MTF trend kontrolü hatası ({hisse}): {e}", e)
        return "BELIRSIZ"
