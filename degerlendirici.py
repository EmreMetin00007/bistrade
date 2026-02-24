# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Değerlendirici Modülü (ML Phase 1)
Eski sinyallerin kâr/zarar hedeflerine ulaşıp ulaşmadığını kontrol eder.
"""

import time
import pandas as pd
from datetime import datetime, timedelta
from logger import hata_logla, bilgi_logla
from veritabani import acik_sinyalleri_getir, sinyal_sonuc_guncelle
from veri import veri_cek

def gecmis_sinyalleri_degerlendir():
    """
    Veritabanındaki açık sinyalleri dolaşır, o tarihten bugüne kadar ki fiyat hareketlerini
    kontrol ederek hedefin (veya stop'un) tutup tutmadığını bulur.
    """
    _baslik_yazdır("🔍 AÇIK SİNYALLER DEĞERLENDİRİLİYOR (PHASE 1)")
    
    _acik_sinyaller = acik_sinyalleri_getir()
    if not _acik_sinyaller:
        bilgi_logla("Değerlendirilecek açık sinyal bulunamadı.")
        return

    bilgi_logla(f"Toplam {len(_acik_sinyaller)} açık sinyal kontrol ediliyor...")
    
    # Aynı hisseyi defalarca çekmemek için basit bir önbellek
    # Sadece bugün için geçerli, çünkü dünden kalan sinyaller için bugünün verisi aynıdır.
    # Hisse -> DataFrame
    veri_onbellek = {}

    for islem in _acik_sinyaller:
        sinyal_id = islem["id"]
        hisse = islem["hisse"]
        karar = islem["karar"]
        sinyal_zamani_str = islem["zaman"]
        hedef_fiyat = islem["hedef_fiyat"]
        stop_loss = islem["stop_loss"]
        
        # Al sinyali değilse pas geç (şimdilik sadece AL sinyallerinin kârını ölçüyoruz)
        if karar not in ("AL", "GÜÇLÜ_AL"):
            continue
            
        if hedef_fiyat is None or stop_loss is None:
            continue
            
        try:
            # Zaman damgasını datetime objesine çevir
            sinyal_zamani = datetime.strptime(sinyal_zamani_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
            
        # Eğer sinyal daha yeni verilmişse (bugün), belki de henüz hedef/stop olması için çok erken
        # Yine de kontrol edelim. Veri çekimini hızlandırmak için 30 günlük veriyi alabiliriz.
        
        # Veriyi önbellekten veya yfinance'den al
        if hisse not in veri_onbellek:
            # Geçmiş 30 günün 15 dakikalık verisi genelde yeterlidir (sinyallerin kapanma süresi için)
            df = veri_cek(hisse, period="30d", interval="15m")
            if df is not None:
                # Veriyi zaman indeksine göre hazırla, timezone bilgisini kaldır (yfinance tz-aware gelir)
                if df.index.tz is not None:
                    df.index = df.index.tz_localize(None)
                veri_onbellek[hisse] = df
            else:
                hata_logla(f"{hisse} verisi çekilemediği için değerlendirme atlandı.", None)
                continue
                
        df = veri_onbellek[hisse]
        if df is None or df.empty:
            continue
            
        # Sinyal saatinden SONRAKİ fiyat hareketleri
        # Piyasalar açılış kapanışlarda saniyelik farklar yapabilir, doğrudan > kullanıyoruz
        gelecek_mumlar = df[df.index > sinyal_zamani]
        
        hedef_tuttu = None
        kapama_fiyat = None
        
        for index, row in gelecek_mumlar.iterrows():
            high = row['high']
            low = row['low']
            
            # 1. Kâr hedefine değmiş mi? (Önce kârı test ediyoruz iyimser senaryo)
            if high >= hedef_fiyat:
                hedef_tuttu = True
                kapama_fiyat = hedef_fiyat # veya gerçekleştiği anki high vs, teorik olarak hedeftir
                break
                
            # 2. Stop-Loss seviyesini aşağı kırmış mı?
            elif low <= stop_loss:
                hedef_tuttu = False
                kapama_fiyat = stop_loss
                break
                
        # Eğer hedefe veya stopa değdiyse DB güncelle
        if hedef_tuttu is not None:
            sinyal_sonuc_guncelle(sinyal_id, hedef_tuttu, kapama_fiyat)
            durum = "✅ BAŞARILI (Hedefe ulaştı)" if hedef_tuttu else "❌ BAŞARISIZ (Stop oldu)"
            bilgi_logla(f"Sinyal ID #{sinyal_id} [{hisse}] sonuçlandı: {durum} - Kapanış: {kapama_fiyat}")
            
    bilgi_logla("✅ Açık sinyallerin değerlendirmesi tamamlandı.")

def _baslik_yazdır(mesaj: str):
    """Konsola düzgün bir formatta başlık yazar."""
    try:
        from colorama import Fore, Style
        print(f"\n{Fore.GREEN}{Style.BRIGHT}{'='*60}")
        print(f"  {mesaj}")
        print(f"{'='*60}{Style.RESET_ALL}\n")
    except ImportError:
        print(f"\n{'='*60}")
        print(f"  {mesaj}")
        print(f"{'='*60}\n")
        
if __name__ == "__main__":
    gecmis_sinyalleri_degerlendir()
