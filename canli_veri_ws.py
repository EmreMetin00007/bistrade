"""
Canlı Borsa Verisi Çekici — Otomatik Giriş + WebSocket
herkeseborsa.com.tr'ye otomatik giriş yapıp JSESSIONID alır,
ardından WebSocket ile canlı veri çeker.

İlk çalıştırmada TC Kimlik ve şifre istenir, .env dosyasına kaydedilir.
"""

import websocket
import json
import threading
import time
import sys
import os
from datetime import datetime
from collections import defaultdict
from pathlib import Path

# Selenium imports
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    HAS_SELENIUM = True
except ImportError:
    HAS_SELENIUM = False

# undetected-chromedriver (reCAPTCHA bypass için)
try:
    import undetected_chromedriver as uc
    HAS_UC = True
except ImportError:
    HAS_UC = False


# ============================================================
#  YAPILANDIRMA
# ============================================================

SCRIPT_DIR = Path(__file__).parent.resolve()
ENV_FILE = SCRIPT_DIR / ".env"
LOG_DIR = SCRIPT_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / f"ws_canli_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

LOGIN_URL = "https://online.herkeseborsa.com.tr/m/"

WSS_URL = (
    "wss://online.herkeseborsa.com.tr/v/client/connector"
    "?X-Atmosphere-tracking-id=0"
    "&X-Atmosphere-Framework=2.2.11-javascript"
    "&X-Atmosphere-Transport=websocket"
    "&X-Atmosphere-TrackMessageSize=true"
    "&Content-Type=text/x-gwt-rpc;%20charset=UTF-8"
    "&X-atmo-protocol=true"
    "&sessionState=dx-new"
)

try:
    # config.py içindeki HISSELER listesini kullan (ör. THYAO.IS -> THYAO:TR)
    sys.path.append(str(SCRIPT_DIR))
    from config import HISSELER
    SYMBOLS = [h.replace(".IS", ":TR") for h in HISSELER]
except ImportError:
    SYMBOLS = ["THYAO:TR", "GARAN:TR"] # Fallback



# ============================================================
#  .env YÜKLEME / KAYDETME
# ============================================================

def load_env():
    """Mevcut .env dosyasını oku."""
    env = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                key, val = line.split("=", 1)
                env[key.strip()] = val.strip()
    return env


def save_env(env_dict):
    """.env dosyasına kaydet."""
    lines = []
    for key, val in env_dict.items():
        lines.append(f"{key}={val}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def get_credentials():
    """Kullanıcı bilgilerini al (.env yoksa sor ve kaydet)."""
    env = load_env()
    tc = env.get("HB_TC_KIMLIK", "")
    pw = env.get("HB_SIFRE", "")

    if tc and pw:
        try:
            import base64
            tc = base64.b64decode(tc).decode('utf-8')
            pw = base64.b64decode(pw).decode('utf-8')
        except Exception:
            pass
        log(f"🔑 Kayıtlı kimlik bilgileri yüklendi (Kullanıcı: {tc[:3]}***)")
        return tc, pw

    print()
    print("=" * 50)
    print("  İlk Kurulum — Giriş Bilgileri")
    print("=" * 50)
    print("  Bu bilgiler .env dosyasına kaydedilecek.")
    print("  Bir daha sorulmayacak.")
    print()

    tc = input("  Kullanıcı Adı (Demo) : ").strip()
    pw = input("  Şifre                : ").strip()

    if not tc or not pw:
        print("❌ Kullanıcı Adı ve Şifre boş olamaz!")
        sys.exit(1)

    import base64
    env["HB_TC_KIMLIK"] = base64.b64encode(tc.encode('utf-8')).decode('utf-8')
    env["HB_SIFRE"] = base64.b64encode(pw.encode('utf-8')).decode('utf-8')
    save_env(env)
    print(f"\n  ✅ Bilgiler {ENV_FILE} dosyasına kaydedildi.\n")
    return tc, pw


# ============================================================
#  LOG
# ============================================================

def log(mesaj, dosyaya_yaz=True):
    zaman = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    satir = f"[{zaman}] {mesaj}"
    print(satir)
    if dosyaya_yaz:
        try:
            with open(str(LOG_FILE), "a", encoding="utf-8") as f:
                f.write(satir + "\n")
        except Exception:
            pass


# ============================================================
#  OTOMATİK GİRİŞ (Selenium)
# ============================================================

def auto_login(tc_kimlik, sifre):
    """
    Selenium ile herkeseborsa.com.tr'ye giriş yapıp JSESSIONID döner.
    undetected_chromedriver varsa onu kullanır (reCAPTCHA bypass).
    """
    log("🌐 Tarayıcı başlatılıyor (otomatik giriş)...")

    if HAS_UC:
        log("   undetected-chromedriver kullanılıyor (reCAPTCHA bypass)")
        options = uc.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1280,800")
        
        try:
            driver = uc.Chrome(options=options, version_main=None, browser_executable_path="/usr/bin/chromium-browser")
        except Exception as e:
            log(f"   ⚠️ Headless başarısız, görünür modda deneniyor... ({e})")
            options = uc.ChromeOptions()
            options.add_argument("--no-sandbox")
            options.add_argument("--window-size=1280,800")
            driver = uc.Chrome(options=options, version_main=None, browser_executable_path="/usr/bin/chromium-browser")
    elif HAS_SELENIUM:
        log("   Standart Selenium ChromeDriver kullanılıyor")
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1280,800")
        driver = webdriver.Chrome(options=options)
    else:
        log("❌ Selenium yüklü değil! Yükleyin: pip install selenium undetected-chromedriver")
        return None

    jsessionid = None

    try:
        # 1) Login sayfasına git
        log("   📄 Login sayfası yükleniyor...")
        driver.get(LOGIN_URL)
        time.sleep(3)

        # 2) Demo veya Müşteri Girişi sekmesine tıkla
        try:
            demo_tab = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//div[contains(translate(text(), 'DEMO', 'demo'), 'demo')]"))
            )
            demo_tab.click()
            time.sleep(1)
            log("   📋 Demo Girişi sekmesi seçildi")
        except Exception:
            try:
                musteri_tab = driver.find_element(By.XPATH, "//div[contains(translate(text(), 'MÜŞTERİ', 'müşteri'), 'müşteri')]")
                musteri_tab.click()
                time.sleep(1)
                log("   📋 Müşteri Girişi sekmesi seçildi (Alternatif)")
            except Exception:
                log("   ℹ️ Giriş sekmesi zaten aktif veya bulunamadı")

        # 3) Kullanıcı Adı gir
        try:
            tc_field = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            tc_field.clear()
            tc_field.send_keys(tc_kimlik)
            log(f"   ✏️ Kullanıcı Adı girildi: {tc_kimlik[:3]}***")
        except Exception as e:
            log(f"   ❌ Kullanıcı Adı alanı bulunamadı: {e}")
            return None

        # 4) Şifreyi gir
        try:
            pw_field = driver.find_element(By.NAME, "password")
            pw_field.clear()
            pw_field.send_keys(sifre)
            log("   ✏️ Şifre girildi: ****")
        except Exception as e:
            log(f"   ❌ Şifre alanı bulunamadı: {e}")
            return None

        # 5) Giriş butonuna tıkla
        try:
            login_btn = driver.find_element(By.CSS_SELECTOR, 
                "button[type='submit'], .loginForm--submit-btn, button.login-button, input[type='submit']"
            )
            login_btn.click()
            log("   🔘 Giriş butonuna tıklandı")
        except Exception:
            # Alternatif: metne göre bul
            try:
                login_btn = driver.find_element(By.XPATH, 
                    "//button[contains(text(), 'Giriş') or contains(text(), 'giriş') or contains(text(), 'GİRİŞ')]"
                )
                login_btn.click()
                log("   🔘 Giriş butonuna tıklandı (metin ile)")
            except Exception as e:
                log(f"   ❌ Giriş butonu bulunamadı: {e}")
                return None

        # 6) Sayfanın yüklenmesini bekle (login sonrası)
        log("   ⏳ Giriş sonucu bekleniyor (15 sn)...")
        time.sleep(5)

        # Ana sayfa yüklenene kadar bekle
        max_wait = 15
        start = time.time()
        while time.time() - start < max_wait:
            current_url = driver.current_url
            if "/m/" not in current_url or "login" not in current_url.lower():
                # Login sayfasından çıktık
                break
            # Hata mesajı var mı kontrol et
            try:
                error_el = driver.find_element(By.CSS_SELECTOR, ".error-message, .login-error, .alert-danger")
                if error_el.is_displayed():
                    log(f"   ❌ Giriş hatası: {error_el.text}")
                    return None
            except Exception:
                pass
            time.sleep(1)

        # 7) JSESSIONID'yi cookie'lerden al
        cookies = driver.get_cookies()
        for cookie in cookies:
            if cookie["name"] == "JSESSIONID":
                jsessionid = cookie["value"]
                log(f"   ✅ JSESSIONID alındı: {jsessionid[:30]}...")
                break

        if not jsessionid:
            log("   ⚠️ JSESSIONID cookie bulunamadı. Mevcut cookie'ler:")
            for c in cookies:
                log(f"      {c['name']} = {c['value'][:30]}...")

            # URL'de varsa oradan al
            current_url = driver.current_url
            log(f"   📄 Mevcut URL: {current_url}")

        # Giriş sonrası sayfanın durumunu kontrol et
        page_title = driver.title
        log(f"   📄 Sayfa başlığı: {page_title}")

    except Exception as e:
        log(f"   ❌ Giriş sırasında hata: {e}")
    finally:
        try:
            driver.quit()
            log("   🌐 Tarayıcı kapatıldı")
        except Exception:
            pass

    return jsessionid


# ============================================================
#  WEBSOCKET VERİ ÇEKİCİ
# ============================================================

instruments = {}
market_data = defaultdict(dict)
mesaj_sayaci = 0
abonelik_gonderildi = False


def parse_ws_message(raw):
    if not raw or len(raw) < 3:
        return None, None
    pipe_pos = raw.find("|")
    if pipe_pos == -1:
        return None, raw
    prefix = raw[:pipe_pos]
    body = raw[pipe_pos + 1:]
    if not prefix.isdigit():
        return None, raw
    try:
        data = json.loads(body)
        if isinstance(data, list) and len(data) >= 2:
            return data[0], data[1] if len(data) > 1 else None
        return "UNKNOWN", data
    except json.JSONDecodeError:
        return None, body


def extract_instrument_info(payload):
    try:
        instruments_list = payload.get("[FxInstrument", [])
        count = 0
        for inst in instruments_list:
            if isinstance(inst, list) and len(inst) > 28:
                symbol = inst[28] if len(inst) > 28 else None
                name = inst[6] if len(inst) > 6 else None
                inst_type = inst[29] if len(inst) > 29 else None
                if symbol:
                    instruments[symbol] = {"name": name, "type": inst_type, "symbol": symbol}
                    count += 1
        return count
    except Exception as e:
        log(f"   ⚠️ Enstrüman parse hatası: {e}")
        return 0


def send_subscription_via_ws(ws):
    global abonelik_gonderildi
    try:
        sub_msg = json.dumps(["SUBSCRIBE_MARKETS", {"addedSymbols": SYMBOLS, "removedSymbols": []}])
        ws.send(sub_msg)
        log(f"📡 Market aboneliği gönderildi: {', '.join(SYMBOLS)}")
        abonelik_gonderildi = True
    except Exception as e:
        log(f"⚠️ Abonelik gönderme hatası: {e}")


def on_message(ws, message):
    global mesaj_sayaci
    mesaj_sayaci += 1
    if not message or message.strip() in ("", "X", " "):
        return

    msg_type, payload = parse_ws_message(message)
    if msg_type is None:
        if mesaj_sayaci <= 3:
            log(f"📋 #{mesaj_sayaci}: {str(message)[:200]}")
        return

    if msg_type == "FX_INSTRUMENT":
        count = extract_instrument_info(payload)
        log(f"📋 #{mesaj_sayaci} FX_INSTRUMENT — {count} enstrüman yüklendi")
        found = [f"  ✅ {sym} → {instruments[sym].get('name', '?')}" for sym in SYMBOLS if sym in instruments]
        if found:
            log("   İzlenen semboller:")
            for f in found:
                log(f)
        if not abonelik_gonderildi:
            threading.Thread(target=lambda: (time.sleep(1), send_subscription_via_ws(ws)), daemon=True).start()

    elif msg_type in ("MARKETS_CHANGE", "QUOTE", "PRICE"):
        # Fiyat bilgisini ayrıştır ve kaydet
        kayit_yapildi = False
        try:
            # Herkeseborsa WebSocket payload yapısı genelde listeler veya dict'ler içerir
            # Örnek: {"MC": [[ ... "THYAO:TR", 320.5 ...]]}
            payload_str = json.dumps(payload)
            for sym in SYMBOLS:
                if sym in payload_str:
                    # Basit bir heuristik: Sembolün geçtiği objeyi bulup son fiyatı tahmin etmeye çalışırız
                    # Tam yapı bilinmediğinden logluyoruz
                    market_data[sym] = {"raw": payload, "ts": time.time()}
                    kayit_yapildi = True
            
            if kayit_yapildi:
                fiyat_dosyasi = SCRIPT_DIR / "data" / "canli_fiyatlar.json"
                fiyat_dosyasi.parent.mkdir(exist_ok=True)
                with open(fiyat_dosyasi, "w", encoding="utf-8") as f:
                    json.dump(market_data, f, ensure_ascii=False)
                    
        except Exception as e:
            log(f"⚠️ Fiyat ayrıştırma/kaydetme hatası: {e}")

        # Terminali boğmamak için sadece her 50 mesajda bir logla
        if mesaj_sayaci % 50 == 0:
            log(f"💰 #{mesaj_sayaci} {msg_type}: {json.dumps(payload, ensure_ascii=False)[:200]}")

    elif msg_type == "USER_LOGIN_STATUS":
        log(f"🔑 #{mesaj_sayaci} {msg_type}: {json.dumps(payload, ensure_ascii=False)[:200]}")

    elif msg_type == "USER_LOGIN_INFO":
        log(f"👤 #{mesaj_sayaci} USER_LOGIN_INFO")
        try:
            info = payload.get("LoginInfo", [])
            if isinstance(info, list) and len(info) > 12:
                ud = info[12]
                if isinstance(ud, list) and len(ud) > 5:
                    log(f"   Kullanıcı: {ud[5]}, Durum: {ud[10]}")
        except Exception:
            pass

    elif msg_type == "ACCOUNT_METRICS":
        log(f"📊 #{mesaj_sayaci} ACCOUNT_METRICS")

    elif msg_type in ("ALERTS", "ORDER_FILTERS", "OPEN_POSITION_FILTERS",
                       "CLOSED_POSITION_FILTERS", "HISTORY_ORDER_FILTERS",
                       "BIG_WATCHLISTS", "TOTALS", "AVAILABLE_WATCHLISTS",
                       "USER_PERMISSIONS", "POSITION_METRICS",
                       "INSTRUMENT_SETTINGS_UPDATE"):
        log(f"📋 #{mesaj_sayaci} {msg_type}")

    else:
        preview = json.dumps(payload, ensure_ascii=False)[:300] if payload else str(message)[:300]
        log(f"❓ #{mesaj_sayaci} {msg_type}: {preview}")


def on_error(ws, error):
    log(f"❌ WebSocket Hatası: {error}")


def on_close(ws, close_status_code, close_msg):
    log(f"🔴 Bağlantı Kapatıldı (kod={close_status_code})")
    log(f"   Toplam mesaj: {mesaj_sayaci}, Enstrüman: {len(instruments)}")


def on_open(ws):
    log("🟢 WebSocket Bağlantısı Başarılı!")


def start_websocket(session_id):
    """JSESSIONID ile WebSocket bağlantısı başlat."""
    log(f"🔌 WebSocket kuruluyor (JSESSIONID: {session_id[:25]}...)")

    ws = websocket.WebSocketApp(
        WSS_URL,
        header={
            "Cookie": f"JSESSIONID={session_id}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "https://online.herkeseborsa.com.tr"
        },
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close
    )

    try:
        ws.run_forever(ping_interval=30, ping_timeout=10, reconnect=5)
    except KeyboardInterrupt:
        log("⏹️  Durduruldu.")
        ws.close()


# ============================================================
#  ANA ÇALIŞTIRMA
# ============================================================

def main():
    print()
    print("=" * 60)
    print("  📈 HERKESeBORSA — Otomatik Canlı Veri Çekici")
    print("=" * 60)
    print(f"  Tarih     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Semboller : {', '.join(SYMBOLS)}")
    print(f"  Log       : {LOG_FILE}")
    print("=" * 60)
    print()

    # 1) Önce .env içinde hazır JSESSIONID var mı diye bak
    env = load_env()
    session_id = env.get("HB_JSESSIONID", "").strip()
    
    if session_id:
        log("✅ .env dosyasında manuel JSESSIONID bulundu, otomatik tarayıcı girişi atlanıyor.")
    else:
        # 2) Kimlik bilgilerini al ve Selenium ile otomatik giriş yap
        tc, sifre = get_credentials()
        session_id = auto_login(tc, sifre)

    if not session_id:
        log("❌ JSESSIONID alınamadı! Giriş başarısız.")
        log("   Çözümler:")
        log("   1) TC Kimlik ve şifrenizi kontrol edin (.env dosyası)")
        log("   2) Chrome ve ChromeDriver sürümlerini güncelleyin")
        log("   3) Manuel JSESSIONID ile: python canli_veri_ws_manual.py")
        sys.exit(1)

    # 3) WebSocket ile veri çek
    print()
    print(f"  🟢 Giriş başarılı! WebSocket başlatılıyor...")
    print(f"  Çıkış: Ctrl+C")
    print()

    start_websocket(session_id)


if __name__ == "__main__":
    main()
