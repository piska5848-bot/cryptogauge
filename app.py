import os
import ccxt
import pandas as pd
from flask import Flask, render_template_string
from datetime import datetime, timezone

app = Flask(__name__)

SYMBOLS = [
    "BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT",
    "ADA/USDT", "DOGE/USDT", "AVAX/USDT", "DOT/USDT", "LINK/USDT",
    "MATIC/USDT", "LTC/USDT", "TRX/USDT", "UNI/USDT", "ATOM/USDT",
    "XLM/USDT", "BCH/USDT", "ETC/USDT", "FIL/USDT", "APT/USDT",
    "ARB/USDT", "OP/USDT", "NEAR/USDT", "INJ/USDT", "SUI/USDT",
    "SEI/USDT", "TIA/USDT", "PEPE/USDT", "SHIB/USDT", "WIF/USDT",
    "TON/USDT", "ICP/USDT", "RNDR/USDT", "IMX/USDT", "AAVE/USDT",
    "MKR/USDT", "GRT/USDT", "SAND/USDT", "MANA/USDT", "AXS/USDT",
    "FTM/USDT", "ALGO/USDT", "EOS/USDT", "THETA/USDT", "VET/USDT",
    "RUNE/USDT", "LDO/USDT", "CRV/USDT", "SNX/USDT", "COMP/USDT",
]

TIMEFRAME = "1h"
HORIZON_HOURS = 24
CANDLE_COUNT = 1000

CANDLES_PER_HOUR = {
    "1m": 60, "5m": 12, "15m": 4, "30m": 2,
    "1h": 1, "4h": 1 / 4, "1d": 1 / 24,
}

PROXY_URL = os.environ.get("PROXY_URL", "").strip()

def make_exchange():
    params = {"enableRateLimit": True}
    if PROXY_URL:
        if PROXY_URL.startswith("socks"):
            params["socksProxy"] = PROXY_URL
        else:
            params["httpsProxy"] = PROXY_URL
    return ccxt.bybit(params)

exchange = make_exchange()


def analyze(symbol: str):
    try:
        candles = exchange.fetch_ohlcv(
            symbol, timeframe=TIMEFRAME, limit=CANDLE_COUNT
        )
    except Exception as e:
        msg = str(e)
        if "403" in msg or "restricted" in msg.lower() or "Forbidden" in msg:
            return {"symbol": symbol, "error": "нужен прокси (IP США заблокирован)"}
        return {"symbol": symbol, "error": "нет данных с биржи"}

    if not candles:
        return {"symbol": symbol, "error": "биржа не вернула данные"}

    df = pd.DataFrame(
        candles,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
    )

    horizon = max(1, round(HORIZON_HOURS * CANDLES_PER_HOUR[TIMEFRAME]))
    df["change"] = df["close"].pct_change(horizon)
    past_changes = df["change"].iloc[horizon::horizon].dropna()

    if len(past_changes) < 10:
        return {"symbol": symbol, "error": "мало истории"}

    probability_up = (past_changes > 0).mean() * 100
    average_change = past_changes.mean() * 100
    median_change = past_changes.median() * 100

    ema_short = df["close"].ewm(span=20, adjust=False).mean().iloc[-1]
    ema_long = df["close"].ewm(span=50, adjust=False).mean().iloc[-1]
    trend = "восходящий" if ema_short > ema_long else "нисходящий"

    return {
        "symbol": symbol,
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
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="CryptoGauge">
<title>CryptoGauge</title>
<style>
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #000000;
    color: #ffffff;
    margin: 0;
    padding: 12px;
  }
  h1 { font-size: 19px; margin: 0 0 4px; }
  .sub { font-size: 11px; color: #9ca3af; margin-bottom: 12px; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { padding: 7px 4px; border-bottom: 1px solid #1f1f1f; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  th { color: #9ca3af; font-weight: 500; font-size: 11px; }
  .up { color: #22c55e; font-weight: 600; }
  .down { color: #ef4444; font-weight: 600; }
  .err { color: #f59e0b; font-size: 11px; }
  .refresh { margin-top: 14px; }
  button {
    width: 100%; padding: 12px; border-radius: 10px; border: none;
    background: #16a34a; color: #ffffff; font-size: 15px; font-weight: 600;
  }
</style>
</head>
<body>
  <h1>CryptoGauge</h1>
  <div class="sub">
    Пар: {{ results|length }} · горизонт {{ horizon_hours }} ч ·
    интервал {{ timeframe }} · обновлено {{ updated }}
    {% if proxy %} · прокси: включён{% endif %}
  </div>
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
        <td>{{ r.symbol }}</td>
        {% if r.error %}
          <td colspan="5" class="err">{{ r.error }}</td>
        {% else %}
          <td>{{ "%.4f"|format(r.price) }}</td>
          <td class="{{ 'up' if r.trend == 'восходящий' else 'down' }}">{{ r.trend }}</td>
          <td>{{ "%.1f"|format(r.probability_up) }}%</td>
          <td class="{{ 'up' if r.average_change > 0 else 'down' }}">{{ "%+.2f"|format(r.average_change) }}%</td>
          <td class="{{ 'up' if r.median_change > 0 else 'down' }}">{{ "%+.2f"|format(r.median_change) }}%</td>
        {% endif %}
      </tr>
    {% endfor %}
    </tbody>
  </table>
  <div class="refresh">
    <button onclick="location.reload()">Обновить</button>
  </div>
  <p style="font-size:10px;color:#6b7280;margin-top:14px">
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
        timeframe=TIMEFRAME,
        updated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        proxy=bool(PROXY_URL),
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
