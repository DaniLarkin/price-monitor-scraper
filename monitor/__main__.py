"""Usage:
    python -m monitor --demo                          two runs against the local demo store
    python -m monitor --url https://store/products    real store (adjust SELECTORS first)
    WEBHOOK_URL=https://hooks.slack.com/... python -m monitor --url ...
"""
import argparse
import os
import tempfile

from .demo_store import serve
from .scraper import Scraper
from .tracker import ConsoleNotifier, PriceTracker, WebhookNotifier


def run(scraper, tracker, url, notifier, label):
    products = scraper.scrape(url)
    alerts = tracker.record(products)
    print(f"{label}: {len(products)} products checked, {len(alerts)} alerts")
    notifier.send(alerts)
    return alerts


def main():
    parser = argparse.ArgumentParser(description="Monitor product prices and get alerts")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--url")
    parser.add_argument("--db", default="prices.db")
    parser.add_argument("--threshold", type=float, default=0.05, help="minimum drop to alert, e.g. 0.05 = 5%%")
    args = parser.parse_args()
    notifier = WebhookNotifier(os.environ["WEBHOOK_URL"]) if os.getenv("WEBHOOK_URL") else ConsoleNotifier()

    if args.demo:
        base, catalog, server = serve()
        db = os.path.join(tempfile.mkdtemp(), "demo.db")
        tracker = PriceTracker(db, args.threshold, targets={"Mechanical Keyboard": 100.00})
        scraper = Scraper(delay=0)
        print(f"Demo store running at {base}\n")
        run(scraper, tracker, f"{base}/products", notifier, "Day 1")
        catalog["laptop-pro-14"]["price"] = 1099.00             # -15%
        catalog["mech-keyboard"]["price"] = 99.00               # below target
        catalog["4k-monitor-27"]["stock"] = True                # back in stock
        catalog["webcam-hd"]["stock"] = False                   # sold out
        catalog["usb-c-dock"]["price"] = 157.00                 # -1.6%: below threshold, no alert
        print()
        run(scraper, tracker, f"{base}/products", notifier, "Day 2")
        print(f"\nHistory exported: {tracker.export_csv('price_history.csv')}, {tracker.export_excel('price_history.xlsx')}")
        server.shutdown()
        return

    if not args.url:
        parser.error("use --demo or --url")
    tracker = PriceTracker(args.db, args.threshold)
    run(Scraper(), tracker, args.url, notifier, "Check")
    tracker.export_csv("price_history.csv")


if __name__ == "__main__":
    main()
