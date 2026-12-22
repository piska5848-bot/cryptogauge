import os
import requests
import pandas as pd
from flask import Flask, render_template_string
from datetime import datetime, timezone

app = Flask(__name__)

SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT",
    "MATICUSDT", "LTCUSDT", "TRXUSDT", "UNIUSDT", "ATOMUSDT",
    "XLMUSDT", "BCHUSDT", "ETCUSDT", "FILUSDT", "APTUSDT",
    "ARBUSDT", "OPUSDT", "NEARUSDT", "INJUSDT", "SUIUSDT",
    "SEIUSDT", "TIAUSDT", "PEPEUSDT", "SHIBUSDT", "WIFUSDT",
    "TONUSDT", "ICPUSDT", "RNDRUSDT", "IMXUSDT", "AAVEUSDT",
    "MKRUSDT", "GRTUSDT", "SANDUSDT", "MANAUSDT", "AXSUSDT",
    "FTMUSDT", "ALGOUSDT", "EOSUSDT", "THETAUSDT", "VETUSDT",
    "RUNEUSDT", "LDOUSDT", "CRVUSDT", "SNXUSDT", "COMPUSDT",
]

TIMEFRAME = "60"          # 1 час
HORIZON_HOURS = 720       # 30 дней = 720 часов
CANDLE_COUNT = 1000
BYBIT_URL = "https://api.bybit.com/v5/market/kline"

PROXY_URL = os.environ.get("PROXY_URL", "").strip()
PROXIES = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None


def fetch_candles(symbol: str):
    params = {
        "category": "spot",
        "symbol": symbol,
        "interval": TIMEFRAME,
        "limit": CANDLE_COUNT,
    }
    r = requests.get(BYBIT_URL, params=params, proxies=PROXIES, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get("retCode") != 0:
        raise ValueError(data.get("retMsg", "ошибка API"))
    rows = data["result"]["list"]
    rows.reverse()
    return rows


def analyze(symbol: str):
    try:
        rows = fetch_candles(symbol)
    except Exception as e:
        msg = str(e)
        if "403" in msg or "restricted" in msg.lower() or "Forbidden" in msg:
            return {"symbol": symbol, "error": "IP США заблокирован биржей"}
        return {"symbol": symbol, "error": "нет данных с биржи"}

    if len(rows) < 60:
        return {"symbol": symbol, "error": "мало истории"}

    df = pd.DataFrame(
        rows,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
    )
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col])

    horizon = max(1, HORIZON_HOURS)
    df["change"] = df["close"].pct_change(horizon)
    past_changes = df["change"].iloc[horizon::horizon].dropna()

    if len(past_changes) < 5:
        return {"symbol": symbol, "error": "мало истории для месяца"}

    probability_up = (past_changes > 0).mean() * 100
    average_change = past_changes.mean() * 100
    median_change = past_changes.median() * 100

    ema_short = df["close"].ewm(span=20, adjust=False).mean().iloc[-1]
    ema_long = df["close"].ewm(span=50, adjust=False).mean().iloc[-1]
    trend = "восходящий" if ema_short > ema_long else "нисходящий"

    return {
        "symbol": symbol.replace("USDT", "/USDT"),
        "price": float(df["close"].iloc[-1]),
        "trend": trend,
        "probability_up": probability_up,
        "average_change": average_change,
        "median_change": median_change,
    }


TEMPLATE = """
<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="CryptoGauge">
<title>CryptoGauge</title>
<style>
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  body {
    margin: 0;
    padding: 16px 12px 28px;
    background: #000000;
    color: #ffffff;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, sans-serif;
  }
  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 14px;
    padding: 0 4px;
  }
  .title { font-size: 22px; font-weight: 700; letter-spacing: 0.2px; }
  .sub { font-size: 11px; color: #8e8e93; margin-top: 4px; }
  .badge {
    font-size: 10px; color: #22c55e;
    border: 1px solid rgba(34,197,94,0.4);
    background: rgba(34,197,94,0.08);
    padding: 4px 8px; border-radius: 999px; white-space: nowrap;
  }
  .card {
    background: #0a0a0a; border: 1px solid #1c1c1e;
    border-radius: 14px; overflow: hidden;
  }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td {
    padding: 10px 6px; text-align: right;
    border-bottom: 1px solid #141416;
  }
  th:first-child, td:first-child { text-align: left; padding-left: 12px; }
  th:last-child, td:last-child { padding-right: 12px; }
  th {
    font-size: 10px; text-transform: uppercase;
    letter-spacing: 0.4px; color: #8e8e93; font-weight: 600;
    padding-top: 12px; padding-bottom: 10px;
  }
  tr:last-child td { border-bottom: none; }
  .pair { font-weight: 600; color: #ffffff; }
  .price { color: #d1d1d6; font-variant-numeric: tabular-nums; }
  .up { color: #22c55e; font-weight: 700; }
  .down { color: #ef4444; font-weight: 700; }
  .err { color: #ef4444; font-size: 11px; }
  .btn-wrap { margin-top: 16px; padding: 0 2px; }
  button {
    width: 100%; padding: 14px; border-radius: 14px;
    border: 1px solid #22c55e; background: rgba(34,197,94,0.10);
    color: #22c55e; font-size: 15px; font-weight: 700;
  }
  button:active { background: rgba(34,197,94,0.22); }
  .note { font-size: 10px; color: #636366; text-align: center; margin-top: 14px; }
</style>
</head>
<body>
  <div class="header">
    <div>
      <div class="title">CryptoGauge</div>
      <div class="sub">
        Пар: {{ results|length }} · горизонт {{ horizon_hours // 24 }} дн. ·
        обновлено {{ updated }}
      </div>
    </div>
    <div class="badge">{{ 'PROXY' if proxy else 'LIVE' }}</div>
  </div>

  <div class="card">
    <table>
      <thead>
        <tr>
          <th>Пара</th>
          <th>Цена</th>
          <th>Тренд</th>
          <th>Вер. роста</th>
          <th>Средн.</th>
          <th>Медиана</th>
        </tr>
      </thead>
      <tbody>
      {% for r in results %}
        <tr>
          <td class="pair">{{ r.symbol }}</td>
          {% if r.error %}
            <td colspan="5" class="err">{{ r.error }}</td>
          {% else %}
            <td class="price">{{ "%.4f"|format(r.price) }}</td>
            <td class="{{ 'up' if r.trend == 'восходящий' else 'down' }}">{{ r.trend }}</td>
            <td class="{{ 'up' if r.probability_up >= 50 else 'down' }}">{{ "%.1f"|format(r.probability_up) }}%</td>
            <td class="{{ 'up' if r.average_change > 0 else 'down' }}">{{ "%+.2f"|format(r.average_change) }}%</td>
            <td class="{{ 'up' if r.median_change > 0 else 'down' }}">{{ "%+.2f"|format(r.median_change) }}%</td>
          {% endif %}
        </tr>
      {% endfor %}
      </tbody>
    </table>
  </div>

  <div class="btn-wrap">
    <button onclick="location.reload()">Обновить</button>
  </div>
  <p class="note">
    Расчёт основан на прошлых данных и не гарантирует будущий рост.
  </p>
</body>
</html>
"""


@app.route("/")
def index():
    results = [analyze(s) for s in SYMBOLS]
    results.sort(key=lambda r: r.get("probability_up", -1), reverse=True)
    return render_template_string(
        TEMPLATE,
        results=results,
        horizon_hours=HORIZON_HOURS,
        updated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        proxy=bool(PROXY_URL),
    )


@app.route("/ip")
def check_ip():
    try:
        ip = requests.get("https://api.ipify.org", timeout=10).text.strip()
    except Exception as e:
        ip = f"ошибка: {e}"

    bybit_status = "не проверено"
    try:
        r = requests.get(
            "https://api.bybit.com/v5/market/time",
            timeout=10,
            proxies=PROXIES,
        )
        bybit_status = f"HTTP {r.status_code}"
    except Exception as e:
        bybit_status = f"ошибка: {e}"

    return f"""
    <html><body style="background:#000;color:#fff;font-family:monospace;padding:16px">
    <h3>Диагностика</h3>
    <p><b>IP сервера:</b> {ip}</p>
    <p><b>Bybit API:</b> {bybit_status}</p>
    <p><b>Прокси:</b> {'включён' if PROXY_URL else 'выключен'}</p>
    </body></html>
    """


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))