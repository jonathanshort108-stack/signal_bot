import io, time, requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TOKEN = "YAHAN_BOTFATHER_KA_TOKEN"
INTERVAL = "15m"
# Gold ke liye PAXG (gold token) ka price use hota hai, spot XAUUSD se thoda alag
SYMBOLS = {"/btc": ("BTCUSDT", "BTC"), "/eth": ("ETHUSDT", "ETH"), "/gold": ("PAXGUSDT", "GOLD (PAXG)")}
API = f"https://api.telegram.org/bot{TOKEN}"

def candles(sym):
    r = requests.get("https://data-api.binance.vision/api/v3/klines",
                     params={"symbol": sym, "interval": INTERVAL, "limit": 600}, timeout=20)
    r.raise_for_status()
    # aakhri candle abhi band nahi hui, isliye hata do
    return [(float(k[1]), float(k[2]), float(k[3]), float(k[4]), k[0]) for k in r.json()[:-1]]

def ema(v, n):
    out, a = [v[0]], 2 / (n + 1)
    for x in v[1:]:
        out.append(out[-1] + a * (x - out[-1]))
    return out

def rsi_atr(c, n=14):
    rsi, atr = [50], [c[0][1] - c[0][2]]
    up = dn = 0
    for i in range(1, len(c)):
        d = c[i][3] - c[i-1][3]
        up += (max(d, 0) - up) / n
        dn += (max(-d, 0) - dn) / n
        rsi.append(100 - 100 / (1 + up / dn) if dn else 100)
        pc = c[i-1][3]
        tr = max(c[i][1] - c[i][2], abs(c[i][1] - pc), abs(c[i][2] - pc))
        atr.append(atr[-1] + (tr - atr[-1]) / n)
    return rsi, atr

def analyze(c):
    close = [x[3] for x in c]
    f, s, t = ema(close, 9), ema(close, 21), ema(close, 200)
    rsi, atr = rsi_atr(c)
    signals, trade = [], None
    for i in range(200, len(c)):
        high, low = c[i][1], c[i][2]
        if trade:
            d, _, sl, tp, _ = trade
            if (d == "BUY" and (low <= sl or high >= tp)) or (d == "SELL" and (high >= sl or low <= tp)):
                trade = None
        if trade:
            continue
        p, risk = close[i], 1.5 * atr[i]
        if f[i-1] <= s[i-1] and f[i] > s[i] and p > t[i] and rsi[i] > 50:
            trade = ("BUY", p, p - risk, p + 2 * risk, i)
        elif f[i-1] >= s[i-1] and f[i] < s[i] and p < t[i] and rsi[i] < 50:
            trade = ("SELL", p, p + risk, p - 2 * risk, i)
        else:
            continue
        signals.append(trade)
    return f, s, t, signals, trade

def chart(c, name, show=100):
    f, s, t, signals, trade = analyze(c)
    start = len(c) - show
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(9, 6), dpi=130)
    for x, (o, h, l, cl, _) in enumerate(c[start:]):
        col = "#26a69a" if cl >= o else "#ef5350"
        ax.vlines(x, l, h, color=col, linewidth=0.8)
        ax.bar(x, abs(cl - o), bottom=min(o, cl), color=col, width=0.7)
    for line, col, label in ((f, "cyan", "EMA 9"), (s, "orange", "EMA 21"), (t, "gray", "EMA 200")):
        ax.plot(line[start:], color=col, linewidth=1.2, label=label)
    for d, price, _, _, i in signals:
        if i >= start:
            buy = d == "BUY"
            ax.scatter(i - start, c[i][2] if buy else c[i][1], marker="^" if buy else "v",
                       s=150, color="lime" if buy else "red", zorder=5)
    text = f"{name} {INTERVAL} | Price: {c[-1][3]:.2f}\n"
    if trade:
        d, entry, sl, tp, _ = trade
        for v, col, label in ((entry, "white", "Entry"), (sl, "red", "SL"), (tp, "lime", "TP")):
            ax.axhline(v, color=col, linestyle="--", linewidth=1)
            ax.text(show + 1, v, f"{label} {v:.2f}", color=col, va="center", fontsize=8)
        text += f"Active: {d}\nEntry: {entry:.2f}\nSL: {sl:.2f}\nTP: {tp:.2f}"
    else:
        text += "Abhi koi active signal nahi, WAIT"
    ax.set_title(f"{name}  {INTERVAL}")
    ax.set_xlim(-1, show + 14)
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.15)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf, text

def send_text(chat, text):
    requests.post(f"{API}/sendMessage", data={"chat_id": chat, "text": text}, timeout=20)

def send_chart(chat, sym, name, c):
    img, text = chart(c, name)
    requests.post(f"{API}/sendPhoto", data={"chat_id": chat, "caption": text},
                  files={"photo": ("chart.png", img)}, timeout=60)

def main():
    offset, subs, sent, last_check = 0, set(), {}, 0
    print("Bot chalu hai...")
    while True:
        try:
            r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 20}, timeout=30).json()
            if not r.get("ok"):
                print("Telegram error:", r.get("description"))
                time.sleep(10)
                continue
            for u in r["result"]:
                offset = u["update_id"] + 1
                msg = u.get("message", {})
                cmd = msg.get("text", "").split("@")[0].lower().strip()
                if not cmd:
                    continue
                chat = msg["chat"]["id"]
                if cmd in SYMBOLS:
                    sym, name = SYMBOLS[cmd]
                    send_chart(chat, sym, name, candles(sym))
                elif cmd == "/auto":
                    subs.add(chat)
                    send_text(chat, "Auto alert ON. Band karne ke liye /stop")
                elif cmd == "/stop":
                    subs.discard(chat)
                    send_text(chat, "Auto alert OFF")
                else:
                    send_text(chat, "Commands: /btc /eth /gold /auto /stop")
            if subs and time.time() - last_check > 60:
                last_check = time.time()
                for sym, name in SYMBOLS.values():
                    c = candles(sym)
                    trade = analyze(c)[4]
                    # sirf abhi abhi band hui candle ka signal
                    if trade and trade[4] == len(c) - 1 and sent.get(sym) != c[-1][4]:
                        sent[sym] = c[-1][4]
                        for chat in subs:
                            send_chart(chat, sym, name, c)
        except Exception as e:
            print("Error:", type(e).__name__)
            time.sleep(5)

if __name__ == "__main__":
    main()
