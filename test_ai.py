import requests
import json
from config import OPENROUTER_API_KEY, AI_MODEL

headers = {'Authorization': f'Bearer {OPENROUTER_API_KEY}', 'Content-Type': 'application/json'}
payload = {
    'model': AI_MODEL,
    'messages': [
        {'role': 'system', 'content': 'Sen bir analistsin. SADECE JSON formatinda yanit ver. Markdown kodu kullanma.'},
        {'role': 'user', 'content': 'Hisse: THYAO. Skor: 80. Fiyat: 300. RSI: 60.\n{"karar": "AL", "guven": 8, "gerekce": "aciklama", "risk": "ORTA", "tavsiye": "test"}'}
    ],
    'max_tokens': 1000
}

r = requests.post('https://openrouter.ai/api/v1/chat/completions', headers=headers, json=payload, timeout=30)
print(f"Status: {r.status_code}")
try:
    data = r.json()
    yanit = data['choices'][0]['message']['content']
    print(f"Ham yanit ({len(yanit)} char):\n{yanit}")
except Exception as e:
    print(f"HATA: {e}", r.text)
