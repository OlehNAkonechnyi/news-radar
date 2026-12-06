"""Реальні дані для графіка: ціна монети за 24 год з CoinGecko (безкоштовно, без ключа)."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 news-radar", "Accept": "application/json"}


def coin_24h(coin_id):
    """Повертає (ряд цін, поточна ціна, зміна % за 24 год) або None."""
    if not coin_id:
        return None
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart?vs_currency=usd&days=1"
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read())
        prices = [p[1] for p in data.get("prices", [])]
        if len(prices) < 10:
            return None
        step = max(1, len(prices) // 140)
        series = prices[::step]
        change = (prices[-1] / prices[0] - 1) * 100
        return series, prices[-1], change
    except Exception as e:
        print(f"[market] {coin_id}: {type(e).__name__} {e}"[:160])
        return None


def fmt_price(p):
    if p >= 1000:
        return f"${p:,.0f}"
    if p >= 1:
        return f"${p:,.2f}"
    return f"${p:.4f}"
