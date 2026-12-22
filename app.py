import ccxt
import pandas as pd
from flask import Flask, render_template_string
from datetime import datetime, timezone

app = Flask(__name__)

# ============ НАСТРОЙКИ ============
SYMBOLS = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "BNB/USDT",
    "XRP/USDT",
    "ADA/USDT",
    "DOGE/USDT",
    "AVAX/USDT",
    "DOT/USDT",
    "LINK/USDT",
]
TIMEFRAME = "1h"
HORIZON_HOURS = 24
CANDLE_COUNT = 1000

CANDLES_PER_HOUR = {
    "1m": 60,
    "5m": 12,
    "15m": 4,
    "30m": 2,
    "1h": 1,
    "4h": 1 / 4,
    "1d": 1 / 24,
}

exchange = ccxt.binance({"enableRateLimit": True})


def analyze(symbol: str):
    """Возвращает словарь с метриками для одной пары или None при ошибке."""
    try:
        candles = exchange.fetch_ohlcv(
            symbol, timeframe=TIMEFRAME, limit=CANDLE_COUNT
        )
    except Exception as e:
        return {"symbol": symbol, "error": str(e)}

    if not candles:
        return {"symbol": symbol, "error": "нет данных"}

    df = pd.DataFrame(
        candles,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
    )

    horizon = max(1, round(HORIZON_HOURS * CANDLES_PER_HOUR[TIMEFRAME]))

    # Неперекрывающиеся окна: берём каждое horizon-е наблюдение
    df["change"] = df["close"].pct_change(horizon)
    past_changes = df["change"].iloc[horizon::horizon].dropna()

    if len(past_changes) < 10:
        return {"symbol": symbol, "error": "мало исторических данных"}

    probability_up = (past_changes > 0).mean() * 100
    average_change = past_changes.mean() * 100
    median_change = past_changes.median() * 100
    std_change = past_changes.std() * 100

    ema_short = df["close"].ewm(span=20, adjust=False).mean().iloc[-1]
    ema_long = df["close"].ewm(span=50, adjust=False).mean().iloc[-1]
    trend = "восходящий" if ema_short > ema_long else "нисходящий"

    current_price = float(df["close"].iloc[-1])

    return {
        "symbol": symbol,
        "price": current_price,
        "trend": trend,
        "probability_up": probability_up,
        "average_change": average_change,
        "median_change": median_change,
        "std_change": std_change,
        "samples": len(past_changes),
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
    background: #0f172a; color: #e2e8f0;
    margin: 0; padding: 16px;
  }
  h1 { font-size: 20px; margin: 0 0 4px; }
  .sub { font-size: 12px; color: #94a3b8; margin-bottom: 16px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 8px 6px; border-bottom: 1px solid #1e293b; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  th { color: #94a3b8; font-weight: 500; }
  .up { color: #4ade80; }
  .down { color: #f87171; }
  .err { color: #fbbf24; font-size: 12px; }
  .refresh { margin-top: 16px; }
  button {
    width: 100%; padding: 12px; border-radius: 10px;
    border: none; background: #2563eb; color: white; font-size: 15px;
  }
</style>
</head>
<body>
  <h1>CryptoGauge</h1>
  <div class="sub">
    Горизонт: {{ horizon_hours }} ч · интервал: {{ timeframe }} ·
    обновлено: {{ updated }}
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
  <p style="font-size:11px;color:#64748b;margin-top:16px">
    Расчёт основан на прошлых данных и не гарантирует будущий рост.
  </p>
</body>
</html>
"""


@app.route("/")
def index():
    results = [analyze(s) for s in SYMBOLS]
    # Сортируем: успешные — по убыванию вероятности роста, ошибки — в конец
    results.sort(
        key=lambda r: r.get("probability_up", -1),
        reverse=True,
    )
    return render_template_string(
        TEMPLATE,
        results=results,
        horizon_hours=HORIZON_HOURS,
        timeframe=TIMEFRAME,
        updated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)