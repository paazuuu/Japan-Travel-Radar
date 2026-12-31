# Progress Log

## Session: 追加整備（CI / Admin認証 / 実LLM連携）
- **CI**: .github/workflows/ci.yml — PR/push で pytest(backend/collector/worker) +
  frontend build + docker compose config を実行（GitHub上で回る＝実質の動作確認）
- **Admin認証**: app/auth.py の require_admin を /admin ルータ全体に適用。X-Admin-Key
  (ADMIN_API_KEY) 必須、未設定は fail-closed(503)。override は locked に加えキー必須。
  frontend は SSR で ADMIN_API_KEY をヘッダ送信（ブラウザ非公開）
- **実LLM連携**: worker/llm.py・backend/app/llm.py。AI_API_KEY 設定時のみ Anthropic
  (既定 claude-opus-5, AI_MODEL で変更可)。分析(tags/summary)・中国語翻訳・プラン要約を強化。
  未設定/SDK無し/APIエラー時はルールベース/テンプレへ自動フォールバック（創作禁止の制約付き）
- テスト +7（admin auth 4 / llm fallback 4 のうち…計46 passed）。anthropic 未インストールでも
  import・フォールバック動作を確認


## Session: 2026-08-17

### Phase 1: MVP0 — 開発基盤 / Docker
- **Status:** complete
- Actions taken:
  - docker-compose.yml 作成（postgres/PostGIS 16-3.4, backend, frontend, collector, worker）
  - public / private(internal) ネットワーク分離。postgres は private のみ、ポート非公開
  - FastAPI backend と /health（DB接続 + PostGIS_Version 確認、DB無しでも200 degraded）
  - Next.js 15 + TypeScript frontend（backend health を表示、standalone Dockerfile）
  - database/migrations/0001_init_postgis.sql（postgis, pg_trgm）
  - .env.example / .gitignore / scripts/healthcheck.sh / tests / README 更新
  - planning-with-files 方式を導入（task_plan.md / progress.md / findings.md）
- Files created/modified:
  - docker-compose.yml, backend/*, frontend/*, collector/*, worker/*
  - database/migrations/0001_init_postgis.sql, tests/test_backend_health.py
  - .env.example, .gitignore, README.md, scripts/healthcheck.sh
- 結果: commit 067f931 を push 済み

### Phase 2: MVP1 — Database
- **Status:** complete（スポット100件到達は MVP2 collector へ委譲）
- Started/Finished: 2026-08-17
- Actions taken:
  - planning-with-files 方式を導入（task_plan/progress/findings を追加、別リポジトリ paazuuu/planning-with-files を参照）
  - コアスキーマ 0002_core_schema.sql（regions/prefectures/cities/sources/spots/restaurants/events/spot_tags/food_tags）
  - geography(POINT,4326) + GiST/GIN(trgm) インデックス
  - SQLAlchemy モデル（GeoAlchemy2）と DB セッション/Depends(get_db)
  - API /api/v1: spots(list/detail/nearby), restaurants(list/detail/nearby+食属性フィルタ), search
  - 関西 seed（regions/6府県 + 代表24スポット + 12飲食店、source と source_url で出典明示）
  - scripts/seed.sh（コンテナへ schema+seed 投入、件数確認）
- Files created/modified:
  - database/migrations/0002_core_schema.sql, database/seeds/seed_kansai.sql
  - backend/app/{models,schemas,db}.py, backend/app/routers/{spots,restaurants,search}.py
  - backend/app/main.py（ルーター登録）, backend/requirements.txt（geoalchemy2）
  - tests/test_api_routes.py, scripts/seed.sh
  - task_plan.md / progress.md / findings.md（planning-with-files）

### Phase 3-6: MVP2–MVP5（2026-08-17 一括実装）
- **MVP2 収集エンジン:** collector(sources5種/normalizer/dedup/validator/runner)、
  raw_items/collector_runs/collection_errors、fixturesで日次ジョブ成功、provenance列
- **MVP3 AI分析:** worker/analyzer(ルールベース, structured output固定, confidence)、
  spot_analyses(原情報と分離)、spot_tags origin(manual/ai)、admin override/review
- **MVP4 Ranking:** worker/scorer(重み式 Trend Score, 各成分0-100, is_reference)、
  observations/trend_scores、rankings API(trending/rising/new/seasonal/popular/food)、admin内訳
- **MVP5 Web UI:** Next.js App Router — Home/Ranking/Map(Leaflet+OSM)/Food/Spot詳細/Admin、
  モバイル優先、出典・更新日時表示、AI要約と公式情報の区別。`npm run build` 成功(6 routes)
- **テスト:** pytest 19 passed（collector 5 / analyzer 5 / scorer 5 / routes 2 / health 2）
- **検証保留:** docker daemon 不在のため DB実クエリ/collector・worker実行/フロント実起動は未実施。
  ローカルで scripts/{seed,collect,analyze,rank}.sh + docker compose で確認可能。

### 追加: 実データソース（MVP2拡張, 2026-08-17）
- collector に実ソース3種を追加: **OpenStreetMap Overpass(ODbL)**（関西6府県を area 指定・
  座標付きPOI）、**Wikidata SPARQL(CC0)**（観光地×府県×座標）、**設定可能 open-data JSON URL**
  （`OPENDATA_JSON_URLS` で自治体データを差し込み）
- パーサ(parse_elements / parse_bindings)は実API同形サンプルで単体テスト（+3, 計32 passed）
- ネットワーク失敗は collection_errors に記録し degrade、fixture で日次ジョブは成功維持
- COLLECTOR_DISABLE_NETWORK / OVERPASS_URL / WIKIDATA_URL 等を .env.example に追加、
  docs/DATA_SOURCES.md にライセンス・帰属・設定を記載
- 注意: このサンドボックスは egress で overpass/wikidata が 403（実フェッチ不可）。
  実データ投入は通常の docker 実行環境で `./scripts/collect.sh`
- 追加: 自治体オープンデータの列名マッピング（`opendata_datasets` ソース）
  - CSV(cp932/utf-8-sig)/JSON 両対応、候補列名の先頭一致、都道府県名→JISコード(全47)、
    住所→説明フォールバック、デフォルト値、`mapping_preset: suishou_kanko`(推奨データセット標準)
  - config/opendata_datasets.json（動作するローカルサンプル + 実データ雛形 enabled:false）
  - map_rows とローカルサンプル取得を単体テスト（+4, 計36 passed）
- 追加: プリセットのみ運用 + 更新機能
  - OPENDATA_PRESET_URLS: 推奨データセットCSVのURLを貼るだけで取り込み（マッピング不要）
  - 更新機能: 定期再収集(COLLECT_INTERVAL_SECONDS)、(source_key,external_id)で差分UPDATE、
    content_hash一致はスキップ、全件スナップショット系(fixtures)は消えた項目を status='hidden'
    にソフト削除、Admin override は locked=true で人手編集を保護
  - collector_runs に updated/pruned 列、Admin画面に表示、SNSは公式APIのみ/他サイトはRSS
  - migration 0008、ext_key/preset/prune を単体テスト（計38 passed）

### Phase 8-9: MVP7 中国語コンテンツ / MVP8 PWA（2026-08-17）
- **MVP7:** content generator(純粋関数, term map翻訳)で小红书/微信/60秒動画台本を生成、
  content_drafts、下書きのみ・自動公開なし・人間レビュー、API /content/*、/content UI。
  tests content_generator 5（backend 計29 passed）
- **MVP8:** manifest.webmanifest + sw.js(オフラインcache)、SVGアイコン、モバイルbottom nav、
  お気に入り/最近見た/保存プラン(localStorage)、共有(Web Share API)、/saved ページ。
  frontend build 成功(9 routes)
- **状態:** MVP0→MVP8 全完了。実行時検証(docker)は未実施(この環境にdaemon無し)

### Phase 7: MVP6 — AI旅行プランナー（2026-08-17）
- **Status:** complete
- planner engine(純粋関数): 制約解析(purpose→tags)/nearest-neighborルート/移動時間・
  予算(交通per-person or 車共有/食事/入場)/スケジュール(08:00起点・昼食挿入)。DBの実データのみ
- backend: /planner/generate（地理検索→候補ランキング→食検索→ルート→予算→保存→検証）、
  /planner/{id}、travel_plans/travel_plan_items（再現可能な入力条件を保存）
- frontend: /planner フォーム＆結果（時刻・費用内訳・各項目の出典リンク）
- テスト: planner_engine 6（計 **24 passed**）。frontend build 成功(7 routes)
- MVP成功条件「大阪発・日帰り・5000円・車なし・魚・絶景 → 根拠付きプラン」を実装で充足
  （実行検証は要 docker; scripts/plan.sh で確認可能）

## Test Results
| Test | Input | Expected | Actual | Status |
|------|-------|----------|--------|--------|
| backend health smoke | pytest tests/ | 2 passed | 2 passed | ✓ |
| compose config | docker compose config -q | 検証OK | COMPOSE_OK | ✓ |
| MVP1 routes/validation | pytest tests/ | 4 passed | 4 passed | ✓ |
| DB live query (seed/nearby) | docker compose | 未実施 | この環境は docker daemon 不可 | 保留 |

## Error Log
| Timestamp | Error | Attempt | Resolution |
|-----------|-------|---------|------------|
| 2026-08-17 | git push 403 | 1 | Claude GitHub App 未インストール → インストールで解決 |

## 5-Question Reboot Check
| Question | Answer |
|----------|--------|
| Where am I? | Phase 2 (MVP1: Database) |
| Where am I going? | MVP1→MVP8 を順に実装 |
| What's the goal? | 関西の実用MVP（根拠付き旅行プラン生成） |
| What have I learned? | See findings.md |
| What have I done? | MVP0 完了・push 済み |

---
*Update after completing each phase or encountering errors*

## 2026-12-24 — 高速化とOSS採用
- 計測: スポット10万件のローカルPostGISで変更前後を比較（同一マシン）
  - 検索 334→42ms（誤字）/ 364→100ms / 362→160ms（2文字）、食ランキング 337→12ms、急上昇 96→11ms
  - ランキング計算 8千件 9.3→0.5秒、トップページ（2回目以降）103→27ms
- 修正したバグ: SSRが1つのIPとしてレート制限される / Service Worker が古いページを返し続ける / 同じURLを持つ別スポットが重複扱いで消える / 観測3回以上で急上昇スコアが不定 / 地図ポップアップのXSS / 本番ビルドにAPIのURLが反映されない
- 追加: 地図のクラスタ表示、天気予報、最短経路、migration 0014
- `next` 15.1.12 → 15.5.31（15.1.12 には重大な脆弱性が残っていた）

## 2026-12-25 — 仕様との突き合わせ
- 直したもの: `/admin` 画面が誰でも見られた / `SECRET_KEY` が見本のままだとログインを偽造できた / お気に入り・保存プランがアカウントと同期していなかった / AI判定の修正が画面に反映されなかった / 下書きの承認が誰でもできた / `backups/` がコミット対象だった / iPhone のホーム画面アイコン
- 残りは `14_DEVELOPMENT_PLAN.md` の「残っている項目」に一覧化

## 2026-12-25 — イベントの自動収集
- BODIK（自治体の共通カタログ）を検索して、イベント一覧CSVを自動で収集。実データで動作確認
- 旅行に関係するものだけに絞り、出典を表示。一覧から消えたイベントは非表示
- 直した不具合: 1日だけのイベントが当日の朝9時（日本時間）に終了扱いになっていた
- 見本から「嵐山花灯路」を削除（2021年で終了した行事だった）

## 2026-12-25 — ランキングと地図の絞り込み
- ランキング: 地域・カテゴリ・旅行タイプ・予算。条件はURLに残る
- 地図: 地域・カテゴリ・現在地からの距離・飲食店・経路リンク
- 旅行タイプの判定を改善（場所の種類も使う）。該当なし 20→7件。県名を「山」「島」と誤判定していたのも修正
- 直した不具合: 同じページ内のリンク（タブなど）が反応しないことがあった。原因は PR #11 で足した `app/loading.tsx`

## 2026-12-25 — バックアップの自動化
- `backup` サービスが毎日保存し、そのつど復元して確認。結果は `/admin` に表示 (migration 0017)
- 以前の `backup.sh restore` は、書き換わったデータが元に戻らず、エラーが出ても「完了」と表示していた。別DBに復元してから入れ替える方式に変更
- 実際の PostGIS コンテナで復元まで確かめるテストを追加し、CI でも実行

## 2026-12-25 — 管理画面からの編集
- `/admin/spots`・`/admin/events`・`/admin/drafts` を追加。公開状態、内容、AIの判定、中国語の下書きを画面から直せる
- 直したものは自動収集・AIが上書きしない。「自動更新に戻す」で元に戻せる
- 直した不具合: 非公開のスポットが、URLを直接開くと見えていた / でたらめな公開状態や `javascript:` のURLも保存できていた

## 2026-12-25 — 未完成の点検（プランナーと中国語の下書き）
- プランナー: 料金が分からないスポットを0円として「予算内」と表示していた / 「東京」発でも大阪発として計算していた / 昼食が夕方になることがあった / 人数がマイナスでも計算し、日付の誤りでサーバーエラーになっていた
- 中国語の下書き: 料金不明を「免费（無料）」、季節不明を「四季皆宜（通年）」と書いていた / AIの鍵がないと日本語の要約が混ざっていた / 承認済みの下書きを誰でも上書きして未承認に戻せた
- migration 0018: プランの料金に「不明」（NULL）を保存できるようにした

## 2026-12-25 — プランナー: 予算に合わせた選び直しと複数日
- 希望どおりだと予算を超えるときは、時間と予算に収まる組み合わせを探す。無理なら費用をおさえたプランを出し、そのことを書く
  - 料金不明の場所は、選ぶときだけ1人¥1,000と見込む（合計には入れない）。安く見えて選ばれすぎるのを防ぐため
  - 日帰りの32条件で、全組み合わせを調べた結果と一致
- 4泊5日まで。夜はその日最後の場所の近くに泊まる前提。宿泊費と夕食は合計に含めない (migration 0019)
- 食べたいものを店名や説明からも探す。以前は「魚」以外の指定を無視していた
- スポット3万件・飲食店4万件で最長1.5秒。範囲内の件数が少なく見積もられ、JOIN が17秒以上かかっていたのを修正

## 2026-12-25 — 営業時間・料金・写真の収集
- 自治体の観光施設一覧（BODIK）、OpenStreetMap、Wikidata / Wikimedia Commons から、今あるスポットの空欄を埋める (migration 0020)。人が編集したスポットは変えない
- Wikidata と OSM の収集を作り直し。有名な場所から選ぶ。以前は Wikidata 0件、OSM は石碑ばかりだった
- スポットのページに、今日の営業時間・1週間の予定・料金の説明・出典・写真の作者とライセンスを表示。管理画面からも直せる
- プランナーが営業時間と定休日を確認する。有名な場所を優先するようにもした
- 実データ（京都府・大阪府）での結果: スポット52→307件、料金が分かる場所 24→185件、営業時間が分かる場所 0→194件

## 2026-12-26 — ランキングの絞り込みの続き
- テーマ（絶景・SNS映え・夜景・花・桜・紅葉・海・山・温泉・歴史）、近くで食べられるもの、交通手段、スコアの期間（1週間・1か月の平均）を追加。地図にもテーマを追加
- 自治体の一覧の説明文を出典付きで取り込み、テーマの判定に使う。判定の規則は v3（長い文章では、紛らわしい1文字の語を見ない）
- 食と交通手段は worker が計算して保存する (migration 0021)
- 人気ランキング: 反応のデータがない場所は、Wikipedia の言語数で補う
- 直した不具合: 湯葉やおばんざいの店を「ベジタリアン対応」としていた（だしに魚を使うことが多い）
- 京都府・大阪府の実データ883件で、紅葉68・桜75・花117・絶景87・駅近387件。3万件で通常0.1秒以内、1か月平均でも最長1.1秒

## 2026-12-27 — 初回起動でランキングが空になる問題
- 実サーバーの画面で判明: スポットはあるのに、急上昇・おすすめ・季節が空。worker は起動直後（DBが空のとき）に1回集計し、次は1時間後だった
- worker は1分ごとに新しいスポットを確認し、あれば集計する（前回から5分以上あけて）。AIの鍵がある場合、有料の要約は今までどおり1時間ごと
- worker の処理が1つ失敗しても、残りの処理は動かす
- トップページ: 空のときは「集計中です」と表示。「大阪から日帰り」は駅に近い順でなく人気順

## 2026-12-27 — デザインを全面的に作り直し
- 暗い配色と絵文字をやめ、明るい地に藍と朱の「観光ポスター」調に。アイコンは lucide-react（ISC）
- 写真のない場所には、種類（寺・神社・城・滝・温泉など21種）と季節・夜景に応じた絵を `components/Scene.tsx` がSVGで描く。写真があれば写真を使う
- トップの絵は季節で変わる（日本時間の月で判定）
- 内部用の数字や英語の種類名を画面から外し、料金・行き方など選ぶのに必要なことを出す
- トップページ: 同じ場所を繰り返さず、同じ種類ばかり並べない
- 旅プランは時刻表の形、スポットは料金・時間・行き方を横にまとめた形にした

## 2026-12-28 — 文字を大きくし、ui-skills に沿って仕上げ
- 参考: ibelick/ui-skills（本体は ibelick/skills、MIT）の baseline-ui / fixing-accessibility / fixing-metadata とプレイブック。文章を指針として使い、コードは取り込んでいない
- 文字: 基準をスマホ17px・PC19〜20pxに。補足の文字も16px以上（スマホ下部のメニュー名だけ14px）。寸法は rem なので、ブラウザの文字サイズ設定にも従う
- ボタンとリンクは44px以上。区切り線を減らして余白で分け、強調色は藍に統一（朱は1〜3位・注意・お気に入り）
- 見出しの順番、「本文へ移動」、Escでメニューを閉じる、入力の誤りを欄のすぐ下に表示、空の画面に次の一手、保存プランの削除前に確認
- ページごとの題名と説明、共有したときの絵（`public/og.png`）。絵のURLには `.env` の `FRONTEND_URL` を使う
- 直した不具合: 「永観堂（禅林寺）」のように括弧の中に寺とある場所が、寺の絵にならなかった

## 2026-12-29 — 「AIが作った感じ」をなくす作り直し
- ibelick/skills から、画面づくりに関係する6つを `.claude/skills/` に入れた（MIT）。画面の決まりは `DESIGN.md` に書いた
- やめたもの: 場所ごとの自動生成風の絵（21種）、角丸カードの同じ並び、絵文字、飾りのアイコン、宣伝文句の見出し
- 代わりに: 国土地理院の地図データから作った関西の地図。登録した全部の場所を点で、上位5か所を番号で示す。写真のない場所は、府県の形に点を打った図
- 一覧の形を中身に合わせた。順位は番号と点数の表、日帰りは距離、食事は値段、イベントは日付、季節は府県別
- 旅プラン: 回る順番を地図に線で描く。時刻表と同じ番号（API の `/planner` に位置 `lat` `lng` `origin_lat` `origin_lng` を追加。DBの変更なし）
- 文字は BIZ UDPゴシック（読みやすさのために作られた書体）。サイトに同梱し、外部には接続しない

## 2026-12-29 — グルメを実在のお店に置き換え
- 見本の飲食店12件（架空10件と、料金の出典がなかった2件）を削除。代わりに自治体の「観光施設一覧」29件から実在の130軒を選び、同梱した（料金あり106、営業時間あり89）
- 毎日の収集で自治体の一覧と OpenStreetMap から更新する。同じお店は1件にまとめる
- グルメのページ: 地域・種類・料金で絞り込み、30件ずつ表示。料金、今日の営業時間、説明、行き方、いつ時点の情報かを出す
- 旅プラン: 「昼食の予算（1人）」を追加。お店の料金が分からないときと、近くに登録されたお店がないときは、この予算で計算して、そう表示する。カフェと甘味は頼まれたときだけ選ぶ
- 直した不具合: 「15時〜17時は休み」を営業時間と読んでいた。混雑したサーバーが「5時間後に」と答えても、2分後に聞き直していた
- 未確認: OpenStreetMap の飲食店の収集（この環境からはサーバーが混雑で応答しない）。それまで奈良・滋賀・和歌山のお店は0件

## 2026-12-30 — nuwa-skill を入れて、目的を達成できない原因を直した
- `.claude/skills/` に、スキルを作る `huashu-nuwa` と、見直しに使う2つの視点（`steve-jobs-perspective`、`munger-perspective`）を追加（MIT）。使い分けは `.claude/skills/README.md`
- 進め方: 「どうすれば必ず失敗するか」を先に挙げ、`00_README.md` の成功条件「大阪から日帰り、5,000円、景色、魚料理、車なし」を実際に作って確かめた
- 直した不具合（旅プラン）:
  - 「夜景」「紅葉」「お寺」「美術館」など、8つの言葉以外は無視して、いつも同じプランを出していた。テーマ・種類・自由な言葉で探すようにした
  - 分類の数が多い場所を優先していたため、京都発「歴史」が清水寺ではなく科学館や無名の神社になっていた。合う場所の中では、よく知られた順にした
- 直した不具合（分類）: 中之島の図書館や美術館が「海」、本山と付く寺が「山」、山城地方のプールが「歴史」になっていた。平安神宮は「歴史」に入っていなかった
- `./scripts/update.sh`: 取得、準備、バックアップ、データベースの更新、再起動、点検を1回で行う。失敗したらそこで止まる。CI で実際のコンテナを使って確かめる
- `./scripts/check.sh` と `/admin` の「点検」: 足りないものと直し方を表示し、その文章をそのまま相談に使える
- トップから1回押すだけで、例のプランが出る。`/planner?origin=京都&purpose=お寺` のように、条件をURLで渡せる

## 2026-12-30 — 最初から入っている観光地を 52か所から222か所に
- 自治体17件の「観光施設一覧」から170か所を選んで同梱した。京都71、大阪52、奈良31、滋賀27、和歌山23、兵庫18。ネットにつながらない日でも、順位・地図・旅プランが使える
- 営業時間 0→83件、料金 24→129件
- 直した不具合:
  - 堺市の一覧は座標が度分秒の書き方（34.3351 = 34度33分51秒）で、施設が約25kmずれていた
  - 「周遊パスを利用の場合は無料」を、だれでも無料と読んでいた（空中庭園展望台）
  - 説明の先頭に、古いコロナや休館のお知らせが残っていた
  - スマホの地図で、城崎温泉の印が拡大ボタンに隠れていた
  - 「中国語コンテンツ」の場所選びは200件までだった。全部から選べるようにした
- 確認: 前の版のサイトに上書きしても、手で直した場所と収集済みの営業時間は変わらず、銀閣寺と慈照寺のような別名でも重複しない
- 残り: 和歌山県の営業時間は0件、兵庫県は3件。毎日の収集で入る見込みだが、OpenStreetMap のサーバーが混雑で応答せず、ここでは確かめていない

## 2026-12-30 — 旅プランで近い場所を優先
- 奈良発「歴史」が 東大寺→伏見稲荷→大阪城 と3府県を回っていた。有名さの点数だけで選び、場所どうしの移動時間を見ていなかったため
- 選び方: 有名さの合計から移動時間を引いた点数で、プラン全体を比べる（`engine.py` の `TRAVEL_WEIGHT`、1分=0.6点）。十分に有名（`WELL_KNOWN` 90点）なら、それ以上は差をつけない。できたプランは1か所ずつ入れ替えて、良くなるか試す
- 7つの出発地 × 6つの目的 × 日帰りと1泊で測った結果: 移動は1日平均137分→75分。知名度を推定で足したデータでは181分→85分
- 予算がぎりぎりで料金不明の場所があると超えそうなときは、料金の分かる場所を選ぶ
- 直した不具合（分類）: 名前の1文字だけで「山」「海」に入っていた（竈山神社、高山竹林園、長浜曳山博物館、福知山城、海洋堂、内陸の京都水族館）。このため「絶景」のプランに関係のない場所が出ていた。更新後の最初の分類で、自動で付け直す
- 速さ: 日帰りは平均0.06秒、5日間・1日4か所・予算ぎりぎりで最大0.74秒
- 残り: 神戸発「歴史」は大阪へ、姫路発「絶景」は神戸へ行く。最初から入っている兵庫県の場所が18か所と少ないため

## 2026-12-31 — 兵庫県の観光地を増やした
- 最初から入る兵庫県の場所: 18か所 → 179か所。OpenStreetMap から156か所、豊岡市の文化財一覧（CC BY 4.0）から5か所を手で選んだ
- 使用中のサイトの更新を再現（地図の100か所が収集済み）: 115 → 222か所、2回目の収集で変化なし、増えた分に二重登録なし
- 旅プラン: 神戸「歴史」は大阪へ出ず移動112分→7分、姫路「絶景」は220分→約95分
- 直した不具合: 姫路城が1,000円のまま（2026年3月から市外の18歳以上は2,500円）／「城跡」と「城」の二重登録（新しいサイトから）／「歴史」のプランに科学館・昆虫館・美術館が入る（大阪発は 大阪天満宮→大阪城→大阪歴史博物館 に）
- 入れなかった場所: 淡路ワールドパークONOKORO（2026-11-30 閉園）、姫路市立美術館（2027年12月まで休館予定）、手塚治虫記念館（2027-03-04 まで休館）、小磯記念美術館（2027-01-08 まで休館）
- 残り: 料金が分かるのは少ない。布引の滝・生野銀山・湯村温泉などは地図サーバーの制限で確かめられず、入っていない

## 2026-12-31 — 兵庫県の主な施設の料金と営業時間を公式サイトで確認
- 22か所を1件ずつ公式サイトで確かめた（`checked.json` の `facts`）。料金の額が分かるのは21か所、残る兵庫県立美術館は展覧会ごと。営業時間は19か所
- 地図の情報から直ったもの: 好古園の閉園時刻（夏も17:00）、竹田城跡の春の閉門（18:00 → 17:00）と冬の時間、姫路城の閉城（一年中17:00）、布引ハーブ園の季節ごとの時間
- 休館・運休のお知らせは、最後の日を過ぎると次の収集で消える（ハーブ園の点検、書写山ロープウェイの工事など）
- 使用中のサイトの更新を再現: 値が置き換わり、もう一度収集しても変化なし
- 残り: 神戸どうぶつ王国・姫路セントラルパーク・書寫山圓教寺の営業時間は、公式サイトで決まった時間を確かめられなかった。月曜が祝日のときの「翌日休み」は注意書きだけで、今日の営業時間には反映されない。料金は自動で新しくならない

## 2026-12-31 — 祝日の翌日の休みを、営業時間と旅プランに反映
- 「月曜休み、祝日なら開けて翌日に休む」施設は19か所。休みの日に印を付け（`Mo off "祝日なら翌日"`）、`backend/app/hours.py` が動かした休みを計算する。自治体の一覧の備考に書いてあれば、収集のときに自動で付く
- 神戸発「博物館」: 2027-01-11（祝日）は 神戸海洋博物館・神戸市立博物館 に行き、翌12日は開いている別の館だけになった
- 直した不具合: 営業時間の部品の祝日表に、振替休日などが2031年までに12日抜けていた（2027-03-22 など）。祝日は `holidays` で判定する
- 「これから1週間」に、いつもと違う日を日付で出す
- 限り: 印があるのは、施設か自治体が決まりを書いている場所だけ。「翌日」としか書いていない施設で祝日が続くとき（2027-05-04〜06 など）は「不明」。「年末年始は休み」とだけ書いてある施設は、日付が分からず反映できない

## 2026-12-31 — 年末年始の休み
- 「年末年始は休み」とだけあって日付がない23か所（観光地16、お店7）は、12月29日〜1月3日を「不明」にした。日付が書いてある7か所（舞鶴引揚記念館、三嶋亭など）は、その日を「休み」にした。備考から、収集のときに自動で付く
- 直した不具合:
  - 明石市立天文科学館が、休館中の12月31日に「開いている」と出ていた。公式サイトのお知らせどおり、12/27〜31と1/4〜7は休み、1/1〜3は11:00〜15:00にした
  - 旅プランに出発日を入れると、営業時間が「不明」の場所を「確認してください」の件数に数えていなかった
  - 出発日のないプランを年末に作ると、年末年始が休みの場所を「いつも休み」と見なすことがあった
  - お店3か所に、祝日の翌日の休みが付いていなかった
- 限り: 28日や4日も休む施設があるが、書かれていなければ分からない。使用中のサイトのお店は、次に自治体の一覧を取り込んだときに変わる

## 2026-12-31 — 京都・大阪の主な施設の料金と営業時間を公式サイトで確認
- 33か所（京都15、大阪18）を1件ずつ確かめ、`checked.json` の `facts` に足した。料金のページだけでなく、トップページのお知らせ（年末年始、工事の休み）も見た
- 古かった料金の例: 大阪城 600 → 1,200円、通天閣 1,000 → 1,500円、二条城 1,030 → 1,300円、万博記念公園 260 → 450円、植物園 200 → 500円、仁和寺 500 → 800円、マンガミュージアム 800 → 1,200円
- 工事で休館中: 大阪くらしの今昔館（2027-01-05 まで）、東洋陶磁美術館（2027-04-16 まで）
- 発表済みの値上げは、その日から自動で切り替わる（`later`）: 通天閣 4/1、二条城 6/1。東寺は 3/19 から通常の料金
- 公式サイトの本文から消えている部分（HTMLのコメント）に古い休館のお知らせが残っていた。見えている部分だけを根拠にした
- 限り: 清水寺の昼の拝観料は公式サイトになく、京都市公式の観光サイトの夜間拝観の料金を使った。大阪城の料金は大阪市の発表から。海遊館は日によって違い、額は書いていない。空中庭園の料金と京都水族館の時間は公式サイトで読めず、自治体の一覧のまま
- 確かめられなかった: 金閣寺、銀閣寺、龍安寺、東映太秦映画村、京都鉄道博物館、天保山大観覧車、USJ（つながらない、または自動の読み取りを断っている）。前の値のまま
