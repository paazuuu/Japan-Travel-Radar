# 13 — Backend API仕様

## Base

```text
/api/v1
```

## Health

```http
GET /health
```

## Spots

```http
GET /spots
GET /spots/{id}
POST /spots
PATCH /spots/{id}
DELETE /spots/{id}
```

## Search

```http
GET /search?q=京都
GET /search?q=紅葉&category=nature&limit=20
```

- `%` や `_` は記号そのものとして扱う。全角英数・半角カナは通常の表記に揃えてから検索。
- `pg_trgm` のトライグラム類似度で検索（誤字・表記ゆれに強い。例: `有馬温線` → 有馬温泉）。
- 対象: `name` / `name_en` / `description` / AIタグ（完全一致）。
- 関連度順に返す（名前の部分一致・AIタグ一致を加点）。結果はAI要約・タグ付き。

## Similar（似たスポット）

```http
GET /spots/{id}/similar?limit=6
```

- コンテンツベース推薦: 共通AIタグ（×3）＋共通旅行タイプ（×1）＋同カテゴリ（+2）＋近さ（〜100km で最大 +1）。
- 自分自身は含まない。存在しない `id` は `404`。

## Map pins（地図用）

```http
GET /spots/pins?category=onsen&limit=5000
```

- 絞り込みはランキングと共通（下記）。飲食店は `GET /restaurants/pins?prefecture=27`。
- 位置情報のある公開スポットを、マーカーに必要な項目（id / name / category / lat / lng / trend_score）だけでスコア順に返す。

## キャッシュとレート制限

- 公開データの GET（spots / restaurants / search / rankings / events）は `Cache-Control: public, max-age=60`、それ以外は `no-store`。
- 1KB 以上の応答は gzip 圧縮。
- `RATE_LIMIT_PER_MIN` は訪問者のIPごと。`X-Internal-Key` が `INTERNAL_API_KEY` と一致する通信（フロントのSSR）は対象外。

## Nearby

```http
GET /spots/nearby?lat=...&lng=...&radius=...
```

## Ranking

```http
GET /rankings/trending
GET /rankings/popular
GET /rankings/seasonal
GET /rankings/food
GET /rankings/trending?prefecture=26&category=sightseeing&travel_type=solo&max_budget=1000
GET /spots/facets
```

- 絞り込み: `prefecture`（JIS都道府県コード）、`category`、`travel_type`（family / couple / solo / day_trip）、`max_budget`（円。最低予算がこの額以下。予算不明は含めない）。
- `/spots/facets` は、実際にスポットがある選択肢と件数を返す。

## Events

```http
GET /events?upcoming=true&prefecture_id=...
GET /events/upcoming
GET /events/nearby?lat=...&lng=...&radius=...
```

- `upcoming` は日本時間で最終日の終わりまでを含む。近い順で、開催中のものは期間の短い順。
- 会場（`venue`）、時間（`time_text`）、料金（`price_text`）、出典（`license_note`, `source_url`）を含む。

## Restaurants

```http
GET /restaurants
GET /restaurants/{id}
GET /restaurants/nearby
```

## Planner

```http
POST /planner/generate
GET /planner/{id}
```

## Content

```http
POST /content/chinese
POST /content/xiaohongshu
POST /content/video-script
```

## アカウント

```http
POST /auth/register
POST /auth/login
GET /auth/me
GET /me/favorites
PUT /me/favorites/{spot_id}
DELETE /me/favorites/{spot_id}
GET /me/plans
PUT /me/plans/{plan_id}
DELETE /me/plans/{plan_id}
```

- 登録とログイン以外は `Authorization: Bearer <token>` が必要。パスワードは8文字以上。

## Admin

```http
GET /admin/sources
GET /admin/collector-runs
GET /admin/ai-jobs
GET /admin/errors
```

## API原則

- JSON
- UUID
- pagination
- filtering
- sorting
- rate limit
- authentication
- audit log
