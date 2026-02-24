from __future__ import annotations
# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — TCMB EVDS Veri Modülü
Türkiye Cumhuriyeti Merkez Bankası API'sinden makroekonomik veriler çeker.

tcmb kütüphanesi kullanır (pip install tcmb).

Çekilen veriler:
    - Döviz kurları (USD/TRY, EUR/TRY, GBP/TRY)
    - Politika faiz oranı & TCMB fonlama maliyeti
    - TÜFE ve ÜFE yıllık enflasyon
"""

from datetime import datetime
from logger import hata_logla, bilgi_logla

try:
    from colorama import Fore, Style
    COLORAMA_OK = True
except ImportError:
    COLORAMA_OK = False

try:
    import tcmb
    TCMB_OK = True
except ImportError:
    TCMB_OK = False


# ============================================================
# TCMB CLIENT
# ============================================================

def _get_client():
    """TCMB API client döner."""
    from config import TCMB_API_KEY

    if not TCMB_OK:
        hata_logla("[TCMB] tcmb kütüphanesi yüklü değil. pip install tcmb")
        return None

    if not TCMB_API_KEY or TCMB_API_KEY.strip() == "":
        bilgi_logla("[TCMB] API anahtarı tanımlı değil.")
        return None

    return tcmb.Client(api_key=TCMB_API_KEY)


def _son_deger(client, seri_kodu: str) -> float | None:
    """Bir seri kodunun son değerini çeker."""
    try:
        df = client.read(seri_kodu)
        if df is not None and not df.empty:
            val = df.iloc[-1, 0]
            return float(val)
    except (IndexError, KeyError):
        bilgi_logla(f"[TCMB] {seri_kodu} serisi bulunamadı veya boş.")
    except Exception as e:
        hata_logla(f"[TCMB] {seri_kodu} çekilemedi: {e}", e)
    return None


def _son_deger_ve_tarih(client, seri_kodu: str) -> tuple:
    """Bir seri kodunun son değerini ve tarihini çeker."""
    try:
        df = client.read(seri_kodu)
        if df is not None and not df.empty:
            val = float(df.iloc[-1, 0])
            tarih = str(df.index[-1])[:10]
            return val, tarih
    except (IndexError, KeyError):
        bilgi_logla(f"[TCMB] {seri_kodu} serisi bulunamadı veya boş.")
    except Exception as e:
        hata_logla(f"[TCMB] {seri_kodu} çekilemedi: {e}", e)
    return None, ""


# ============================================================
# DÖVİZ KURLARI
# ============================================================

def doviz_kurlari_cek() -> dict:
    """
    TCMB'den güncel döviz kurlarını çeker.

    Returns:
        Dict: {
            "USD": {"alis": float, "satis": float},
            "EUR": {"alis": float, "satis": float},
            "GBP": {"alis": float, "satis": float},
            "tarih": str
        }
    """
    from config import TCMB_SERI_KODLARI

    sonuc = {
        "USD": {"alis": None, "satis": None},
        "EUR": {"alis": None, "satis": None},
        "GBP": {"alis": None, "satis": None},
        "tarih": "",
    }

    client = _get_client()
    if client is None:
        return sonuc

    try:
        bilgi_logla("[TCMB] Döviz kurları çekiliyor...")

        # USD
        usd_a, tarih = _son_deger_ve_tarih(client, TCMB_SERI_KODLARI["USD_ALIS"])
        sonuc["USD"]["alis"] = usd_a
        sonuc["USD"]["satis"] = _son_deger(client, TCMB_SERI_KODLARI["USD_SATIS"])
        sonuc["tarih"] = tarih

        # EUR
        sonuc["EUR"]["alis"] = _son_deger(client, TCMB_SERI_KODLARI["EUR_ALIS"])
        sonuc["EUR"]["satis"] = _son_deger(client, TCMB_SERI_KODLARI["EUR_SATIS"])

        # GBP
        sonuc["GBP"]["alis"] = _son_deger(client, TCMB_SERI_KODLARI["GBP_ALIS"])
        sonuc["GBP"]["satis"] = _son_deger(client, TCMB_SERI_KODLARI["GBP_SATIS"])

        bilgi_logla("[TCMB] Döviz kurları başarıyla çekildi.")

    except Exception as e:
        hata_logla(f"[TCMB] Döviz kuru çekme hatası: {e}", e)

    return sonuc


# ============================================================
# FAİZ ORANLARI
# ============================================================

def faiz_bilgisi_cek() -> dict:
    """
    TCMB'den faiz oranlarını çeker.

    Returns:
        Dict: {"politika_faizi": float|None, "fonlama_maliyeti": float|None, "tarih": str}
    """
    from config import TCMB_SERI_KODLARI

    sonuc = {
        "politika_faizi": None,
        "fonlama_maliyeti": None,
        "tarih": "",
    }

    client = _get_client()
    if client is None:
        return sonuc

    try:
        bilgi_logla("[TCMB] Faiz oranları çekiliyor...")

        pf, tarih = _son_deger_ve_tarih(client, TCMB_SERI_KODLARI["POLITIKA_FAIZI"])
        sonuc["politika_faizi"] = pf
        sonuc["tarih"] = tarih

        sonuc["fonlama_maliyeti"] = _son_deger(client, TCMB_SERI_KODLARI["FONLAMA_MALIYETI"])

        bilgi_logla("[TCMB] Faiz oranları başarıyla çekildi.")

    except Exception as e:
        hata_logla(f"[TCMB] Faiz çekme hatası: {e}", e)

    return sonuc


# ============================================================
# ENFLASYON VERİLERİ
# ============================================================

def enflasyon_cek() -> dict:
    """
    TCMB'den TÜFE ve ÜFE verilerini çeker.

    Returns:
        Dict: {"tufe_yillik": float|None, "ufe_yillik": float|None, "tarih": str}
    """
    from config import TCMB_SERI_KODLARI

    sonuc = {
        "tufe_yillik": None,
        "ufe_yillik": None,
        "tarih": "",
    }

    client = _get_client()
    if client is None:
        return sonuc

    try:
        bilgi_logla("[TCMB] Enflasyon verileri çekiliyor...")

        tufe, tarih = _son_deger_ve_tarih(client, TCMB_SERI_KODLARI["TUFE_YILLIK"])
        sonuc["tufe_yillik"] = tufe
        sonuc["tarih"] = tarih

        sonuc["ufe_yillik"] = _son_deger(client, TCMB_SERI_KODLARI["UFE_YILLIK"])

        bilgi_logla("[TCMB] Enflasyon verileri başarıyla çekildi.")

    except Exception as e:
        hata_logla(f"[TCMB] Enflasyon çekme hatası: {e}", e)

    return sonuc


# ============================================================
# MAKRO ÖZET — TÜM VERİLER
# ============================================================

def tcmb_makro_ozet() -> dict:
    """
    Tüm TCMB makroekonomik verileri tek bir dict olarak döner.

    Returns:
        Dict: {"doviz": {...}, "faiz": {...}, "enflasyon": {...}, "guncelleme": str}
    """
    doviz = doviz_kurlari_cek()
    faiz = faiz_bilgisi_cek()
    enflasyon = enflasyon_cek()

    return {
        "doviz": doviz,
        "faiz": faiz,
        "enflasyon": enflasyon,
        "guncelleme": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


# ============================================================
# TERMİNAL ÇIKTISI
# ============================================================

def _renkli(mesaj: str, renk: str = "") -> str:
    """Renkli metin döner."""
    if not COLORAMA_OK:
        return mesaj
    renkler = {
        "yesil": Fore.GREEN,
        "kirmizi": Fore.RED,
        "sari": Fore.YELLOW,
        "mavi": Fore.CYAN,
        "beyaz": Fore.WHITE,
    }
    r = renkler.get(renk, "")
    return f"{r}{mesaj}{Style.RESET_ALL}"


def _format_kur(deger) -> str:
    """Kur değerini formatlı string'e çevirir."""
    if deger is None:
        return "  —  "
    return f"{deger:>8.4f}"


def tcmb_veri_goster():
    """TCMB makroekonomik verilerini terminalde gösterir."""
    print(f"\n{'═'*55}")
    print(_renkli("  🏦 TCMB MERKEZ BANKASI — MAKRO VERİLER", "mavi"))
    print(f"{'═'*55}")

    # ——— DÖVİZ KURLARI ———
    print(_renkli("\n  💱 DÖVİZ KURLARI (TCMB Günlük)", "sari"))
    print(f"  {'─'*45}")

    doviz = doviz_kurlari_cek()

    print(f"  {'Para':<8} {'Alış':>10} {'Satış':>10}")
    print(f"  {'─'*30}")

    semboller = {"USD": "🇺🇸", "EUR": "🇪🇺", "GBP": "🇬🇧"}
    for para in ["USD", "EUR", "GBP"]:
        alis = _format_kur(doviz[para]["alis"])
        satis = _format_kur(doviz[para]["satis"])
        print(f"  {semboller.get(para, '')} {para:<5} {alis:>10} {satis:>10}")

    if doviz["tarih"]:
        print(f"\n  📅 Tarih: {doviz['tarih']}")

    # ——— FAİZ ORANLARI ———
    print(_renkli("\n  📊 FAİZ ORANLARI", "sari"))
    print(f"  {'─'*45}")

    faiz = faiz_bilgisi_cek()

    pf = faiz["politika_faizi"]
    fm = faiz["fonlama_maliyeti"]

    print(f"  🏛️  Politika Faizi     : {f'%{pf:.2f}' if pf else '—'}")
    print(f"  💰 Fonlama Maliyeti   : {f'%{fm:.2f}' if fm else '—'}")

    if faiz["tarih"]:
        print(f"  📅 Tarih: {faiz['tarih']}")

    # ——— ENFLASYON ———
    print(_renkli("\n  📈 ENFLASYON (Yıllık Değişim)", "sari"))
    print(f"  {'─'*45}")

    enf = enflasyon_cek()

    tufe = enf["tufe_yillik"]
    ufe = enf["ufe_yillik"]

    tufe_renk = "kirmizi" if tufe and tufe > 30 else ("sari" if tufe and tufe > 15 else "yesil")
    ufe_renk = "kirmizi" if ufe and ufe > 30 else ("sari" if ufe and ufe > 15 else "yesil")

    tufe_str = f"%{tufe:.2f}" if tufe else "—"
    ufe_str = f"%{ufe:.2f}" if ufe else "—"

    print(f"  🛒 TÜFE (Tüketici)    : {_renkli(tufe_str, tufe_renk)}")
    print(f"  🏭 ÜFE  (Üretici)     : {_renkli(ufe_str, ufe_renk)}")

    if enf["tarih"]:
        print(f"  📅 Tarih: {enf['tarih']}")

    print(f"\n{'═'*55}")
    print(f"  🔄 Güncelleme: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'═'*55}\n")


# ============================================================
# VERİTABANINA KAYDET
# ============================================================

def tcmb_verileri_kaydet():
    """Güncel TCMB verilerini veritabanına kaydeder."""
    try:
        from veritabani import tcmb_veri_kaydet

        ozet = tcmb_makro_ozet()

        kayit = {
            "tarih": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "usd_alis": ozet["doviz"]["USD"]["alis"],
            "usd_satis": ozet["doviz"]["USD"]["satis"],
            "eur_alis": ozet["doviz"]["EUR"]["alis"],
            "eur_satis": ozet["doviz"]["EUR"]["satis"],
            "gbp_alis": ozet["doviz"]["GBP"]["alis"],
            "gbp_satis": ozet["doviz"]["GBP"]["satis"],
            "politika_faizi": ozet["faiz"]["politika_faizi"],
            "fonlama_maliyeti": ozet["faiz"]["fonlama_maliyeti"],
            "tufe_yillik": ozet["enflasyon"]["tufe_yillik"],
            "ufe_yillik": ozet["enflasyon"]["ufe_yillik"],
        }

        tcmb_veri_kaydet(kayit)
        bilgi_logla("[TCMB] Veriler veritabanına kaydedildi.")

    except Exception as e:
        hata_logla(f"[TCMB] Veritabanı kayıt hatası: {e}", e)
