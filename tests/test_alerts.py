from wishlist_price.alerts import find_alerts, new_alerts
from wishlist_price.parse import Item, parse_points
from wishlist_price.store import History, Store

KINDLE_POINTS_HTML = """
<table class="a-normal"><tr id="Ebooks-desktop-KINDLE_ALC-prices" class="celwidget ebooks-aip-points-label">
<td><span> 獲得予定ポイント: </span></td>
<td><span id="aip-buybox-display-text" class="a-color-price a-text-bold"> +228 pt (30%) </span></td>
</tr></table>
"""


def test_parse_points_kindle():
    p = parse_points(KINDLE_POINTS_HTML)
    assert (p.points, p.percent) == (228, 30)


def test_parse_points_missing():
    assert parse_points("<html></html>") is None


def _hist(high):
    return History(previous=high, lowest=high, highest=high)


def test_find_alerts_thresholds():
    items = [
        Item("A000000001", "1", "drop30", 700),                        # 1000→700 = 30%
        Item("A000000002", "2", "drop29", 710),                        # 29%
        Item("A000000003", "3", "points30", 759, points=228, points_percent=30),
        Item("A000000004", "4", "points29", 759, points=220, points_percent=29),
        Item("A000000005", "5", "new", 500),                           # 履歴なし
    ]
    hist = {i.asin: _hist(1000) for i in items[:2]}
    hist |= {i.asin: _hist(759) for i in items[2:4]}
    hist["A000000005"] = History(None, None, None)
    got = {a.item.title for a in find_alerts(items, hist)}
    assert got == {"drop30", "points30"}


def test_alert_dedupe(tmp_path):
    store = Store(tmp_path / "p.db")
    it = Item("A000000001", "1", "x", 700)
    alerts = find_alerts([it], {it.asin: _hist(1000)})
    assert len(new_alerts(alerts, store)) == 1
    store.mark_alerted(it.asin, alerts[0].key)
    assert new_alerts(alerts, store) == []
    # さらに値下がりしたら再通知
    it2 = Item("A000000001", "1", "x", 600)
    assert len(new_alerts(find_alerts([it2], {it.asin: _hist(1000)}), store)) == 1


def test_main_summary_sends_when_no_alerts(tmp_path, monkeypatch):
    """--summary なら通知がない日も Webhook に結果を送る。"""
    import main
    from wishlist_price.parse import Item

    sent = []
    monkeypatch.setattr(main, "new_session", lambda: None)
    monkeypatch.setattr(main, "fetch_wishlist", lambda *a, **k: (
        "テスト", [Item(asin="A1", item_id="I1", title="本", price=1000)]))
    monkeypatch.setattr(main, "post_webhook", lambda url, body: sent.append(body))
    db = str(tmp_path / "p.db")

    assert main.main(["X", "--db", db, "--no-points", "--webhook", "http://hook"]) == 0
    assert sent == []  # --summary なしなら送らない
    assert main.main(["X", "--db", db, "--no-points", "--webhook", "http://hook", "--summary"]) == 0
    assert len(sent) == 1 and "1 件をチェック" in sent[0]


def test_main_summary_reports_fetch_failure(tmp_path, monkeypatch):
    import main

    sent = []
    monkeypatch.setattr(main, "new_session", lambda: None)
    monkeypatch.setattr(main, "fetch_wishlist", lambda *a, **k: ("", []))
    monkeypatch.setattr(main, "post_webhook", lambda url, body: sent.append(body))
    assert main.main(["X", "--db", str(tmp_path / "p.db"), "--webhook", "http://hook", "--summary"]) == 2
    assert len(sent) == 1 and "失敗" in sent[0]
