"""前回比・過去最安を計算して表示用の行を作る。"""

from __future__ import annotations

from dataclasses import dataclass

from .parse import Item
from .store import History


@dataclass
class Row:
    item: Item
    history: History

    @property
    def change(self) -> int | None:
        if self.item.price is None or self.history.previous is None:
            return None
        return self.item.price - self.history.previous

    @property
    def is_drop(self) -> bool:
        return (self.change or 0) < 0

    @property
    def is_record_low(self) -> bool:
        low = self.history.lowest
        return self.item.price is not None and low is not None and self.item.price < low

    @property
    def is_new(self) -> bool:
        return self.history.previous is None and self.history.lowest is None and self.history.highest is None

    def format(self) -> str:
        price = "価格なし" if self.item.price is None else f"¥{self.item.price:,}"
        if self.is_new:
            mark, note = "＋", "（新規）"
        elif self.change is None:
            mark, note = "・", ""
        elif self.change < 0:
            pct = self.change / self.history.previous * 100
            mark, note = "↓", f"（前回 ¥{self.history.previous:,}, {pct:.0f}%）"
        elif self.change > 0:
            pct = self.change / self.history.previous * 100
            mark, note = "↑", f"（前回 ¥{self.history.previous:,}, +{pct:.0f}%）"
        else:
            mark, note = "・", ""
        if self.is_record_low:
            note += " 過去最安!"
        if self.item.points_percent:
            note += f" [{self.item.points}pt/{self.item.points_percent}%]"
        return f"{mark} {price:>8}{note}  {self.item.title}"


def build_rows(items: list[Item], histories: dict[str, History]) -> list[Row]:
    rows = [Row(it, histories[it.asin]) for it in items]
    # 値下がり（下げ幅の大きい順）→ 値上がり → その他
    def key(r: Row):
        if r.is_drop:
            return (0, r.change)
        if (r.change or 0) > 0:
            return (1, -r.change)
        return (2, 0)
    return sorted(rows, key=key)
