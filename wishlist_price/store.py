"""価格履歴を SQLite に保存する。"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .parse import Item

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    asin  TEXT PRIMARY KEY,
    title TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS price_history (
    asin       TEXT NOT NULL REFERENCES items(asin),
    price      INTEGER,          -- NULL は価格表示なし
    fetched_at TEXT NOT NULL     -- ISO 8601 (UTC)
);
CREATE INDEX IF NOT EXISTS idx_history_asin ON price_history(asin, fetched_at);
CREATE TABLE IF NOT EXISTS alerts (
    asin        TEXT NOT NULL,
    key         TEXT NOT NULL,   -- 同じ内容で二重通知しないためのキー
    notified_at TEXT NOT NULL,
    PRIMARY KEY (asin, key)
);
"""


@dataclass
class History:
    previous: int | None   # 前回記録した価格
    lowest: int | None     # 今回より前の最安値
    highest: int | None    # 今回より前の最高値（値下がり率の基準）


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(price_history)")}
        for col in ("points", "points_percent"):
            if col not in cols:
                self.conn.execute(f"ALTER TABLE price_history ADD COLUMN {col} INTEGER")

    def history(self, asin: str) -> History:
        prev = self.conn.execute(
            "SELECT price FROM price_history WHERE asin = ? "
            "ORDER BY fetched_at DESC LIMIT 1", (asin,)).fetchone()
        low, high = self.conn.execute(
            "SELECT MIN(price), MAX(price) FROM price_history WHERE asin = ?", (asin,)).fetchone()
        return History(previous=prev[0] if prev else None, lowest=low, highest=high)

    def record(self, items: list[Item], when: datetime | None = None) -> None:
        ts = when.isoformat(timespec="seconds") if when else _now()
        with self.conn:
            for it in items:
                self.conn.execute(
                    "INSERT INTO items(asin, title) VALUES(?, ?) "
                    "ON CONFLICT(asin) DO UPDATE SET title = excluded.title",
                    (it.asin, it.title))
                self.conn.execute(
                    "INSERT INTO price_history(asin, price, points, points_percent, fetched_at) "
                    "VALUES(?, ?, ?, ?, ?)",
                    (it.asin, it.price, it.points, it.points_percent, ts))

    def already_alerted(self, asin: str, key: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM alerts WHERE asin = ? AND key = ?", (asin, key)).fetchone() is not None

    def mark_alerted(self, asin: str, key: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO alerts(asin, key, notified_at) VALUES(?, ?, ?)",
                (asin, key, _now()))

    def close(self) -> None:
        self.conn.close()
