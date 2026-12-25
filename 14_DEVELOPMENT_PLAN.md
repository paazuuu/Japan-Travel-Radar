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
- [ ] Validation（一部のみ。下記参照）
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
- [ ] 見本データの件数（スポット52/100、飲食店12/50）と写真（0件）。OSM / Wikidata の収集で補う設計だが、実ネットワークでの件数は未確認
- [ ] 種類ごとの収集頻度（いまは全情報源が同じ間隔）

### 画面
- [x] ランキングの絞り込み（地域・カテゴリ・旅行タイプ・予算）
- [ ] ランキングの絞り込みの残り（期間・食・交通手段）、写真向けの種類（絶景・夜景・花など）
- [x] 地図の現在地、地域の絞り込み、距離検索、飲食店の表示、経路への導線
- [ ] 予算の情報（見本では52件中24件だけ。OSM / Wikidata からの収集分には予算がない）
- [x] 管理画面からの編集（スポット・イベントの公開状態と内容、AI判定の修正）
- [x] 中国語下書きの承認・却下の画面

### プランナー
- [ ] 複数日（いまは日帰りだけ。`days` に2以上を指定するとエラー）、日付、旅行タイプ、宿泊、歩行量
- [ ] 営業時間・日付の検証（営業時間のデータ自体がない）
- [x] 料金不明の表示、22時までに帰れる件数への調整、使えない出発地の案内
- [ ] 予算に合わせた候補選び（いまは超過の表示のみ）

### 運用・API
- [x] バックアップの自動実行と復元の確認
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
