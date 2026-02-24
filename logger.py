# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Loglama Modülü
Tarama sonuçlarını CSV'ye, hataları log dosyasına yazar.
"""

import os
import csv
import logging
import traceback
from datetime import datetime


# ============================================================
# LOG KLASÖRLERİNİ OLUŞTUR
# ============================================================
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)


def _bugun() -> str:
    """Bugünün tarihini YYYY-MM-DD formatında döner."""
    return datetime.now().strftime("%Y-%m-%d")


# ============================================================
# HATA LOGGER (Python logging)
# ============================================================
def _hata_logger_al() -> logging.Logger:
    """Her gün için ayrı dosyaya yazan hata logger'ı döner."""
    logger = logging.getLogger("bist_hata")
    if not logger.handlers:
        logger.setLevel(logging.ERROR)
        dosya = os.path.join(LOG_DIR, f"hata_{_bugun()}.log")
        handler = logging.FileHandler(dosya, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        )
        logger.addHandler(handler)
    return logger


def hata_logla(mesaj: str, exc: Exception = None):
    """Hata mesajını log dosyasına yazar."""
    try:
        logger = _hata_logger_al()
        if exc:
            tb = traceback.format_exception(type(exc), exc, exc.__traceback__)
            mesaj = f"{mesaj}\n{''.join(tb)}"
        logger.error(mesaj)
    except Exception:
        # Loglama bile patlarsa sessizce geç
        pass


# ============================================================
# TARAMA SONUÇLARI CSV
# ============================================================
TARAMA_SUTUNLAR = [
    "zaman", "hisse", "skor", "karar", "fiyat",
    "hedef", "stop", "ai_karar", "ai_guven"
]


def tarama_logla(sinyal: dict, ai_sonuc: dict = None):
    """Bir tarama sonucunu günlük CSV dosyasına yazar."""
    try:
        dosya = os.path.join(LOG_DIR, f"tarama_{_bugun()}.csv")
        dosya_var = os.path.exists(dosya)

        with open(dosya, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=TARAMA_SUTUNLAR)

            if not dosya_var:
                writer.writeheader()

            ai_karar = ""
            ai_guven = ""
            if ai_sonuc and isinstance(ai_sonuc, dict):
                ai_karar = ai_sonuc.get("karar", "")
                ai_guven = ai_sonuc.get("guven", "")

            zaman = sinyal.get("zaman", datetime.now())
            if isinstance(zaman, datetime):
                zaman = zaman.strftime("%Y-%m-%d %H:%M:%S")

            writer.writerow({
                "zaman": zaman,
                "hisse": sinyal.get("hisse", ""),
                "skor": sinyal.get("skor", ""),
                "karar": sinyal.get("karar", ""),
                "fiyat": sinyal.get("son_fiyat", ""),
                "hedef": sinyal.get("hedef_fiyat", ""),
                "stop": sinyal.get("stop_loss", ""),
                "ai_karar": ai_karar,
                "ai_guven": ai_guven,
            })
    except Exception as e:
        hata_logla(f"Tarama loglama hatası: {e}", e)


def bilgi_logla(mesaj: str):
    """Bilgi mesajını terminale yazdırır ve ayrıca bilgi log dosyasına ekler."""
    try:
        dosya = os.path.join(LOG_DIR, f"bilgi_{_bugun()}.log")
        with open(dosya, "a", encoding="utf-8") as f:
            zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"{zaman} | {mesaj}\n")
    except Exception:
        pass
