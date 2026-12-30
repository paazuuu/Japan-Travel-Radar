# 14 — 開発ロードマップ・MVP完了条件

## Stage 0

### ゴール
Docker環境が完成。

### Done
- [x] Git repository
- [x] Docker Compose
- [x] PostgreSQL/PostGIS
- [x] FastAPI
- [x] Next.js
- [x] Health check
- [x] .env管理

## Stage 1

### ゴール
旅行DB完成。

### Done
- [x] Spot
- [x] Restaurant
- [x] Event
- [x] Source
- [x] Region
- [x] PostGIS検索
- [x] Seed data

## Stage 2

### ゴール
自動収集。

### Done
- [x] Collector
- [x] Scheduler
- [x] Normalizer
- [x] Deduplicator
- [x] Validator
- [x] Logs

## Stage 3

### ゴール
AI分析。

### Done
- [x] Summary
- [x] Category
- [x] Tags
- [x] Season
- [x] Food attributes
- [x] Confidence
- [x] Human override

## Stage 4

### ゴール
Trend Radar。

### Done
- [x] Trend score
- [x] Growth
- [x] Ranking
- [x] Category ranking
- [x] Daily update

## Stage 5

### ゴール
Web旅行探索。

### Done
- [x] Dashboard
- [x] Map
- [x] Spot detail
- [x] Ranking
- [x] Search
- [x] Filters

## Stage 6

### ゴール
AI旅行プランナー。

### Done
- [x] Constraint parsing
- [x] Candidate search
- [x] Route
- [x] Budget
- [x] Validation（営業時間・日付・予算・移動時間）
- [x] Saved plan

## Stage 7

### ゴール
中国語コンテンツ。

### Done
- [x] Simplified Chinese
- [x] Xiaohongshu draft
- [x] WeChat article
- [x] Video script
- [x] Human review

## Stage 8

### ゴール
PWA。

### Done
- [x] Mobile UI
- [x] Installable
- [x] Favorites
- [x] Saved plans
- [x] Share

## Stage 9

### ゴール
一般公開。

追加:

- Authentication
- User accounts
- Multi-region
- Recommendation learning
- Analytics
- Billing if needed

## Stage 10

### ゴール
Native App。

React Native/Expo等を検討。

## 残っている項目

仕様（04〜09, 12, 13, 16）と実装を突き合わせた結果。2026-12-25 時点。

### データ
- [x] イベントの継続的な収集（BODIK から自動収集）
- [ ] 大阪府以外のイベント（京都・奈良・兵庫・滋賀・和歌山は、使えるオープンデータがほとんどない）
- [x] 営業時間・料金・写真の収集（自治体の観光施設一覧、OpenStreetMap、Wikidata / Wikimedia Commons）
- [ ] 写真の取得を実サーバーで確認（Wikimedia には連絡先を名乗る必要があり、開発環境からは試していない）
- [ ] 種類ごとの収集頻度（いまは全情報源が同じ間隔）

### 画面
- [x] ランキングの絞り込み（地域・カテゴリ・旅行タイプ・予算）
- [x] ランキングの絞り込みの残り（期間・食・交通手段）、写真向けの種類（絶景・夜景・花など）
- [x] 地図の現在地、地域の絞り込み、距離検索、飲食店の表示、経路への導線
- [x] 予算の情報（自治体の一覧などから収集。料金が公開されていない場所は「不明」のまま）
- [x] 管理画面からの編集（スポット・イベントの公開状態と内容、AI判定の修正）
- [x] 中国語下書きの承認・却下の画面

### プランナー
- [x] 複数日（4泊5日まで）と出発日
- [ ] 旅行タイプ、歩行量、宿（宿のデータがないため、泊まる場所の目安だけを表示）
- [x] 営業時間・定休日の検証（営業時間が分かる場所だけ。分からない場所は件数を表示）
- [x] 料金不明の表示、22時までに帰れる件数への調整、使えない出発地の案内
- [x] 予算に合わせた候補選び
- [x] 「見たいもの」を、テーマ（夜景・紅葉など）、種類（お寺・美術館など）、自由な言葉で指定

### 運用・API
- [x] バックアップの自動実行と復元の確認
- [x] 1つのコマンドでの更新（`scripts/update.sh`）と、動作の点検（`scripts/check.sh`、`/admin`）
- [ ] バックアップを別の機器へ送る仕組み（いまは `BACKUP_DIR` の変更か手動のコピー）
- [ ] `POST /spots`、`DELETE /spots/{id}`、`GET /admin/ai-jobs`

### 行わない
- 課金

## 最初の実装対象

最初は以下だけを完成させる。

```text
関西100スポット
+
50飲食店
+
5情報源
+
AIタグ
+
Trend Score
+
Dashboard
```

これを「最初の実用MVP」とする。
