# -*- coding: utf-8 -*-
"""
BİST Alım-Satım Sinyal Sistemi — AI Analiz Modülü
OpenRouter API ile Gemini modeli kullanarak sinyal doğrulama ve AI görüşü alma.
"""

import json
import re
from typing import Optional
import requests
from config import OPENROUTER_API_KEY, AI_MODEL
from logger import hata_logla, bilgi_logla

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _extract_json(text):
    """AI yanıtından JSON objesini güvenilir şekilde çıkarır."""
    text = text.strip()

    # 1) Markdown code block içinden çıkar: ```json ... ``` veya ``` ... ```
    code_block = re.search(r'```(?:json)?\s*\n?(.*?)\n?\s*```', text, re.DOTALL)
    if code_block:
        text = code_block.group(1).strip()

    # 2) İlk '{' ile son '}' arasını al
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]

    return json.loads(text)


def ai_analiz(sinyal_dict: dict) -> Optional[dict]:
    """
    OpenRouter API üzerinden Gemini modeline sinyal verilerini gönderir, AI kararı alır.

    Args:
        sinyal_dict: sinyal_uret() fonksiyonundan dönen dict

    Returns:
        AI kararı dict'i veya hata durumunda None
        {
            "karar": "GÜÇLÜ_AL / AL / NÖTR / SAT / GÜÇLÜ_SAT",
            "guven": 1-10,
            "gerekce": str,
            "risk": "DÜŞÜK / ORTA / YÜKSEK",
            "tavsiye": str
        }
    """
    # API key kontrolü
    if not OPENROUTER_API_KEY or OPENROUTER_API_KEY.strip() == "":
        bilgi_logla("[UYARI] OpenRouter API anahtarı tanımlı değil, AI analizi atlanıyor.")
        return None

    try:
        # Haberi çek
        from haberler import hisse_haber_metni_getir
        hisse_kodu = sinyal_dict.get('hisse', '')
        haber_metni = hisse_haber_metni_getir(hisse_kodu, limit=3)

        system_prompt = (
            "Sen BİST'te işlem yapan kurumsal bir portföy yöneticisi ve teknik analistsin. Sadece "
            "teknik verilere değil, şirketin güncel temel haberlerine ve piyasa duyarlılığına da (sentiment) bakarak "
            "nihai bir karar vereceksin. Eğer teknik çok iyi ama şirkette skandal veya majör bir risk haberi varsa işlemi reddet. "
            "Yanıtını SADECE geçerli JSON formatında ver, başka hiçbir şey yazma. Markdown kullanma."
        )

        user_prompt = (
            f"Hisse: {hisse_kodu}\n"
            f"Skor: {sinyal_dict.get('skor', 0)}/100\n"
            f"Son Fiyat: {sinyal_dict.get('son_fiyat', 0)} TL\n"
            f"RSI: {sinyal_dict.get('rsi', 0)}\n"
            f"MACD Durumu: {sinyal_dict.get('macd_durum', '')}\n"
            f"EMA Durumu: {sinyal_dict.get('ema_durum', '')}\n"
            f"Hacim Oranı: {sinyal_dict.get('hacim_orani', 0)}x\n"
            f"ATR: {sinyal_dict.get('atr', 0)}\n"
            f"Önerilen Hedef: {sinyal_dict.get('hedef_fiyat', 0)} TL\n"
            f"Önerilen Stop: {sinyal_dict.get('stop_loss', 0)} TL\n\n"
            f"--- SON DAKİKA HABERLERİ ---\n"
            f"{haber_metni}\n"
            f"---------------------------\n\n"
            "Sadece asagidaki JSON formatinda yanit ver, baska hicbir sey yazma:\n"
            '{"karar": "AL", "guven": 8, "gerekce": "aciklama", "risk": "ORTA", "tavsiye": "oneri"}'
        )


        bilgi_logla(f"AI analiz gönderiliyor ({AI_MODEL}): {sinyal_dict.get('hisse', '')}")

        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://bist-alsat-sistemi.local",
            "X-Title": "BIST AlSat Sinyal Sistemi"
        }

        payload = {
            "model": AI_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": 1000
        }

        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.status_code != 200:
            hata_logla(f"OpenRouter API hatası: HTTP {response.status_code} - {response.text[:300]}")
            return None

        data = response.json()

        # Yanıtı çıkar
        yanit_text = ""
        try:
            yanit_text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            bilgi_logla(f"[UYARI] Beklenmeyen API yanıt formatı: {str(data)[:300]}")
            return None

        if not yanit_text.strip():
            bilgi_logla("[UYARI] AI boş yanıt döndürdü")
            return None

        bilgi_logla(f"AI ham yanıt: {yanit_text[:200]}")

        # Güvenilir JSON parse
        sonuc = _extract_json(yanit_text)

        # Zorunlu alanları kontrol et
        gerekli_alanlar = ["karar", "guven", "gerekce", "risk", "tavsiye"]
        for alan in gerekli_alanlar:
            if alan not in sonuc:
                bilgi_logla(f"[UYARI] AI yanıtında '{alan}' alanı eksik")
                sonuc[alan] = "Belirsiz" if alan != "guven" else 5

        # guven sayı mı kontrol et
        try:
            sonuc["guven"] = int(sonuc["guven"])
        except (ValueError, TypeError):
            sonuc["guven"] = 5

        bilgi_logla(
            f"AI kararı ({AI_MODEL}): {sonuc.get('karar', '?')} "
            f"(Güven: {sonuc.get('guven', '?')}/10)"
        )
        return sonuc

    except json.JSONDecodeError as e:
        hata_logla(f"AI yanıtı JSON parse hatası: {e}", e)
        return None
    except requests.exceptions.Timeout:
        hata_logla("OpenRouter API zaman aşımı (30 sn)")
        return None
    except requests.exceptions.RequestException as e:
        hata_logla(f"OpenRouter API bağlantı hatası: {e}", e)
        return None
    except Exception as e:
        hata_logla(f"AI analiz hatası: {e}", e)
        return None


# Geriye uyumluluk — eski kod 'claude_analiz' çağırıyorsa yine çalışsın
claude_analiz = ai_analiz
