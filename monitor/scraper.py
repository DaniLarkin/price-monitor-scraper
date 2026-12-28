"""Polite scraper: follows pagination, parses each product page, retries temporary errors.

To monitor a real store, adjust the CSS selectors in SELECTORS (or create one config per store).
Always check the store's terms of use and robots.txt, and keep the delay between requests.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

SELECTORS = {
    "product_link": "a.product-link",
    "next_page": "a.next",
    "title": "h1.title",
    "price": "p.price",
    "stock": "p.stock",
}


@dataclass
class Product:
    url: str
    name: str
    price: float | None
    in_stock: bool


def parse_price(text: str) -> float | None:
    """'$1,299.00' -> 1299.0 ; 'R$ 1.299,00' -> 1299.0 ; '' -> None"""
    digits = re.sub(r"[^\d,.]", "", text or "")
    if not digits:
        return None
    if re.search(r",\d{2}$", digits):          # Brazilian/European format: 1.299,00
        digits = digits.replace(".", "").replace(",", ".")
    else:                                      # US format: 1,299.00
        digits = digits.replace(",", "")
    return float(digits)


class Scraper:
    def __init__(self, client: httpx.Client | None = None, delay: float = 0.5, retries: int = 2, selectors=None):
        self.client = client or httpx.Client(timeout=15, follow_redirects=True,
                                             headers={"User-Agent": "price-monitor/1.0 (+portfolio project)"})
        self.delay, self.retries = delay, retries
        self.sel = selectors or SELECTORS

    def get(self, url: str) -> str:
        for attempt in range(self.retries + 1):
            r = self.client.get(url)
            if r.status_code < 500 and r.status_code != 429:
                r.raise_for_status()
                time.sleep(self.delay)  # be polite to the server
                return r.text
            time.sleep(self.delay * 2 ** attempt)
        r.raise_for_status()
        return r.text

    def product_urls(self, listing_url: str) -> list[str]:
        urls, page = [], listing_url
        while page:
            soup = BeautifulSoup(self.get(page), "html.parser")
            urls += [urljoin(page, a["href"]) for a in soup.select(self.sel["product_link"])]
            nxt = soup.select_one(self.sel["next_page"])
            page = urljoin(page, nxt["href"]) if nxt else None
        return urls

    def product(self, url: str) -> Product:
        soup = BeautifulSoup(self.get(url), "html.parser")
        text = lambda key: (soup.select_one(self.sel[key]).get_text(strip=True) if soup.select_one(self.sel[key]) else "")
        return Product(url, text("title"), parse_price(text("price")), "out of stock" not in text("stock").lower())

    def scrape(self, listing_url: str) -> list[Product]:
        return [self.product(u) for u in self.product_urls(listing_url)]
