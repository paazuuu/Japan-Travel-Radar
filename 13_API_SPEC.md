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

- `GET /spots/{id}` には、営業時間（`hours_today`, `hours_week`, `hours_note`）、料金の説明（`price_text`）、写真のページ（`image_page_url`）と、集めた情報の出典（`facts`: 項目ごとに `source`, `url`, `as_of`）が付く。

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

## 絞り込み（ランキング・地図で共通）

- `prefecture`（JIS都道府県コード）、`category`、`travel_type`（family / couple / solo / day_trip）
- `max_budget`（円。最低予算がこの額以下。予算不明は含めない）
- `theme`: 絶景 / 写真映え / 夜景 / 花 / 桜 / 紅葉 / 海 / 山 / 温泉 / 歴史
- `food`: fish / meat / local / vegetarian / vegan（約1km以内にお店がある）
- `transport`: transit（車なしで行ける）/ station（駅から徒歩15分以内）。行き方が分からない場所は含まない
- ランキングのみ `period`: day（最新）/ week / month（その期間の平均）
- 選べる値と件数は `GET /spots/facets`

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

- 絞り込みは下の「絞り込み（ランキング・地図で共通）」を参照。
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
GET /restaurants              # prefecture, category, flag(fish|meat|vegetarian), max_price, limit, offset
GET /restaurants/facets       # 選択肢と件数
GET /restaurants/pins
GET /restaurants/{id}
GET /restaurants/nearby
```

- `hours_today` は今日の営業時間、`as_of` は料金と営業時間がいつ時点か、`license_note` は表示する出典。

## Planner

```http
POST /planner/generate        # days 1〜5、max_spots は1日あたり1〜4、budget は全員の合計、meal_budget は昼食1人分（既定 1500）
GET /planner/{id}
```

- 昼食は `meal_budget` 以内のお店から選ぶ（カフェと甘味は、`food` で頼まれたときだけ）。料金が分からないお店と、近くに登録されたお店がない所は `meal_budget` で計算し、`cost_assumed: true` を付ける。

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
# 監視（読むだけ）
GET /admin/checkup              # 目的どおりに動くかの点検と直し方。report は貼って相談できる文章
GET /admin/stats
GET /admin/sources
GET /admin/collector-runs
GET /admin/errors
GET /admin/backups
GET /admin/audit-log
GET /admin/spots/{spot_id}/score

# 編集（変更はすべて audit log に残る）
GET /admin/spots              # q, status, locked, limit, offset
GET /admin/spots/{spot_id}
PATCH /admin/spots/{spot_id}  # 送った項目だけ変更。null で空にする。AIの判定は analysis に入れる
POST /admin/spots/{spot_id}/review
POST /admin/spots/{spot_id}/unlock
GET /admin/pages              # 公式ページの一覧。変わった行（gone, came）と、サイトの今の値
POST /admin/pages/seen        # {url}。人が見比べた。今の記述を、次から比べる元にする
POST /admin/collect           # 全部を今すぐ集め直す（公式ページも）。動いている間は requested: false
GET /admin/events
GET /admin/events/{event_id}
PATCH /admin/events/{event_id}
POST /admin/events/{event_id}/unlock

# 中国語の下書き
GET /admin/drafts
POST /content/drafts/{spot_id}/{platform}/review
```

- すべて `X-Admin-Key` が必要。
- 編集したものは自動収集・AIが上書きしない。`unlock` で自動更新に戻る（次回の収集・判定で反映）。
- 公開状態は `published` / `draft` / `hidden`。`published` 以外は、URLを直接開いても公開APIからは見えない。

## API原則

- JSON
- UUID
- pagination
- filtering
- sorting
- rate limit
- authentication
- audit log
