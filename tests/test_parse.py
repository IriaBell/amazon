from pathlib import Path

from wishlist_price.fetch import list_id_from
from wishlist_price.parse import Item, parse_page
from wishlist_price.report import build_rows
from wishlist_price.store import Store

FIXTURE = Path(__file__).parent / "fixtures" / "wishlist_page.html"


def test_parse_fixture():
    page = parse_page(FIXTURE.read_text())
    assert page.list_name == "kindle"
    assert len(page.items) == 10
    first = page.items[0]
    assert first.asin == "B0HQY44MQP"
    assert first.title.startswith("COSMOS")
    assert first.price == 759
    assert all(len(it.asin) == 10 for it in page.items)
    assert page.next_url.startswith("/hz/wishlist/slv/items?")


def test_missing_price_is_none():
    html = ('<li data-itemid="X1" data-price="-Infinity" '
            'data-reposition-action-params=\'{"itemExternalId":"ASIN:B000000001|A1"}\'>'
            '<a id="itemName_X1" title="t"></a></li>')
    assert parse_page(html).items[0].price is None


def test_list_id_from():
    assert list_id_from("https://www.amazon.jp/hz/wishlist/ls/1D47DVCR62O9I?ref_=wl_share") == "1D47DVCR62O9I"
    assert list_id_from("1D47DVCR62O9I") == "1D47DVCR62O9I"


def test_history_and_report(tmp_path):
    store = Store(tmp_path / "p.db")
    a = Item("B000000001", "1", "A", 700)
    b = Item("B000000002", "2", "B", 500)
    store.record([a, b])
    a2 = Item("B000000001", "1", "A", 660)
    b2 = Item("B000000002", "2", "B", 550)
    rows = build_rows([b2, a2], {i.asin: store.history(i.asin) for i in (a2, b2)})
    assert rows[0].item.asin == "B000000001"
    assert rows[0].is_drop and rows[0].is_record_low
    assert "↓" in rows[0].format() and "過去最安" in rows[0].format()
    assert not rows[1].is_drop
