"""Price history (SQLite), change detection, alerts and exports."""
from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from openpyxl import Workbook

from .scraper import Product


@dataclass
class Alert:
    kind: str  # price_drop | below_target | back_in_stock | out_of_stock
    product: str
    message: str


class Notifier(Protocol):
    def send(self, alerts: list[Alert]) -> None: ...


class ConsoleNotifier:
    def send(self, alerts):
        for a in alerts:
            print(f"   🔔 {a.message}")


class WebhookNotifier:
    """Slack / Discord / Teams / n8n: anything that accepts a JSON POST."""

    def __init__(self, url: str, client=None):
        import httpx
        self.url, self.client = url, client or httpx.Client(timeout=10)

    def send(self, alerts):
        if alerts:
            self.client.post(self.url, json={"text": "\n".join(a.message for a in alerts)}).raise_for_status()


class PriceTracker:
    def __init__(self, db_path: str | Path = "prices.db", drop_threshold: float = 0.05, targets: dict | None = None):
        self.db = sqlite3.connect(db_path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS prices (
            url TEXT, name TEXT, price REAL, in_stock INTEGER, checked_at TEXT)""")
        self.drop_threshold = drop_threshold
        self.targets = targets or {}  # product name -> alert when price <= value

    def last(self, url: str):
        return self.db.execute("SELECT price, in_stock FROM prices WHERE url=? ORDER BY rowid DESC LIMIT 1",
                               (url,)).fetchone()

    def record(self, products: list[Product], now: str | None = None) -> list[Alert]:
        now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
        alerts = []
        for p in products:
            prev = self.last(p.url)
            alerts += self._compare(p, prev)
            self.db.execute("INSERT INTO prices VALUES (?,?,?,?,?)", (p.url, p.name, p.price, int(p.in_stock), now))
        self.db.commit()
        return alerts

    def _compare(self, p: Product, prev) -> list[Alert]:
        alerts = []
        target = self.targets.get(p.name)
        if prev is None:
            if target is not None and p.price is not None and p.price <= target:
                alerts.append(Alert("below_target", p.name, f"{p.name} is ${p.price:,.2f} (your target: ${target:,.2f})"))
            return alerts
        old_price, old_stock = prev
        if p.price is not None and old_price and p.price < old_price:
            drop = (old_price - p.price) / old_price
            if drop >= self.drop_threshold:
                alerts.append(Alert("price_drop", p.name,
                                    f"{p.name}: ${old_price:,.2f} -> ${p.price:,.2f} (-{drop:.0%})"))
            if target is not None and p.price <= target < old_price:
                alerts.append(Alert("below_target", p.name, f"{p.name} reached your target of ${target:,.2f}"))
        if p.in_stock and not old_stock:
            alerts.append(Alert("back_in_stock", p.name, f"{p.name} is back in stock at ${p.price:,.2f}"))
        if not p.in_stock and old_stock:
            alerts.append(Alert("out_of_stock", p.name, f"{p.name} is now out of stock"))
        return alerts

    def history(self):
        return self.db.execute("SELECT checked_at, name, price, in_stock, url FROM prices ORDER BY rowid").fetchall()

    def export_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["checked_at", "product", "price", "in_stock", "url"])
            w.writerows(self.history())
        return Path(path)

    def export_excel(self, path):
        wb = Workbook()
        ws = wb.active
        ws.title = "Price history"
        ws.append(["Checked at", "Product", "Price", "In stock", "URL"])
        for row in self.history():
            ws.append([row[0], row[1], row[2], "yes" if row[3] else "no", row[4]])
        wb.save(path)
        return Path(path)
