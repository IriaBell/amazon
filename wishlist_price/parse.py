"""ほしい物リストの HTML からアイテムを取り出す。"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

BASE_URL = "https://www.amazon.co.jp"
_ASIN_RE = re.compile(r"ASIN:([A-Z0-9]{10})")


@dataclass
class Item:
    asin: str
    item_id: str
    title: str
    price: int | None  # 円。価格が出ていない（在庫なし等）は None
    points: int | None = None          # 獲得予定ポイント（商品ページから）
    points_percent: int | None = None  # 同 %

    @property
    def url(self) -> str:
        return f"{BASE_URL}/dp/{self.asin}"


@dataclass
class Page:
    list_name: str | None
    items: list[Item]
    next_url: str | None  # 続きのページ（相対 URL）。最後なら None


def _parse_price(raw: str | None) -> int | None:
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    if math.isinf(value) or math.isnan(value) or value <= 0:
        return None
    return round(value)


def _parse_asin(li) -> str | None:
    params = li.get("data-reposition-action-params")
    if params:
        try:
            external = json.loads(params).get("itemExternalId", "")
        except json.JSONDecodeError:
            external = params
        m = _ASIN_RE.search(external)
        if m:
            return m.group(1)
    link = li.select_one('a[href*="/dp/"]')
    if link:
        m = re.search(r"/dp/([A-Z0-9]{10})", link["href"])
        if m:
            return m.group(1)
    return None


def parse_page(html: str) -> Page:
    soup = BeautifulSoup(html, "html.parser")

    name_el = soup.select_one("#profile-list-name")
    list_name = name_el.get_text(strip=True) if name_el else None

    items: list[Item] = []
    for li in soup.select("li[data-itemid]"):
        item_id = li["data-itemid"]
        asin = _parse_asin(li)
        if not asin:
            continue
        title_el = li.select_one(f"#itemName_{item_id}")
        title = ""
        if title_el:
            title = title_el.get("title") or title_el.get_text(strip=True)
        items.append(Item(asin=asin, item_id=item_id, title=title,
                          price=_parse_price(li.get("data-price"))))

    more = soup.select_one("input.showMoreUrl")
    next_url = more.get("value") if more and more.get("value") else None
    # 最後のページでは「リストの最後」マーカーが出る
    if soup.select_one("#endOfListMarker"):
        next_url = None
    return Page(list_name=list_name, items=items, next_url=next_url)


@dataclass
class Points:
    points: int
    percent: int


_POINTS_RE = re.compile(r"([\d,]+)\s*(?:pt|ポイント)\s*[(（]\s*(\d+)\s*%\s*[)）]")
# Kindle 本 → 物販の順に、獲得ポイントが表示される場所
_POINTS_SELECTORS = (
    "#aip-buybox-display-text",
    "#points_feature_div",
    "#loyalty-points",
    ".loyalty-points",
)


def parse_points(html: str) -> Points | None:
    """商品ページから獲得予定ポイントを取り出す。表示がなければ None。"""
    soup = BeautifulSoup(html, "html.parser")
    for sel in _POINTS_SELECTORS:
        el = soup.select_one(sel)
        if not el:
            continue
        m = _POINTS_RE.search(el.get_text(" ", strip=True))
        if m:
            return Points(points=int(m.group(1).replace(",", "")), percent=int(m.group(2)))
    return None
