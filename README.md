# 📈 BİST Alım-Satım Sinyal Sistemi

Borsa İstanbul (BİST) hisseleri için teknik analiz, AI destekli sinyal üretimi ve Telegram bildirim sistemi.

## 🚀 Özellikler

- **Teknik Analiz**: RSI, MACD, Bollinger Bands, EMA, ATR, Stochastic RSI, Williams %R
- **Akıllı Skor Sistemi**: 0-100 arası sinyal skoru (70+ = AL sinyali)
- **OpenRouter/Gemini AI Desteği**: OpenRouter veya Gemini ile sinyal doğrulama
- **Telegram Bildirimi**: Otomatik AL sinyali bildirimi
- **Backtesting**: Geçmiş verilerle strateji testi
- **Zamanlanmış Tarama**: Her 15 dakikada otomatik tarama
- **Risk Yönetimi**: Stop-loss, kâr hedefi, günlük zarar limiti

## 📁 Dosya Yapısı

```
bist_alsat/
├── main.py              # Ana döngü ve menü
├── config.py            # Tüm ayarlar
├── veri.py              # yfinance veri çekme
├── analiz.py            # Teknik indikatörler
├── sinyal.py            # Sinyal üretme mantığı
├── ai_analiz.py         # OpenRouter/Gemini API entegrasyonu
├── bildirim.py          # Telegram + terminal bildirimi
├── backtesting.py       # Geçmiş veri testi
├── logger.py            # Loglama sistemi
├── requirements.txt     # Kütüphane listesi
└── README.md            # Bu dosya
```

## 🔧 Kurulum

### 1. Gereksinimler

- Python 3.10+
- İnternet bağlantısı

### 2. Kütüphaneleri Yükleyin

```bash
cd bist_alsat
pip install -r requirements.txt
```

### 3. API Anahtarlarını Ayarlayın

`config.py` dosyasını açın ve aşağıdaki değişkenleri doldurun:

```python
OPENROUTER_API_KEY = "sk-or-..."          # OpenRouter API anahtarınız
TELEGRAM_TOKEN = "123456:ABC..."       # Telegram bot token
TELEGRAM_CHAT_ID = "123456789"         # Telegram chat ID
```

> **Not**: OpenRouter API anahtarı olmadan da çalışır, ancak AI analizi devre dışı kalır.

### 4. Telegram Bot Kurulumu (Opsiyonel)

1. Telegram'da [@BotFather](https://t.me/BotFather) ile konuşun
2. `/newbot` komutuyla yeni bot oluşturun
3. Aldığınız token'ı `TELEGRAM_TOKEN` değişkenine yazın
4. Botunuza bir mesaj gönderin
5. `https://api.telegram.org/bot<TOKEN>/getUpdates` adresinden chat ID'nizi öğrenin
6. Chat ID'yi `TELEGRAM_CHAT_ID` değişkenine yazın

## ▶️ Kullanım

```bash
python main.py
```

### Menü Seçenekleri

| Seçenek | Açıklama |
|---------|----------|
| **[1] Canlı Tarama** | 15dk aralıkla otomatik tarama başlatır |
| **[2] Backtest** | Geçmiş verilerle strateji testi |
| **[3] Tek Hisse** | Tek bir hisseyi detaylı analiz eder |
| **[4] Çıkış** | Programı kapatır |

## ⚙️ Ayarlar

`config.py` dosyasından tüm ayarları değiştirebilirsiniz:

| Parametre | Varsayılan | Açıklama |
|-----------|-----------|----------|
| `SERMAYE` | 100.000 TL | Toplam sermaye |
| `POZISYON_YUZDE` | %10 | Her işlem için sermaye oranı |
| `KAR_HEDEFI` | %2.5 | Kâr alma hedefi |
| `STOP_LOSS` | %1.5 | Zarar durdurma noktası |
| `INTERVAL` | 15m | Mum aralığı |
| `TARAMA_SIKLIK` | 15 dk | Tarama sıklığı |
| `MIN_SINYAL_SKORU` | 70 | Minimum sinyal skoru |
| `MIN_HACIM_TL` | 10M TL | Minimum günlük hacim |

## 📊 Sinyal Puanlama Sistemi

| İndikatör | AL Puanı | SAT Puanı |
|-----------|----------|-----------|
| RSI < 30 | +20 | — |
| RSI > 70 | — | -20 |
| MACD hist. pozitife | +15 | — |
| MACD hist. negatife | — | -15 |
| EMA9 > EMA21 > EMA50 | +15 | — |
| EMA9 < EMA21 < EMA50 | — | -15 |
| Fiyat alt Bollinger | +10 | — |
| Yüksek hacim + artış | +15 | — |

**Karar**: 70-100 = AL | 50-69 = NÖTR | 0-49 = SAT

## ⚠️ Uyarılar

- Bu sistem **yatırım tavsiyesi değildir**, sadece teknik analiz aracıdır
- Gerçek para ile işlem yapmadan önce **backtest** sonuçlarını inceleyin
- Stop-loss kullanmadan işlem yapmayın
- Piyasa koşullarına göre parametreleri ayarlayın
- Seans saatleri dışında tarama yapmaz (09:55-18:10, hafta içi)

## 📝 Loglar

- Tarama sonuçları: `logs/tarama_YYYY-MM-DD.csv`
- Hatalar: `logs/hata_YYYY-MM-DD.log`
- Backtest sonuçları: `backtest_sonuclari/` klasörü
