import os
import telegram_signal_bot as b

b.API = f"https://api.telegram.org/bot{os.environ['TOKEN']}"
chat = os.environ["CHAT_ID"]
test = os.environ.get("TEST") == "true"

for sym, name in b.SYMBOLS.values():
    c = b.candles(sym)
    trade = b.analyze(c)[4]
    # test mein teeno chart, warna sirf naya signal
    if test or (trade and trade[4] == len(c) - 1):
        img, text = b.chart(c, name)
        r = b.requests.post(f"{b.API}/sendPhoto", data={"chat_id": chat, "caption": text},
                            files={"photo": ("chart.png", img)}, timeout=60).json()
        if not r.get("ok"):
            raise SystemExit("Telegram error: " + str(r.get("description")))
