# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — Bildirim Modülü
Terminal (colorama) ve Telegram bildirimleri.
"""

import asyncio
from datetime import datetime
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, KADEMELI_KAR_ALMA, STOP_LOSS
from logger import hata_logla, bilgi_logla

KAR_HEDEFI = KADEMELI_KAR_ALMA[-1] if isinstance(KADEMELI_KAR_ALMA, list) else 0.04

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    COLORAMA_OK = True
except ImportError:
    COLORAMA_OK = False


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

def _rr_orani(hedef: float, stop: float, fiyat: float) -> str:
    """Risk/Reward oranını hesaplar."""
    try:
        kar = abs(hedef - fiyat)
        zarar = abs(fiyat - stop)
        if zarar == 0:
            return "∞"
        return f"{kar / zarar:.2f}"
    except Exception:
        return "N/A"


def _sinyal_emoji(karar: str) -> str:
    """Karara göre emoji döner."""
    if karar in ("AL", "GÜÇLÜ_AL"):
        return "🚀"
    elif karar in ("SAT", "GÜÇLÜ_SAT"):
        return "🔴"
    else:
        return "⏸️"


def _sinyal_text(karar: str) -> str:
    """Karara göre sinyal metni döner."""
    if karar == "GÜÇLÜ_AL":
        return "GÜÇLÜ AL SİNYALİ"
    elif karar == "AL":
        return "AL SİNYALİ"
    elif karar == "GÜÇLÜ_SAT":
        return "GÜÇLÜ SAT SİNYALİ"
    elif karar == "SAT":
        return "SAT SİNYALİ"
    else:
        return "NÖTR"


# ============================================================
# TERMİNAL BİLDİRİMİ
# ============================================================

def terminal_bildirim(sinyal: dict, ai_sonuc: dict = None):
    """
    Renkli terminal çıktısı oluşturur.

    Args:
        sinyal: sinyal_uret() fonksiyonundan dönen dict
        ai_sonuc: claude_analiz() fonksiyonundan dönen dict (opsiyonel)
    """
    try:
        karar = sinyal.get("karar", "NÖTR")
        hisse = sinyal.get("hisse", "???").replace(".IS", "")
        skor = sinyal.get("skor", 0)
        fiyat = sinyal.get("son_fiyat", 0)
        hedef = sinyal.get("hedef_fiyat", 0)
        stop = sinyal.get("stop_loss", 0)
        rsi = sinyal.get("rsi", 0)
        hacim_orani = sinyal.get("hacim_orani", 0)
        zaman = sinyal.get("zaman", datetime.now())

        if isinstance(zaman, datetime):
            zaman_str = zaman.strftime("%H:%M")
        else:
            zaman_str = str(zaman)

        rr = _rr_orani(hedef, stop, fiyat)
        emoji = _sinyal_emoji(karar)
        baslik = _sinyal_text(karar)

        # Renk seçimi
        if COLORAMA_OK:
            if karar in ("AL", "GÜÇLÜ_AL"):
                renk = Fore.GREEN
            elif karar in ("SAT", "GÜÇLÜ_SAT"):
                renk = Fore.RED
            else:
                renk = Fore.YELLOW
            reset = Style.RESET_ALL
            bold = Style.BRIGHT
        else:
            renk = ""
            reset = ""
            bold = ""

        # AI bilgisi
        ai_karar_str = ""
        ai_gerekce_str = ""
        if ai_sonuc and isinstance(ai_sonuc, dict):
            ai_k = ai_sonuc.get("karar", "?")
            ai_g = ai_sonuc.get("guven", "?")
            ai_gerekce = ai_sonuc.get("gerekce", "")
            ai_karar_str = f"{ai_k} (Güven: {ai_g}/10)"
            ai_gerekce_str = ai_gerekce

        kar_yuzde = f"+{KAR_HEDEFI*100:.1f}%"
        stop_yuzde = f"-{STOP_LOSS*100:.1f}%"

        cikti = f"""
{renk}{bold}═══════════════════════════════════════
{emoji} {baslik} — {hisse}
═══════════════════════════════════════{reset}
{renk}💰 Fiyat    : {fiyat:.2f} TL
🎯 Hedef    : {hedef:.2f} TL ({kar_yuzde})
🛑 Stop     : {stop:.2f} TL ({stop_yuzde})
⚖️  R/R      : {rr}
📊 Skor     : {skor}/100
📈 RSI      : {rsi}
📦 Hacim    : {hacim_orani}x"""

        if ai_karar_str:
            cikti += f"""
🤖 AI Karar : {ai_karar_str}
💡 Gerekçe  : {ai_gerekce_str}"""

        cikti += f"""
⏰ Zaman    : {zaman_str}
{bold}═══════════════════════════════════════{reset}"""

        print(cikti)

    except Exception as e:
        hata_logla(f"Terminal bildirim hatası: {e}", e)
        # Fallback basit print
        print(f"[{sinyal.get('karar', '?')}] {sinyal.get('hisse', '?')} — "
              f"Fiyat: {sinyal.get('son_fiyat', '?')} — Skor: {sinyal.get('skor', '?')}")


# ============================================================
# TELEGRAM BİLDİRİMİ
# ============================================================

async def _telegram_gonder(mesaj: str):
    """Telegram'a mesaj gönderir (async)."""
    try:
        from telegram import Bot

        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            return

        bot = Bot(token=TELEGRAM_TOKEN)
        await bot.send_message(
            chat_id=TELEGRAM_CHAT_ID,
            text=mesaj,
            parse_mode="HTML"
        )
        bilgi_logla("Telegram bildirimi gönderildi.")

    except ImportError:
        bilgi_logla("[UYARI] python-telegram-bot kütüphanesi bulunamadı")
    except Exception as e:
        hata_logla(f"Telegram gönderim hatası: {e}", e)

def telegram_mesaj_gonder(mesaj: str):
    """
    Genel amaçlı Telegram metin mesajı gönderir (Senkron çağrılabilir).
    """
    try:
        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            return
            
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(_telegram_gonder(mesaj))
        else:
            loop.run_until_complete(_telegram_gonder(mesaj))
    except RuntimeError:
        asyncio.run(_telegram_gonder(mesaj))
    except Exception as e:
        hata_logla(f"Telegram mesaj gönderim hatası: {e}", e)



def telegram_bildirim(sinyal: dict, ai_sonuc: dict = None):
    """
    Telegram'a sinyal bildirimi gönderir.
    Sadece AL ve GÜÇLÜ_AL sinyallerinde gönderir.

    Args:
        sinyal: sinyal_uret() fonksiyonundan dönen dict
        ai_sonuc: claude_analiz() fonksiyonundan dönen dict (opsiyonel)
    """
    try:
        karar = sinyal.get("karar", "NÖTR")

        # Sadece AL sinyallerinde gönder
        ai_karar = ""
        if ai_sonuc and isinstance(ai_sonuc, dict):
            ai_karar = ai_sonuc.get("karar", "")

        al_sinyalleri = ("AL", "GÜÇLÜ_AL")
        if karar not in al_sinyalleri and ai_karar not in al_sinyalleri:
            return

        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            bilgi_logla("[BİLGİ] Telegram token/chat_id boş, bildirim atlanıyor.")
            return

        hisse = sinyal.get("hisse", "???").replace(".IS", "")
        skor = sinyal.get("skor", 0)
        fiyat = sinyal.get("son_fiyat", 0)
        hedef = sinyal.get("hedef_fiyat", 0)
        stop = sinyal.get("stop_loss", 0)
        rsi = sinyal.get("rsi", 0)
        hacim_orani = sinyal.get("hacim_orani", 0)
        zaman = sinyal.get("zaman", datetime.now())

        if isinstance(zaman, datetime):
            zaman_str = zaman.strftime("%H:%M")
        else:
            zaman_str = str(zaman)

        rr = _rr_orani(hedef, stop, fiyat)
        emoji = _sinyal_emoji(karar)
        baslik = _sinyal_text(karar)

        mesaj = (
            f"<b>═══════════════════════════</b>\n"
            f"{emoji} <b>{baslik} — {hisse}</b>\n"
            f"<b>═══════════════════════════</b>\n\n"
            f"💰 Fiyat    : <b>{fiyat:.2f} TL</b>\n"
            f"🎯 Hedef    : {hedef:.2f} TL (+{KAR_HEDEFI*100:.1f}%)\n"
            f"🛑 Stop     : {stop:.2f} TL (-{STOP_LOSS*100:.1f}%)\n"
            f"⚖️  R/R      : {rr}\n"
            f"📊 Skor     : {skor}/100\n"
            f"📈 RSI      : {rsi}\n"
            f"📦 Hacim    : {hacim_orani}x\n"
        )

        if ai_sonuc and isinstance(ai_sonuc, dict):
            ai_k = ai_sonuc.get("karar", "?")
            ai_g = ai_sonuc.get("guven", "?")
            ai_gerekce = ai_sonuc.get("gerekce", "")
            ai_tavsiye = ai_sonuc.get("tavsiye", "")
            ai_risk = ai_sonuc.get("risk", "?")

            mesaj += (
                f"\n🤖 AI Karar : <b>{ai_k}</b> (Güven: {ai_g}/10)\n"
                f"💡 Gerekçe  : {ai_gerekce}\n"
                f"⚠️  Risk     : {ai_risk}\n"
                f"📝 Tavsiye  : {ai_tavsiye}\n"
            )

        mesaj += f"\n⏰ Zaman    : {zaman_str}"

        # Async çalıştır
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(_telegram_gonder(mesaj))
            else:
                loop.run_until_complete(_telegram_gonder(mesaj))
        except RuntimeError:
            asyncio.run(_telegram_gonder(mesaj))

    except Exception as e:
        hata_logla(f"Telegram bildirim hatası: {e}", e)
        # Sessizce geç, sistemi durdurma
