# amazon
アマゾンの価格チェック

公開している Amazon.co.jp のほしい物リストの価格を記録し、セールを通知します。

- **30%以上の値下がり**（これまで記録した最高値と比べて）
- **30%以上のポイント還元**（商品ページの「獲得予定ポイント」）

のどちらかに当てはまる商品を通知します。同じ価格・ポイントの商品は二度通知しません。

## 使い方

```sh
pip install -r requirements.txt
python main.py https://www.amazon.co.jp/hz/wishlist/ls/1D47DVCR62O9I
```

Discord / Slack に通知する場合は Webhook URL を渡します。

```sh
WEBHOOK_URL=https://discord.com/api/webhooks/... python main.py <リストのURL>
```

| オプション | 内容 |
|---|---|
| `--drop 30` | 通知する値下がり率（%） |
| `--points 30` | 通知するポイント還元率（%） |
| `--no-points` | 商品ページを開かない（速いがポイントは調べない） |
| `--all` | 全商品の価格一覧も表示 |
| `--db data/prices.db` | 価格履歴（SQLite）の保存先 |
| `--delay 3` | ページ取得の間隔（秒） |

| `--summary` | 通知がない日や取得失敗も Webhook に送る |

終了コードは、新しい通知があれば `1`、なければ `0`、取得失敗は `2`。

## 毎日自動で実行する（GitHub Actions）

`.github/workflows/daily.yml` が毎日 9:00（日本時間）に実行し、結果を Discord に送ります。

1. Discord のチャンネル設定 →「連携サービス」→「ウェブフック」で Webhook URL をコピー
2. GitHub のリポジトリ →「Settings」→「Secrets and variables」→「Actions」で、Secret `DISCORD_WEBHOOK_URL` に貼り付け
3. 別のリストを調べる場合は、同じ画面の Variables に `WISHLIST_URL` を追加
4. 「Actions」タブ →「毎日の価格チェック」→「Run workflow」で手動実行して動作を確認

Secret `DISCORD_WEBHOOK_URL` が登録されていないと、実行は最初のステップでエラーになります。

価格履歴はリポジトリにはコミットせず、Actions のキャッシュで次回に引き継ぎます。7 日以上実行しないとキャッシュが消え、履歴は最初からになります。

## 注意

- 値下がりは「このツールで記録した最高値」との比較なので、何回か実行して履歴がたまってから判定が効き始めます。
- 公開ページを読み取る仕組みです。Amazon に負担をかけないよう、実行は 1 日数回程度にしてください。
- 海外のサーバーから実行しても円で取得するよう Cookie を設定しています。

## テスト

```sh
python -m pytest tests
```
