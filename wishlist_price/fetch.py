"""ほしい物リストのページを取得する。"""

from __future__ import annotations

import re
import time

import requests

import sys

from .parse import BASE_URL, Item, parse_page, parse_points

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept-Language": "ja-JP,ja;q=0.9",
}
# 海外 IP からでも円表示にする
COOKIES = {"i18n-prefs": "JPY", "lc-acbjp": "ja_JP"}

_LIST_ID_RE = re.compile(r"/wishlist/(?:ls|lists?)/([A-Z0-9]+)", re.I)


def list_id_from(url_or_id: str) -> str:
    m = _LIST_ID_RE.search(url_or_id)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Z0-9]+", url_or_id, re.I):
        return url_or_id
    raise ValueError(f"ほしい物リストの URL / ID ではありません: {url_or_id}")


class BlockedError(RuntimeError):
    pass


def new_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    session.cookies.update(COOKIES)
    return session


def _get(session: requests.Session, url: str) -> str:
    resp = session.get(url, timeout=30)
    resp.raise_for_status()
    if "captcha" in resp.url.lower() or "/errors/validateCaptcha" in resp.text:
        raise BlockedError("Amazon にロボット確認を求められました。時間をおいて再実行してください。")
    return resp.text


def fetch_wishlist(url_or_id: str, *, delay: float = 3.0, max_pages: int = 50,
                   session: requests.Session | None = None) -> tuple[str | None, list[Item]]:
    """リスト名と全アイテムを返す。ページ間で delay 秒待つ。"""
    list_id = list_id_from(url_or_id)
    session = session or new_session()

    url = f"{BASE_URL}/hz/wishlist/ls/{list_id}"
    list_name = None
    items: list[Item] = []
    seen: set[str] = set()
    for page_no in range(max_pages):
        if page_no:
            time.sleep(delay)
        page = parse_page(_get(session, url))
        list_name = list_name or page.list_name
        for item in page.items:
            if item.item_id not in seen:
                seen.add(item.item_id)
                items.append(item)
        if not page.next_url or not page.items:
            break
        url = BASE_URL + page.next_url
    return list_name, items


def fetch_points(items: list[Item], *, delay: float = 3.0,
                 session: requests.Session | None = None) -> None:
    """各商品ページを開いて獲得予定ポイントを items に書き込む。

    途中でブロックされたら、それ以降は取得をやめる（価格チェックは続ける）。
    """
    session = session or new_session()
    for i, item in enumerate(items):
        if item.price is None:
            continue
        time.sleep(delay)
        try:
            pts = parse_points(_get(session, item.url))
        except BlockedError as e:
            print(f"ポイント取得を中断: {e}（{i}/{len(items)} 件取得済み）", file=sys.stderr)
            return
        except requests.RequestException as e:
            print(f"ポイント取得失敗 {item.asin}: {e}", file=sys.stderr)
            continue
        if pts:
            item.points, item.points_percent = pts.points, pts.percent
