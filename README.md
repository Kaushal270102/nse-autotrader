# NSE AutoTrader

A fully automatic trading bot for NSE stocks on Zerodha, with a web dashboard.

- **Intraday:** Opening Range Breakout on 5-minute candles (MIS). Out by 15:10 every day.
- **Swing:** 20-day breakout in an uptrend (CNC), held up to 10 days.
- **Paper mode by default.** Real orders only after you set `mode: live`.

> Educational software, not investment advice. Most traders lose money.
> These strategies are simple starting points, not proven money-makers. Backtest and paper-trade first.

---

## Free paper trading on GitHub (no server)
Two paper bots run on GitHub's computers, each with **₹20,000** of fake money. No setup or cost.
- **2:45 PM bot** (`paper_daily.py`): runs once a day around 2:45 PM. It buys stocks that close above their 20-day high on 1.5× volume.
- **All-day bot** (`paper_allday.py`): runs every 15 minutes from 9:30 to 3:15. It buys the moment a stock first crosses its 20-day high.
- Both follow the same rules: at most 3 stocks and ₹6,500 per stock, about ₹200 risk per trade, a stop at 3× ATR, a target of 2R, and a sale after 20 days. Charges include the ₹16 DP fee on every sale.
- Results go to **[DASHBOARD.md](DASHBOARD.md)** and `docs/index.html`, with both bots side by side.

Backtest at ₹20,000 (Dec 2023 – Nov 2026, realistic portfolio): the 2:45 PM bot made −₹1,637 and the all-day bot −₹394. **Practice only.**

Live trading still needs the server below. SEBI requires a static IP for API orders.

## How a trading day works (live server)

| Time (IST) | What happens |
|---|---|
| Before 9:15 | You open the dashboard on your phone and tap **Login to Zerodha** (required daily by SEBI rules) |
| 9:15–9:30 | Bot records the opening range of each stock |
| 9:30–14:30 | Every 5 min: scans the watchlist. On a breakout it sizes the trade, checks risk rules, buys, and places an exchange stop-loss at once |
| All day | Exits at target. Stop-loss sits at the exchange, so it works even if the bot crashes |
| 15:10 | Closes every intraday position |
| 15:15 | Swing scan. Buys breakouts (CNC) with a GTT that holds both stop and target |

**You never place orders by hand.** Your daily job is the one login tap and a glance at the dashboard.

## Safety rules (in `config.yaml`)

- Max loss per trade decides the quantity (e.g. ₹500 risk, ₹2 stop gives 250 shares)
- Max 25% of capital in one stock
- **Daily loss limit:** after −₹1,500 there are no new trades, and intraday positions are closed
- Max 3 intraday trades a day and max 3 swing positions
- **Pause new trades** and **Exit all intraday** buttons on the dashboard
- Live mode needs real-time Kite data, so it won't trade on delayed prices

---

## Setup (about 1 hour, one time)

### 1. Costs
| Item | Cost |
|---|---|
| Kite Connect (live data + historical candles) | ₹500/month |
| Small cloud server with a static IP (SEBI rule for API orders since 1 Apr 2026) | ~₹450/month |
| Brokerage/charges | normal Zerodha rates |

### 2. Cloud server with a static IP
Use AWS Lightsail in the **Mumbai** region (Ubuntu, smallest plan):
1. Create the instance and **attach a static IP** (free while attached).
2. Under Networking, open **TCP port 8000**.
3. Note the IP, e.g. `13.233.10.20`.

### 3. Kite Connect app
1. Go to https://developers.kite.trade, sign up, and create an app on the **Connect** plan.
2. Set the Redirect URL to `http://YOUR_IP:8000/kite/callback`.
3. In your profile, under **IP Whitelist**, add `YOUR_IP`.
4. Copy the **API key** and **API secret**.

Also: for the bot to *sell* swing holdings, enable **DDPI** in the Zerodha Console. Without it, CNC sells need a manual TPIN each time.

### 4. Install from GitHub
In the Lightsail browser terminal, run:
```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -q && ssh-keyscan github.com >> ~/.ssh/known_hosts 2>/dev/null && cat ~/.ssh/id_ed25519.pub
```
Add the printed key as a **read-only Deploy key** in the repo (Settings → Deploy keys), then run:
```bash
sudo apt-get install -y git && git clone git@github.com:Kaushal270102/nse-autotrader.git && bash nse-autotrader/setup.sh
```
After this, updates pushed to GitHub install themselves every weekday at 08:30.
It asks for your Kite key, secret and a dashboard password. Then it installs everything, starts the bot 24/7, and prints your dashboard link.
Open `http://YOUR_IP:8000` on your phone.

### 5. Fill in holidays
Add this year's NSE trading holidays to `holidays:` in `config.yaml`.

---

## Before you go live

1. **Backtest:** `.venv/bin/python backtest.py intraday` and `... backtest.py swing`.
   If the average R per trade is negative, change the settings. Don't go live.
2. **Paper trade 3–4 weeks** with `mode: paper`. Compare the dashboard results with what really happened in the market.
3. **Go live small:** set `mode: live`, cut `risk_per_trade` to ₹100–200, and restart with `sudo systemctl restart autotrader`.
4. Check every trade against Zerodha Console for the first weeks.

## Backtest results (30 Nov 2026, Nifty 50 stocks, Yahoo data, after est. charges)
| Strategy | Period | Trades | Win rate | P&L (₹1,000 risk/trade) | Worst drawdown |
|---|---|---|---|---|---|
| Swing, original settings | Dec 2023 – Nov 2026 | 648 | 44% | −₹42,098 | −₹76,371 |
| Swing, tuned (3 ATR stop, 2R target, 20 days, Nifty filter) | Dec 2023 – Nov 2026 | 450 | 49% | +₹18,955 | −₹33,236 |
| Intraday ORB (₹500 risk/trade) | last ~55 days | 516 | 47% | +₹1,519 | −₹21,278 |

Verdict: the tuned swing setup is slightly profitable but thin (2024–2026 were each roughly break-even). Intraday is break-even and is switched **off**. Paper-trade before any real money.

## Know the limits
- Paper fills are optimistic. Real fills have slippage, especially on stops.
- A gap down overnight can blow past a swing stop.
- The dashboard uses a password over plain HTTP. For better security, add HTTPS (e.g. Caddy with a free domain) or open it only over an SSH tunnel.
- Run only **one** copy of the bot per Zerodha account.

## Files
```
run.py            start bot + dashboard
backtest.py       test strategies on past data
config.yaml       all your settings
nifty50.txt       watchlist (edit freely)
bot/strategies.py the trading rules
bot/risk.py       sizing + safety checks
bot/engine.py     the trading loop
bot/broker.py     paper + Zerodha order handling
bot/dashboard.py  web page
tests/            offline tests (python -m pytest -q)
```
