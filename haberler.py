from __future__ import annotations
# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Haber Modülü
NewsAPI.org üzerinden Türkiye finans haberlerini çeker.

Özellikler:
    - Türkiye iş/finans gündem haberleri
    - Borsa, BIST, döviz, faiz anahtar kelime arama
    - Hisse bazlı haber arama
    - Renkli terminal çıktısı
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
# NEWSAPI TEMEL FONKSİYON
# ============================================================

def _news_istek(endpoint: str, params: dict) -> dict | None:
    """
    NewsAPI'ye istek gönderir.

    Args:
        endpoint: "top-headlines" veya "everything"
        params: Sorgu parametreleri

    Returns:
        JSON dict veya hata durumunda None
    """
    from config import NEWS_API_KEY, NEWS_API_URL

    if not NEWS_API_KEY or NEWS_API_KEY.strip() == "":
        bilgi_logla("[HABER] NewsAPI anahtarı tanımlı değil.")
        return None

    params["apiKey"] = NEWS_API_KEY
    url = f"{NEWS_API_URL}{endpoint}"

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "ok":
            hata_logla(f"[HABER] API hatası: {data.get('message', 'bilinmeyen')}")
            return None

        bilgi_logla(f"[HABER] {data.get('totalResults', 0)} haber bulundu.")
        return data

    except requests.exceptions.Timeout:
        hata_logla("[HABER] API zaman aşımı (10 sn)")
    except requests.exceptions.HTTPError as e:
        hata_logla(f"[HABER] HTTP hatası: {e}", e)
    except Exception as e:
        hata_logla(f"[HABER] Beklenmeyen hata: {e}", e)
    return None


# ============================================================
# HABER ÇEKME FONKSİYONLARI
# ============================================================

def turkiye_finans_haberleri(limit: int = 10) -> list:
    """
    Türkiye iş/finans gündem haberlerini çeker.

    Args:
        limit: Maksimum haber sayısı

    Returns:
        List of dict: [{"baslik", "kaynak", "tarih", "ozet", "url"}, ...]
    """
    params = {
        "q": "Türkiye AND (ekonomi OR finans OR piyasa OR döviz OR faiz)",
        "language": "tr",
        "sortBy": "publishedAt",
        "pageSize": min(limit, 100),
    }

    data = _news_istek("everything", params)
    return _haberleri_isle(data)


def borsa_haberleri(limit: int = 10) -> list:
    """
    Borsa ve finans anahtar kelimelerle haber arar.

    Args:
        limit: Maksimum haber sayısı

    Returns:
        List of dict
    """
    from config import NEWS_ANAHTAR_KELIMELER

    # Anahtar kelimeleri OR ile birleştir
    query = " OR ".join(NEWS_ANAHTAR_KELIMELER)

    params = {
        "q": query,
        "language": "tr",
        "sortBy": "publishedAt",
        "pageSize": min(limit, 100),
    }

    data = _news_istek("everything", params)
    return _haberleri_isle(data)


def hisse_haberleri(hisse: str, limit: int = 10) -> list:
    """
    Belirli bir hisse ile ilgili haberleri arar.

    Args:
        hisse: Hisse kodu (ör: "THYAO", "GARAN")
        limit: Maksimum haber sayısı

    Returns:
        List of dict
    """
    # .IS uzantısını kaldır
    hisse_temiz = hisse.replace(".IS", "").upper()

    # Bilinen şirket isimleri
    sirket_isimleri = {
        "THYAO": "Türk Hava Yolları",
        "GARAN": "Garanti Bankası",
        "ASELS": "Aselsan",
        "EREGL": "Ereğli Demir",
        "KCHOL": "Koç Holding",
        "SAHOL": "Sabancı Holding",
        "SISE": "Şişecam",
        "BIMAS": "BİM Mağazalar",
        "AKBNK": "Akbank",
        "TCELL": "Turkcell",
        "TUPRS": "Tüpraş",
        "FROTO": "Ford Otosan",
        "TOASO": "Tofaş",
        "PGSUS": "Pegasus",
        "YKBNK": "Yapı Kredi",
        "HALKB": "Halkbank",
        "ARCLK": "Arçelik",
        "VESTL": "Vestel",
        "MGROS": "Migros",
    }

    # Hisse kodu + şirket ismi ile ara
    sirket = sirket_isimleri.get(hisse_temiz, "")
    query = f'"{hisse_temiz}"'
    if sirket:
        query = f'"{hisse_temiz}" OR "{sirket}"'

    params = {
        "q": query,
        "language": "tr",
        "sortBy": "relevancy",
        "pageSize": min(limit, 100),
    }

    data = _news_istek("everything", params)
    return _haberleri_isle(data)


# ============================================================
# YARDIMCI
# ============================================================

def _haberleri_isle(data: dict | None) -> list:
    """API yanıtından haber listesi oluşturur."""
    if data is None or "articles" not in data:
        return []

    haberler = []
    for article in data["articles"]:
        tarih_str = article.get("publishedAt", "")
        try:
            tarih = datetime.strptime(tarih_str[:19], "%Y-%m-%dT%H:%M:%S")
            tarih_fmt = tarih.strftime("%d.%m.%Y %H:%M")
        except (ValueError, TypeError):
            tarih_fmt = tarih_str[:16] if tarih_str else "?"

        haberler.append({
            "baslik": article.get("title", "Başlıksız"),
            "kaynak": article.get("source", {}).get("name", "?"),
            "tarih": tarih_fmt,
            "ozet": article.get("description", "") or "",
            "url": article.get("url", ""),
        })

    return haberler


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
        "magenta": Fore.MAGENTA,
    }
    r = renkler.get(renk, "")
    return f"{r}{mesaj}{Style.RESET_ALL}"


# ============================================================
# TERMİNAL ÇIKTISI
# ============================================================

def haberleri_goster(haberler: list, baslik: str = "HABERLER"):
    """Haber listesini terminalde formatlı gösterir."""
    print(f"\n{'═'*60}")
    print(_renkli(f"  📰 {baslik}", "mavi"))
    print(f"{'═'*60}")

    if not haberler:
        print(_renkli("  Haber bulunamadı.", "sari"))
        print(f"{'═'*60}\n")
        return

    for i, h in enumerate(haberler, 1):
        print(f"\n  {_renkli(f'[{i}]', 'mavi')} {_renkli(h['baslik'], 'beyaz')}")
        print(f"      📌 {_renkli(h['kaynak'], 'magenta')}  •  🕐 {h['tarih']}")

        if h["ozet"]:
            # Özeti 80 karaktere kısalt
            ozet = h["ozet"][:120] + "..." if len(h["ozet"]) > 120 else h["ozet"]
            print(f"      {ozet}")

        if h["url"]:
            print(f"      🔗 {_renkli(h['url'], 'mavi')}")

    print(f"\n{'═'*60}")
    print(f"  📊 Toplam: {len(haberler)} haber | 🔄 {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'═'*60}\n")


def finans_gundem():
    """Türkiye finans gündemini terminalde gösterir."""
    haberler = turkiye_finans_haberleri(10)
    haberleri_goster(haberler, "TÜRKİYE FİNANS GÜNDEMİ")


def borsa_gundem():
    """Borsa haberlerini terminalde gösterir."""
    haberler = borsa_haberleri(10)
    haberleri_goster(haberler, "BORSA & FİNANS HABERLERİ")


def hisse_haber_ara(hisse: str):
    """Belirli bir hisseyle ilgili haberleri gösterir."""
    hisse_temiz = hisse.replace(".IS", "").upper()
    haberler = hisse_haberleri(hisse, 10)
    haberleri_goster(haberler, f"{hisse_temiz} HABERLERİ")


def hisse_haber_metni_getir(hisse: str, limit: int = 3) -> str:
    """
    Belirli bir hisseye ait güncel haberlerin başlık ve özetlerini birleştirerek
    AI prompt'una eklenebilecek temiz bir metin haline getirir.
    """
    haberler = hisse_haberleri(hisse, limit)
    if not haberler:
        return "Son günlerde bu hisseyle ilgili önemli bir haber bulunamadı."
        
    metin = ""
    for idx, h in enumerate(haberler, 1):
        metin += f"[{idx}] {h['tarih']} - {h['kaynak']}\n"
        metin += f"Başlık: {h['baslik']}\n"
        if h["ozet"]:
            metin += f"Özet: {h['ozet']}\n"
        metin += "\n"
        
    return metin.strip()


# ============================================================
# RSS FEED FONKSİYONLARI (Sıfır Maliyet)
# ============================================================

try:
    import feedparser
    FEEDPARSER_OK = True
except ImportError:
    FEEDPARSER_OK = False


def _rss_tarih_isle(entry) -> str:
    """RSS entry'den tarihi formatlı string olarak döner."""
    published = entry.get("published_parsed") or entry.get("updated_parsed")
    if published:
        try:
            from time import mktime
            dt = datetime.fromtimestamp(mktime(published))
            return dt.strftime("%d.%m.%Y %H:%M")
        except Exception:
            pass

    # Fallback: raw string
    raw = entry.get("published", entry.get("updated", ""))
    return raw[:16] if raw else "?"


def rss_tek_kaynak_cek(kaynak_adi: str, rss_url: str, limit: int = 15) -> list:
    """
    Tek bir RSS kaynağından haberleri çeker.

    Args:
        kaynak_adi: Kaynak adı (ör: "BloombergHT")
        rss_url: RSS feed URL'si
        limit: Maksimum haber sayısı

    Returns:
        List of dict: [{"baslik", "kaynak", "tarih", "ozet", "url"}, ...]
    """
    if not FEEDPARSER_OK:
        hata_logla("[RSS] feedparser kütüphanesi yüklü değil. pip install feedparser")
        return []

    try:
        bilgi_logla(f"[RSS] {kaynak_adi} çekiliyor...")
        feed = feedparser.parse(rss_url)

        if feed.bozo and not feed.entries:
            hata_logla(f"[RSS] {kaynak_adi} parse hatası: {feed.bozo_exception}")
            return []

        haberler = []
        for entry in feed.entries[:limit]:
            ozet = entry.get("summary", entry.get("description", "")) or ""
            # HTML tag'lerini temizle
            import re
            ozet = re.sub(r"<[^>]+>", "", ozet).strip()

            haberler.append({
                "baslik": entry.get("title", "Başlıksız"),
                "kaynak": kaynak_adi,
                "tarih": _rss_tarih_isle(entry),
                "ozet": ozet[:200] if ozet else "",
                "url": entry.get("link", ""),
            })

        bilgi_logla(f"[RSS] {kaynak_adi}: {len(haberler)} haber alındı.")
        return haberler

    except Exception as e:
        hata_logla(f"[RSS] {kaynak_adi} çekme hatası: {e}", e)
        return []


def rss_tum_kaynaklar(limit_per_source: int = 5) -> list:
    """
    Tüm RSS kaynaklarından haberleri çeker ve tarih sırasına dizer.

    Args:
        limit_per_source: Her kaynaktan max haber sayısı

    Returns:
        List of dict — tüm kaynakların haberleri birleşik
    """
    from config import RSS_KAYNAKLAR

    tum_haberler = []
    for kaynak, url in RSS_KAYNAKLAR.items():
        haberler = rss_tek_kaynak_cek(kaynak, url, limit_per_source)
        tum_haberler.extend(haberler)

    # Tarih sırasına göre sırala (en yeni önce)
    tum_haberler.sort(key=lambda x: x["tarih"], reverse=True)

    return tum_haberler


def rss_filtrele(anahtar_kelime: str, limit: int = 20) -> list:
    """
    Tüm RSS kaynaklarından anahtar kelimeye göre filtrelenmiş haberleri döner.

    Args:
        anahtar_kelime: Aranacak kelime
        limit: Maksimum sonuç sayısı

    Returns:
        Filtrelenmiş haber listesi
    """
    tum = rss_tum_kaynaklar(limit_per_source=20)
    kelime = anahtar_kelime.lower()

    filtreli = [
        h for h in tum
        if kelime in h["baslik"].lower() or kelime in h["ozet"].lower()
    ]

    return filtreli[:limit]


# ============================================================
# RSS TERMİNAL ÇIKTISI
# ============================================================

def rss_gundem():
    """Tüm RSS kaynaklarından haberleri terminalde gösterir."""
    haberler = rss_tum_kaynaklar(limit_per_source=5)
    haberleri_goster(haberler, "RSS FİNANS GÜNDEMİ (Sıfır Maliyet)")


def rss_kaynak_goster(kaynak_adi: str):
    """Belirli bir RSS kaynağının haberlerini gösterir."""
    from config import RSS_KAYNAKLAR

    if kaynak_adi not in RSS_KAYNAKLAR:
        print(f"❌ Bilinmeyen kaynak: {kaynak_adi}")
        return

    haberler = rss_tek_kaynak_cek(kaynak_adi, RSS_KAYNAKLAR[kaynak_adi], 15)
    haberleri_goster(haberler, f"{kaynak_adi} HABERLERİ")


def rss_arama_goster(kelime: str):
    """RSS'lerde anahtar kelime araması sonuçlarını gösterir."""
    haberler = rss_filtrele(kelime)
    haberleri_goster(haberler, f"RSS ARAMA: '{kelime}'")

