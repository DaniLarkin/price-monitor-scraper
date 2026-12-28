import httpx
import pytest
from openpyxl import load_workbook

from monitor.demo_store import serve
from monitor.scraper import Product, Scraper, parse_price
from monitor.tracker import PriceTracker, WebhookNotifier, Alert


@pytest.fixture
def store():
    base, catalog, server = serve()
    yield base, catalog
    server.shutdown()


@pytest.fixture
def tracker(tmp_path):
    return PriceTracker(tmp_path / "t.db", drop_threshold=0.05, targets={"Mechanical Keyboard": 100.0})


@pytest.mark.parametrize("text, expected", [
    ("$1,299.00", 1299.0), ("$49.90", 49.9), ("R$ 1.299,00", 1299.0), ("€ 89,90", 89.9), ("", None), ("Call us", None),
])
def test_parse_price_formats(text, expected):
    assert parse_price(text) == expected


def test_follows_pagination_and_finds_every_product(store):
    base, catalog = store
    urls = Scraper(delay=0).product_urls(f"{base}/products")
    assert len(urls) == len(catalog) == 7  # 3 pages


def test_product_page_parsing(store):
    base, _ = store
    p = Scraper(delay=0).product(f"{base}/product/4k-monitor-27")
    assert (p.name, p.price, p.in_stock) == ('4K Monitor 27"', 389.0, False)


def test_first_run_has_no_alerts_except_targets(store, tracker):
    base, catalog = store
    catalog["mech-keyboard"]["price"] = 95.0
    alerts = tracker.record(Scraper(delay=0).scrape(f"{base}/products"))
    assert [a.kind for a in alerts] == ["below_target"]


def test_detects_every_kind_of_change(store, tracker):
    base, catalog = store
    scraper = Scraper(delay=0)
    tracker.record(scraper.scrape(f"{base}/products"))
    catalog["laptop-pro-14"]["price"] = 1099.0
    catalog["mech-keyboard"]["price"] = 99.0
    catalog["4k-monitor-27"]["stock"] = True
    catalog["webcam-hd"]["stock"] = False
    alerts = tracker.record(scraper.scrape(f"{base}/products"))
    kinds = sorted((a.kind, a.product) for a in alerts)
    assert kinds == sorted([("price_drop", "Laptop Pro 14"), ("price_drop", "Mechanical Keyboard"),
                            ("below_target", "Mechanical Keyboard"), ("back_in_stock", '4K Monitor 27"'),
                            ("out_of_stock", "HD Webcam")])


def test_small_drop_below_threshold_is_ignored(tracker):
    tracker.record([Product("u", "Dock", 160.0, True)])
    assert tracker.record([Product("u", "Dock", 157.0, True)]) == []


def test_price_increase_is_not_an_alert(tracker):
    tracker.record([Product("u", "Dock", 160.0, True)])
    assert tracker.record([Product("u", "Dock", 200.0, True)]) == []


def test_retries_server_errors():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, text="ok")

    scraper = Scraper(httpx.Client(transport=httpx.MockTransport(handler)), delay=0, retries=3)
    assert scraper.get("https://shop.test/") == "ok" and calls["n"] == 3


def test_404_is_not_retried():
    scraper = Scraper(httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404))), delay=0)
    with pytest.raises(httpx.HTTPStatusError):
        scraper.get("https://shop.test/missing")


def test_exports(tmp_path, tracker):
    tracker.record([Product("u1", "A", 10.0, True), Product("u2", "B", 20.0, False)])
    csv_text = tracker.export_csv(tmp_path / "h.csv").read_text()
    assert csv_text.splitlines()[0] == "checked_at,product,price,in_stock,url" and len(csv_text.splitlines()) == 3
    ws = load_workbook(tracker.export_excel(tmp_path / "h.xlsx")).active
    assert ws.max_row == 3 and ws["D3"].value == "no"


def test_webhook_notifier_posts_json():
    sent = []
    client = httpx.Client(transport=httpx.MockTransport(lambda r: sent.append(r.content) or httpx.Response(200)))
    WebhookNotifier("https://hooks.test/x", client).send([Alert("price_drop", "A", "A dropped")])
    assert b"A dropped" in sent[0]
