# Japan-Travel-Radar

日本国内の旅行・観光・グルメ・SNSトレンド情報を収集・正規化・AI分析し、「今行く価値のある場所」を発見する個人向け旅行インテリジェンス基盤。

仕様書は `00_README.md` を起点に `01`〜`17` を参照してください。

## 開発状況

推奨開発順（`00_README.md`）に沿って一つずつ進めています。

画面の決まりは [`DESIGN.md`](DESIGN.md)、画面づくりに使うスキルは [`.claude/skills/`](.claude/skills/README.md) にあります。

計画は planning-with-files 方式で `task_plan.md` / `progress.md` / `findings.md` に永続化しています。

- [x] **MVP0 — 開発基盤 / Docker環境**
- [x] **MVP1 — DB (PostgreSQL/PostGIS スキーマ・地理検索・関西seed)**
- [x] **MVP2 — 収集エンジン (sources5種 / normalize / dedup / validate / logs)**
- [x] **MVP3 — AI分析 (要約・分類・タグ・季節・食属性・confidence・人間override)**
- [x] **MVP4 — Ranking (Trend Score・急上昇・季節・食・内訳)**
- [x] **MVP5 — Map/Web UI (Dashboard/Map/Ranking/Food/Spot/Admin)**
- [x] **MVP6 — AI旅行プランナー (制約解析→地理検索→ルート→予算→根拠付きプラン)**
- [x] **MVP7 — 中国語コンテンツ (小红书 / 微信 / 60秒動画台本、下書き・人間レビュー)**
- [x] **MVP8 — PWA (manifest / service worker / お気に入り・保存・共有)**

MVP0〜MVP8 の主要機能と、Stage 9 のうちアカウント（ログイン、お気に入り・保存プランの端末間同期）を実装済み。課金は行わない。Stage 10（Native App）は方針のみ。

**まだ実装していない仕様は [`14_DEVELOPMENT_PLAN.md`](14_DEVELOPMENT_PLAN.md) の「残っている項目」を参照。**

### 追加整備
- [x] **CI（GitHub Actions）** — PR/push で pytest（backend/collector/worker）+ frontend build + compose 検証
- [x] **Admin 認証** — `/api/v1/admin/*` は `X-Admin-Key`（`ADMIN_API_KEY`）必須。`/admin` 画面はブラウザのログイン欄に任意のユーザー名とこの鍵を入力。未設定や見本の値（`CHANGE_ME…`）のままだと 503 で使えない
- [x] **実LLM連携** — `AI_API_KEY` 設定時に Anthropic で分析/中国語翻訳/プラン要約を強化、未設定・失敗時はルールベースへ自動フォールバック（既定モデル `AI_MODEL=claude-opus-5`）

> MVP成功条件（`00_README.md`）:「大阪発・日帰り・5,000円・車なし・魚・絶景」の
> 根拠付きプラン生成を実装済み（`./scripts/plan.sh` または `/planner` 画面）。

## 構成 (MVP0)

```text
japan-travel-radar/
├── docker-compose.yml     # postgres / backend / frontend / collector / worker
├── .env.example           # 環境変数テンプレート（.env はコミットしない）
├── backend/               # FastAPI (/health で DB+PostGIS を確認)
├── frontend/              # Next.js + TypeScript (backend health を表示)
├── collector/             # 収集サービス雛形 (MVP2 で実装)
├── worker/                # バックグラウンドジョブ雛形
├── database/migrations/   # DB 初期化 SQL (PostGIS 有効化)
├── scripts/               # 補助スクリプト
├── docs/
└── tests/
```

## セットアップ

```bash
# 1. 環境変数を用意
cp .env.example .env
#    POSTGRES_PASSWORD（DATABASE_URL 内も同じ値に）/ SECRET_KEY / ADMIN_API_KEY /
#    INTERNAL_API_KEY を書き換える。値は `openssl rand -hex 32` で作れる

# 2. 起動
docker compose up -d --build

# 3. 動作確認
curl http://localhost:8000/health      # backend + DB + PostGIS
open  http://localhost:3000            # frontend が health を表示

# 4. MVP1: コアスキーマ + 関西seed を投入し、地理検索を確認
./scripts/seed.sh
curl "http://localhost:8000/api/v1/spots/nearby?lat=34.6873&lng=135.5259&radius=3000"
curl "http://localhost:8000/api/v1/restaurants/nearby?lat=34.6687&lng=135.5013&fish=true"
curl "http://localhost:8000/api/v1/search?q=京都"
```

## 更新と点検

```bash
./scripts/update.sh   # 最新版を反映（取得 → バックアップ → DB更新 → 再起動 → 点検）
./scripts/check.sh    # 点検だけ。足りないものと直し方を表示する
```

- 途中で失敗したら、理由を表示してそこで止まる。データを変える前に必ずバックアップを取る。
- 点検は、サイトの目的の「大阪から日帰り、5,000円、絶景、魚料理、電車」のプランを実際に作れるかも確かめる。同じ内容は `/admin` の「点検」にも出る。
- 料金・営業時間・イベントのもとになった公式ページは、管理画面の「公式ページ」（`/admin/pages`）に並ぶ。前と変わったページが上に出て、名前を押すと公式ページが開く。「全部を今すぐ更新」で、すべてを集め直す。調べた記録の表は [`docs/CHECKED_PLACES.md`](docs/CHECKED_PLACES.md) 、飲食店の [`docs/CHECKED_EATERIES.md`](docs/CHECKED_EATERIES.md)、自転車の [`docs/CHECKED_RIDES.md`](docs/CHECKED_RIDES.md)
- 点検の結果には鍵や個人情報が入らないので、そのまま貼って相談に使える。

### API (MVP1, base `/api/v1`)

| Method | Path | 説明 |
|---|---|---|
| GET | `/spots` | 一覧（category / prefecture_id / pagination） |
| GET | `/spots/{id}` | 詳細 |
| GET | `/spots/nearby` | 近傍検索（lat/lng/radius[m]、距離順） |
| GET | `/restaurants` | 一覧（prefecture / category / flag=fish・meat・vegetarian / max_price） |
| GET | `/restaurants/facets` | 絞り込みの選択肢と件数 |
| GET | `/restaurants/nearby` | 近傍検索（fish / local_specialty / max_price） |
| GET | `/search?q=` | 名前・説明・AIタグの検索（誤字に強く、関連度順） |

### 完了条件 (02_MVP0_INFRASTRUCTURE.md)

- `docker compose up -d` で起動する
- Backend の `/health` が 200
- PostgreSQL へ接続でき、PostGIS extension が有効
- Frontend から Backend API へ接続できる
- DB ポートはインターネットへ公開しない（`postgres` は internal な private network のみ）

## バックアップ

毎日自動で `./backups` に保存し、復元できることまで確かめる。使い方と復元の手順は [`15_ENVIRONMENT.md`](15_ENVIRONMENT.md) の Backup を参照。

## テスト

```bash
pip install -r backend/requirements.txt httpx pytest
pytest tests/
```

## 使っているデータと素材の出典

- 府県の形・鉄道・琵琶湖: [国土地理院「地球地図日本」](https://www.gsi.go.jp/kankyochiri/gm_jpn.html)を加工（`frontend/scripts/build-map.mjs`）
- 文字: [BIZ UDPGothic](https://github.com/googlefonts/morisawa-biz-ud-gothic)（SIL Open Font License 1.1）
- アイコン: [Lucide](https://lucide.dev/)（ISC）
- 画面づくりのスキル: [ibelick/skills](https://github.com/ibelick/skills)（MIT）
- 考え方のスキル: [nuwa-skill](https://github.com/alchaincyf/nuwa-skill)（MIT）
