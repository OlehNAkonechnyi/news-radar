"""Усі налаштування в одному місці. Ключі беруться лише з секретів GitHub (env)."""
import os

# --- секрети (GitHub → Settings → Secrets and variables → Actions) ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

# Моделі пробуються по черзі, поки одна не відповість.
GEMINI_MODELS = [m.strip() for m in os.environ.get(
    "GEMINI_MODELS",
    "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-flash-lite-latest,gemini-3.5-flash,gemini-flash-latest",
).split(",") if m.strip()]

HANDLE = os.environ.get("X_HANDLE", "@Ltes8194")
# wg = світла інфографіка як у Watcher Guru (за замовчуванням), news = темна картка з текстом,
# ltes = градієнтний стиль акаунта з цифрами
IMAGE_STYLE = os.environ.get("IMAGE_STYLE", "auto")

# --- поведінка ---
MAX_AGE_MIN = int(os.environ.get("MAX_AGE_MIN", "90"))        # новини старші за це ігноруються
MIN_SCORE = int(os.environ.get("MIN_SCORE", "7"))              # поріг важливості 1–10
MAX_SEND_PER_RUN = int(os.environ.get("MAX_SEND_PER_RUN", "4"))
MIN_SEND_PER_RUN = int(os.environ.get("MIN_SEND_PER_RUN", "3"))  # добираємо до стількох, якщо сильних мало
FILL_SCORE = int(os.environ.get("FILL_SCORE", "5"))               # мінімальна важливість для добору
MAX_AI_CANDIDATES = 12                                         # скільки сюжетів за раз оцінює Gemini
DRY_RUN = os.environ.get("DRY_RUN", "") == "1"                 # 1 = нічого не слати, лише лог
CHECK = os.environ.get("CHECK", "") in ("1", "true")          # перевірка джерел і картинки без ключів

# --- джерела ---
# Публічні Telegram-канали (сторінка t.me/s/<канал> відкрита без входу)
TG_CHANNELS = [c.strip() for c in os.environ.get(
    "TG_CHANNELS", "WatcherGuru"
).split(",") if c.strip()]

RSS_FEEDS = {
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
    "The Block": "https://www.theblock.co/rss.xml",
    "Decrypt": "https://decrypt.co/feed",
    "Bitcoin Magazine": "https://bitcoinmagazine.com/.rss/full/",
    "CNBC Finance": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
    "MarketWatch": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
    # офіційні першоджерела
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "SEC": "https://www.sec.gov/news/pressreleases.rss",
    "ECB": "https://www.ecb.europa.eu/rss/press.html",
    "BLS": "https://www.bls.gov/feed/bls_latest.rss",
}
OFFICIAL = ["federal reserve", "sec", "ecb", "bls"]   # назви вище, що є першоджерелами

# Запасні ШІ, коли Gemini перевантажений (ключі необов'язкові, без ключа просто пропускаються)
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "") or "llama-3.3-70b-versatile"
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "") or "openrouter/free"

# Нагадування про події (CPI, NFP...) за стільки хвилин
EVENT_ALERT_MIN = int(os.environ.get("EVENT_ALERT_MIN", "40"))

# Google News RSS: дає Reuters, Bloomberg, AP тощо. "when:2h" = лише останні 2 год.
GNEWS_QUERIES = [
    "bitcoin OR ethereum OR crypto",
    "crypto hack OR exploit OR liquidations",
    "SEC crypto OR stablecoin OR crypto ETF",
    "Federal Reserve OR Fed rate OR Powell OR Warsh",
    "Trump tariffs OR Trump economy OR Trump crypto",
    "gold price OR oil price OR central bank",
    "ECB OR \"Bank of Japan\" OR \"Bank of England\" rates",
    "Binance OR Coinbase listing OR delisting",
]

# Слова, без яких новина навіть не йде на оцінку
KEYWORDS = [
    "bitcoin", "btc", "ethereum", "eth", "crypto", "solana", "xrp", "stablecoin", "token",
    "coin", "etf", "sec", "cftc", "binance", "coinbase", "tether", "usdt", "usdc", "defi",
    "hack", "exploit", "drain", "stolen", "liquidat", "short", "long", "whale", "listing",
    "delist", "airdrop", "fed", "federal reserve", "rate", "inflation", "cpi", "jobs",
    "powell", "warsh", "trump", "tariff", "sanction", "treasury", "bond", "yield", "gold",
    "silver", "oil", "brent", "dollar", "ecb", "central bank", "bank of japan", "recession",
    "stock", "s&p", "nasdaq", "dow", "blackrock", "microstrategy", "strategy", "saylor",
    "bankrupt", "default", "war", "ceasefire", "china", "iran", "russia", "opec",
    "consumer price index", "employment situation", "producer price", "monetary policy", "payroll",
]

# Відомі незалежні джерела. ✅ ставиться лише якщо серед 2+ джерел є хоча б одне з цього списку.
TRUSTED = [
    "reuters", "bloomberg", "associated press", "ap news", "cnbc", "wall street journal", "wsj",
    "financial times", "marketwatch", "barron", "yahoo finance", "fortune", "forbes", "axios",
    "politico", "bbc", "guardian", "new york times", "washington post", "nikkei", "the economist",
    "coindesk", "cointelegraph", "block", "decrypt", "bitcoin magazine", "watcherguru", "cryptoslate",
    "defiant", "dl news", "blockworks", "the big whale", "kitco", "investing.com", "fxstreet",
    "business insider", "cnn", "fox business", "abc news", "nbc news", "cbs news", "al jazeera",
    "federal reserve",
]

# Шаблони сміття: прогнози, "чи варто купувати", поради, промо
BLOCK = [
    "prediction", "price target", "odds", "right time to buy", "should you", "how to", "can btc reach",
    "could reach", "could hit", "will reach", "magic beans", "best crypto", "top crypto", "presale",
    "sponsored", "press release", "price analysis", "technical analysis", "here's why", "here is why",
    "what to expect", "explained", "guide", "review", "giveaway", "lakh", "₹", "opinion |", "opinion:",
    "my wife", "my husband", "steps,", "setup:", "gold rate today", "gold price today in", "upi", "forecast:",
]
