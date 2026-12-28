"""A tiny fake online store served locally, so the scraper can be demoed and tested without hitting real sites.

The catalog is a plain dict: change a price, run the monitor again, and see the alert.
"""
from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PAGE_SIZE = 3

DEFAULT_CATALOG = {
    "laptop-pro-14": {"name": "Laptop Pro 14", "price": 1299.00, "stock": True},
    "noise-cancel-headphones": {"name": "Noise Cancelling Headphones", "price": 249.90, "stock": True},
    "mech-keyboard": {"name": "Mechanical Keyboard", "price": 119.00, "stock": True},
    "4k-monitor-27": {"name": "4K Monitor 27\"", "price": 389.00, "stock": False},
    "usb-c-dock": {"name": "USB-C Dock", "price": 159.50, "stock": True},
    "webcam-hd": {"name": "HD Webcam", "price": 69.99, "stock": True},
    "ergonomic-mouse": {"name": "Ergonomic Mouse", "price": 49.90, "stock": True},
}


def money(value: float) -> str:
    return f"${value:,.2f}"


class StoreHandler(BaseHTTPRequestHandler):
    catalog: dict = DEFAULT_CATALOG

    def log_message(self, *args):
        pass

    def _send(self, html: str, status: int = 200):
        body = f"<!DOCTYPE html><html><body>{html}</body></html>".encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/products":
            page = int(parse_qs(url.query).get("page", ["1"])[0])
            slugs = list(self.catalog)[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
            cards = "".join(
                f'<div class="product-card"><a class="product-link" href="/product/{s}">{self.catalog[s]["name"]}</a>'
                f'<span class="price">{money(self.catalog[s]["price"])}</span></div>' for s in slugs)
            nxt = f'<a class="next" href="/products?page={page + 1}">Next</a>' if page * PAGE_SIZE < len(self.catalog) else ""
            return self._send(f"<h1>Products</h1>{cards}{nxt}")
        if url.path.startswith("/product/"):
            slug = url.path.split("/")[-1]
            p = self.catalog.get(slug)
            if not p:
                return self._send("<h1>Not found</h1>", 404)
            stock = '<p class="stock in">In stock</p>' if p["stock"] else '<p class="stock out">Out of stock</p>'
            return self._send(f'<h1 class="title">{p["name"]}</h1><p class="price">{money(p["price"])}</p>{stock}'
                              f'<p class="sku">SKU: {slug}</p>')
        self._send("<h1>Not found</h1>", 404)


def serve(catalog: dict | None = None):
    """Starts the store in a background thread. Returns (base_url, catalog, server)."""
    catalog = {k: dict(v) for k, v in (catalog or DEFAULT_CATALOG).items()}
    handler = type("Handler", (StoreHandler,), {"catalog": catalog})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}", catalog, server
