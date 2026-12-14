"""しきい値（値下がり率・ポイント還元率）を超えた商品を通知する。"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass

from .parse import Item
from .store import History, Store


@dataclass
class Alert:
    item: Item
    reasons: list[str]
    key: str  # 二重通知防止キー（価格・ポイントが変われば再通知）

    def format(self) -> str:
        price = f"¥{self.item.price:,}" if self.item.price is not None else "価格なし"
        return f"【{' / '.join(self.reasons)}】{price}  {self.item.title}\n{self.item.url}"


def find_alerts(items: list[Item], histories: dict[str, History], *,
                drop_pct: float = 30, points_pct: float = 30) -> list[Alert]:
    """値下がり率は「これまで記録した最高値」比で計算する。"""
    alerts = []
    for it in items:
        if it.price is None:
            continue
        reasons, keys = [], []
        high = histories[it.asin].highest
        if high and it.price < high:
            pct = (high - it.price) / high * 100
            if pct >= drop_pct:
                reasons.append(f"{pct:.0f}%値下がり（¥{high:,}→¥{it.price:,}）")
                keys.append(f"drop:{it.price}")
        if it.points_percent is not None and it.points_percent >= points_pct:
            reasons.append(f"{it.points_percent}%ポイント（{it.points:,}pt）")
            keys.append(f"points:{it.price}:{it.points}")
        if reasons:
            alerts.append(Alert(it, reasons, "|".join(keys)))
    return alerts


def new_alerts(alerts: list[Alert], store: Store) -> list[Alert]:
    """まだ通知していないものだけ返す。"""
    return [a for a in alerts if not store.already_alerted(a.item.asin, a.key)]


def send_webhook(url: str, alerts: list[Alert], header: str = "🛒 ほしい物リスト セール通知") -> None:
    """Discord / Slack 互換の Webhook に送る（2000 文字ごとに分割）。"""
    chunks, cur = [], header + "\n"
    for a in alerts:
        text = a.format() + "\n\n"
        if len(cur) + len(text) > 1900:
            chunks.append(cur)
            cur = ""
        cur += text
    chunks.append(cur)
    for body in chunks:
        post_webhook(url, body)


def post_webhook(url: str, body: str) -> None:
    """Webhook にテキストを 1 件送る。"""
    data = json.dumps({"content": body, "text": body}).encode()
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json", "User-Agent": "wishlist-price-checker"})
    urllib.request.urlopen(req, timeout=30).close()
