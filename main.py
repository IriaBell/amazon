"""Amazon ほしい物リストの価格をチェックして記録し、セールを通知する。

使い方:
    python main.py https://www.amazon.co.jp/hz/wishlist/ls/XXXXXXXX
    WEBHOOK_URL=https://discord.com/api/webhooks/... python main.py <URL>
"""

from __future__ import annotations

import argparse
import os
import sys

from wishlist_price.alerts import find_alerts, new_alerts, post_webhook, send_webhook
from wishlist_price.fetch import fetch_points, fetch_wishlist, new_session
from wishlist_price.report import build_rows
from wishlist_price.store import Store


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Amazon ほしい物リストの価格チェッカー")
    ap.add_argument("wishlist", help="ほしい物リストの URL または ID")
    ap.add_argument("--db", default="data/prices.db", help="価格履歴の保存先 (default: %(default)s)")
    ap.add_argument("--delay", type=float, default=3.0, help="ページ取得の間隔（秒）")
    ap.add_argument("--drop", type=float, default=30, help="通知する値下がり率%%（最高値比, default: %(default)s）")
    ap.add_argument("--points", type=float, default=30, help="通知するポイント還元率%% (default: %(default)s)")
    ap.add_argument("--no-points", action="store_true", help="商品ページを開かない（ポイントを調べない）")
    ap.add_argument("--webhook", default=os.environ.get("WEBHOOK_URL"),
                    help="通知先の Discord/Slack Webhook URL（環境変数 WEBHOOK_URL でも可）")
    ap.add_argument("--all", action="store_true", help="全商品の一覧も表示する")
    ap.add_argument("--summary", action="store_true",
                    help="通知がない日や取得に失敗した日も Webhook に結果を送る")
    args = ap.parse_args(argv)

    session = new_session()
    list_name, items = fetch_wishlist(args.wishlist, delay=args.delay, session=session)
    if not items:
        print("アイテムが取得できませんでした（リストが非公開か、ページ構成が変わった可能性があります）。",
              file=sys.stderr)
        if args.webhook and args.summary:
            post_webhook(args.webhook, "⚠️ ほしい物リストの取得に失敗しました"
                         "（リストが非公開か、Amazon にブロックされた可能性があります）。")
        return 2
    if not args.no_points:
        print(f"{len(items)} 件の商品ページからポイントを取得中…（約 {len(items) * args.delay / 60:.0f} 分）",
              file=sys.stderr)
        fetch_points(items, delay=args.delay, session=session)

    store = Store(args.db)
    try:
        histories = {it.asin: store.history(it.asin) for it in items}
        rows = build_rows(items, histories)
        alerts = new_alerts(find_alerts(items, histories, drop_pct=args.drop,
                                        points_pct=args.points), store)
        store.record(items)

        drops = [r for r in rows if r.is_drop]
        print(f"リスト「{list_name or '?'}」: {len(items)} 件 / 前回から値下がり {len(drops)} 件 / "
              f"通知 {len(alerts)} 件")
        for r in (rows if args.all else drops):
            print(r.format())
        summary = (f"🛒 ほしい物リスト「{list_name or '?'}」: {len(items)} 件をチェック / "
                   f"前回から値下がり {len(drops)} 件 / 新しいセール {len(alerts)} 件")
        if alerts:
            print("\n=== 通知 ===")
            for a in alerts:
                print(a.format())
            if args.webhook:
                if args.summary:
                    send_webhook(args.webhook, alerts, header=summary)
                else:
                    send_webhook(args.webhook, alerts)
                print("Webhook に送信しました。", file=sys.stderr)
        elif args.webhook and args.summary:
            post_webhook(args.webhook, summary)
            print("Webhook に送信しました。", file=sys.stderr)
        for a in alerts:
            store.mark_alerted(a.item.asin, a.key)
    finally:
        store.close()
    # 新しい通知があれば 1（他のスクリプトから使えるように）
    return 1 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
