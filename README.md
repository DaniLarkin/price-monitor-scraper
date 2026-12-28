# 🏷️ Price Monitor Scraper: track competitor prices and get alerts

A polite web scraper that checks product prices and stock on an online store, keeps the **price history**,
and sends **alerts** when a price drops, hits your target, or a product goes in or out of stock.
History can be exported to CSV or Excel.

![CI](../../actions/workflows/ci.yml/badge.svg)

![Demo](docs/demo.gif)

*Demo of the project running. Full-quality video: [docs/demo.mp4](docs/demo.mp4)*

## Demo (runs against a local fake store, no real site involved)

```bash
pip install -r requirements.txt
python -m monitor --demo
```

```
Day 1: 7 products checked, 0 alerts

Day 2: 7 products checked, 5 alerts
   🔔 Laptop Pro 14: $1,299.00 -> $1,099.00 (-15%)
   🔔 Mechanical Keyboard: $119.00 -> $99.00 (-17%)
   🔔 Mechanical Keyboard reached your target of $100.00
   🔔 4K Monitor 27" is back in stock at $389.00
   🔔 HD Webcam is now out of stock

History exported: price_history.csv, price_history.xlsx
```

The demo starts a small store with pagination, scrapes it, changes some prices and stock, and scrapes again.
A 1.6% change on another product is correctly ignored (below the 5% threshold).

## Features

- Follows **pagination** and visits every product page
- Parses prices in **US and Brazilian/European formats** (`$1,299.00`, `R$ 1.299,00`, `€ 89,90`)
- **Price history** in SQLite; export to **CSV** and **Excel**
- Alerts: price drop above a threshold, target price reached, back in stock, out of stock
- Alerts to the console or any **webhook** (Slack, Discord, Teams, n8n): `WEBHOOK_URL=...`
- Polite by design: delay between requests, retries with backoff on 5xx/429, no retries on 404, identified User-Agent

## Using it on a real store

1. Check the store's terms of use and `robots.txt`.
2. Adjust the CSS selectors in `monitor/scraper.py` (`SELECTORS`) to the store's HTML.
3. Run it on a schedule (cron, GitHub Actions, n8n):

```bash
WEBHOOK_URL=https://hooks.slack.com/... python -m monitor --url https://store.example/products --threshold 0.05
```

For sites that render prices with JavaScript, swap `httpx` for Playwright in `Scraper.get`; the rest stays the same.

## Tests

```bash
pytest -q
```

16 tests cover price parsing, pagination, product pages, every alert type, the threshold, retries (and no
retries on 404), CSV/Excel exports and the webhook. The tests run against the local store, never a real site.

## Stack

Python · httpx · BeautifulSoup · SQLite · openpyxl · pytest · GitHub Actions

---
Built by **Danielli Larkin**: QA & AI Engineer focused on automation.
