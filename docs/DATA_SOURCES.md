# データソース一覧（Collector）

`12_DATA_GOVERNANCE.md` の原則に従い、**出所の追跡**と**ライセンス確認**を前提に収集する。
「取得できる技術」と「利用してよいデータ」は別物であり、各ソースの規約を守ること。

## 実装済みソース

| source_key | 種別 | Tier | ライセンス / 規約 | 取得方法 | 備考 |
|---|---|---|---|---|---|
| `tourism_opendata` | opendata | 1 | サンプル（要検証） | ローカル fixture | 開発用の代表データ |
| `government_opendata` | opendata | 1 | サンプル（要検証） | ローカル fixture | 同上 |
| `events_official` | events | 1 | サンプル（要検証） | ローカル fixture | 祭・イベント |
| `osm_overpass` | opendata | 2 | **ODbL 1.0**（© OpenStreetMap contributors） | Overpass API | 関西6府県を admin_level=4 で area 指定、座標付きPOI |
| `wikidata` | opendata | 1 | **CC0 1.0**（パブリックドメイン） | SPARQL | 観光地(P31/P279* Q570116) × 府県(P131*) × 座標(P625) |
| `bodik_facilities` | opendata | 1 | **CC BY 4.0 など**（一覧ごとに出典を保存） | BODIK の自治体「観光施設一覧」CSV | 飲食店と、登録済みスポットの料金・営業時間。飲食店の見分け方は `collector/eateries.py` |
| `osm_restaurants` | opendata | 2 | **ODbL 1.0** | Overpass API | 飲食店。府県ごとに情報の多い300件（チェーン店を除く）。料金の情報はほぼない |
| `opendata_datasets` | opendata | 1 | 各データセットの規約 | 設定ファイル(CSV/JSON+列マッピング) | `config/opendata_datasets.json`。列名マッピングで実データを取り込み。サンプルCSV同梱 |
| `opendata_url` | opendata | 1 | 各データセットの規約 | 設定URL(JSON) | `OPENDATA_JSON_URLS`。fixtureと同じ項目名のJSON配列をそのまま取り込み |
| `rss` | rss | 2 | 各媒体の規約（見出し+リンクのみ保存） | RSS | `RSS_FEEDS` |
| `youtube` | youtube | 2 | YouTube Data API 利用規約 | 公式APIのみ | `YOUTUBE_API_KEY`。スクレイプしない |

## 飲食店

- 架空のお店は入れない。初期データは `collector/sources/data/restaurants.json`（実在130軒。京都府108・大阪府16・兵庫県6）で、
  収集プログラムの起動時に入る。ネットワークがなくても表示できる。
- 毎日の収集で、自治体の一覧を読み直し、OpenStreetMap のお店を足す。同じお店は1件にまとめ、自治体の情報を優先する。
  一覧から消えたお店は削除し、管理画面で直したもの（locked）は変えない。
- 京都府の一覧は2022年4月が最後の更新で、各行の確認日は2018〜2021年。画面に「いつ時点か」を出す。
- 初期データの作り直し: `cd collector && python presets.py`

### 1軒ずつ確かめたお店（`collector/sources/data/checked_eateries.json`）
- 824軒（兵庫199、和歌山184、大阪152、京都100、滋賀99、奈良90）。観光協会、商業施設、お店の公式サイトのページを読み、時間・料金・駐車場・食べ放題を書き写した。説明は自分の言葉で書き、写真と文章は写していない
- 読みやすい表は [CHECKED_EATERIES.md](CHECKED_EATERIES.md)。店ごとに、確かめたページと日付がある
- 収集のたびに、データベースをこのファイルに合わせる。ファイルから消した店は消える。OpenStreetMap に同じ店があれば1件にまとめ、自治体の一覧にある店は足りないところだけ補う
- `parking`: `own`（お店の駐車場）、`partner`（提携・指定の駐車場）、`none`（なし）。書かれていなければ入れない
- 位置は、ページの地図か、国土交通省「街区レベル位置参照情報」の住所から求めた。16軒は位置が分からず、地図には出ない（経路は住所で開く）。数百mずれることがある
- 元のページは、管理画面の「公式ページ」で4週に1度、変わっていないか見る（1回の収集で60ページまで）

## 同梱の観光地（`municipal_sights`）
ネットにつながらなくても使えるように、379か所を `collector/sources/data/sights.json` に入れてある。もとからある52か所のうち25か所の営業時間・料金・説明も、このファイルから補う。
- 出典: BODIK で公開されている自治体17件の「観光施設一覧」と、豊岡市の「指定等文化財一覧」から5か所（CC BY 4.0 または PDL 1.0）。出典は1件ずつ画面に出る
- 選び方: 一覧には店や宿も混ざっているので、観光地を手で選んだ。滋賀県と和歌山県は、大津市と甲賀市の「文化財一覧」、大津市の「公共施設一覧」、近江八幡市と紀美野町の「観光施設一覧」、和歌山県の「南紀熊野ジオパークの見どころ一覧」からも69か所を選んだ（一覧の `fixed`。毎日の収集では読み直さない）。`shown` は普段の呼び名（慈照寺→銀閣寺）、`at` は一覧の座標の誤植を直した位置（信貴山朝護孫子寺の1件）
- 住所から位置を求めた32か所（元興寺・多賀大社・熊野速玉大社など）: 国土交通省の「街区レベル位置参照情報」（2024年。出典を書けば使える）から、住所の番地の位置を引いた。200mほどずれることがあり、そのことを場所のページの出典の横に出す。別の公開データとの差が200mを超えた場所は載せていない
- 国土地理院の地図から位置を取った57か所（興福寺・熊野本宮大社・MIHO MUSEUM など）: 「ベクトルタイル提供実験」（2026年10月1日時点。公共データ利用規約 1.0）に書かれた名前の位置。200mほどずれることがあり、場所のページにもそう出す
- 優先順位: 収集した新しい値があれば、同梱の値では上書きしない。管理画面で直した場所も変えない
- 作り直し: `cd collector && python -m sources.municipal_sights`（一覧から消えた場所があれば、名前を出して止まる）
- 限り: 京都府の一覧は2022年4月、彦根市は2022年5月の時点。大阪府・和歌山市の一覧には営業時間がない。兵庫県の「観光施設一覧」は福崎町と丹波市だけ（神戸市・姫路市などは次の節）

## 地図から選んだ同梱の観光地（`map_sights`）
兵庫県は一覧を公開している自治体が少なく、奈良県も有名な寺社のある町の一覧がないので、OpenStreetMap から兵庫県156か所・奈良県75か所を手で選び、`collector/sources/data/sights_osm.json` に入れてある。
- **このファイルだけ ODbL 1.0**（© OpenStreetMap contributors）。ほかのデータと混ぜないために別のファイルにしている。出典は1件ずつ、地図のその場所へのリンクで出る
- 地図の値が間違っている項目は、行の `ignore` に書く（例: 姫路城の料金）
- 作り直し: `cd collector && python -m sources.map_sights`（載せている場所だけを地図サーバーに尋ねる）
- 限り: 説明文はなく、料金と営業時間が分かるのは一部だけ

## 手で確かめた情報（`collector/sources/data/checked.json`）
読みやすい表は [CHECKED_PLACES.md](CHECKED_PLACES.md)。場所ごとに、料金・営業時間・確かめたページ・確かめた日が載っている。
公開データが現実に追いついていないものを、確かめたページのURLと一緒に書く。
- `closed`: 閉まった場所。どの情報源から来ても登録せず、登録済みなら次の収集で隠す
- `facts`: 施設の公式サイトで確かめた料金と営業時間（計190か所、2027-01-02 時点。太郎坊宮・石塔寺・百済寺は東近江市観光協会の公式サイト）。毎日の収集より優先する（管理画面で直した場所は変えない）
  - `official_url` は、地図に公式サイトがないか、古いアドレスのときだけ書く
  - `opening_hours` は OpenStreetMap の書き方。`PH` は祝日、`Tu[3]` は第3火曜
  - 休みの日が祝日なら開けて翌日に休む施設は、休みの日に印を付ける: `Tu-Su 09:00-17:00; Mo off "祝日なら翌日"; PH 09:00-17:00`。土日も飛ばすなら `"祝日なら翌平日"`、祝日の次の平日がいつも休みなら `"祝日の翌平日も休み"`。自治体の一覧の備考にこう書いてあれば、収集のときに自動で付く。「翌日」としか書いていない施設で翌日も祝日のときは「不明」にする
  - 「年末年始は休み」とだけあって日付がないときは `Dec 29-Jan 03 unknown "年末年始"` を付け、その間は「不明」にする。日付があれば `off` にする。どちらも収集のときに自動で付く
  - 再開の日が決まっていない休館は、`2026 Sep 18-2027 Dec 31 off` のように仮の終わりを入れ、その後は `unknown` にする（例: 今井まちなみ交流センター「華甍」）。再開したら直す
  - `later` は公式に発表された値上げ（例: 二条城は2027年6月1日から）と、季節で変わる料金（例: 慶雲館の盆梅展）。`from` の日になると、次の収集で切り替わる
  - `notices` は休館や運休のお知らせ。`until` の日を過ぎると、次の収集で消える
- 自動では新しくならない。料金は4月に変わることが多いので、年に1回は公式サイトで見直す（`as_of` を直す）
- 公開データが直ったら、その行を消す

## 見どころ・体験・歴史の説明（`collector/sources/data/guides.json`）
121か所の、見どころ・できること・歴史（日本語と英語）を入れてある。収集のたびに、表 `guides` をこのファイルの内容に置き換える。画面は `/guides`（外国文化・歴史・体験・陶芸とものづくり・キャンプと公園・体を動かす）と、場所のページ。
- 文章は、`sources` に書いた公式ページなどを読んで AI がまとめたもの。画面にも、そのことと確かめた日、読んだページへのリンクを出す。元の文をそのまま写さない
- 中身を開いて確かめていないページには `"opened": false` を付ける。画面では「まだ確かめていません」と分けて出す（自治体の一覧に書かれた公式サイトや、自動の読み取りを断るページなど）
- `name`・`lat`・`lng` で場所を探す（`checked.json` と同じ）。その場所がサイトになければ出ない
- `topics` はどのページに載せるか。種類を増やすときは `frontend/lib/guides.ts` にも足す
- `story` を書くときは `story_en` も書く（テストで確かめている）
- 自動では新しくならない。体験の日程・料金は変わりやすいので、年に1回は公式ページで見直し、`as_of` を直す
- 限り: ヘリコプターの体験搭乗のような、日を決めて募集するものは、募集中かどうかまでは分からない

## 場所の意味と学校で習う内容（`collector/sources/data/learn.json`）

115か所について、歴史の中での意味、世界での位置づけ、よさ、見るときのこつ、学校で習う内容、どんな人に向くかを書いています。全部のスポットではなく、有名な所を選びました。一覧は [LEARN.md](LEARN.md)。

- 年や人の名前は、寺社・県・市・ユネスコ・文化庁のページで照らし合わせました。開けなかったページは「中身は未確認」と分けています。広く知られた歴史（時代の流れなど）は、ページの文と合わせて書いています。
- 世界遺産かどうかは [ユネスコの一覧](https://whc.unesco.org/en/statesparties/jp) と [文化庁の一覧](https://www.bunka.go.jp/seisaku/bunkazai/shokai/sekai_isan/ichiran/) によります（2027年1月）。彦根城は国内の推薦に内定した段階で、まだ登録されていません。
- 学校で習う内容は、文部科学省の学習指導要領（[小学校](https://www.mext.go.jp/content/1413522_001.pdf)・[中学校](https://www.mext.go.jp/content/20230120-mxt_kyoiku02-100002604_02.pdf)）の項目です。教科書ごとのページ数ではありません。
- 「よさ」と「こんな人に」は、このサイトの考えです。

## 自転車のコースと景色（`collector/sources/data/rides.json`）

- 34コースと、自転車でこそ行きたい景色22か所。国、府県、観光協会の公式ページで確かめた。表は [CHECKED_RIDES.md](CHECKED_RIDES.md)
- 地図の線があるのはビワイチとアワイチだけ。国土交通省が公開するKMLを加工して作成した（公共データ利用規約 第1.0版）。**ほかのコースの線は、公開の許しを確かめられないので引かず、寄る所の番号と公式の地図へのリンクだけを載せる。線を想像で引かない**
- 「初級・中級・上級」は、距離と登りからこのサイトで分けた目安。高さの変化は国土地理院の標高タイルから1kmごとに読んだ
- 駅からの距離は、国土数値情報（鉄道データ、CC BY 4.0）の駅の位置から計算した直線の距離
- 元のページは週に1度見張る。「通行止」「迂回」の行も比べる

## 駐車場（`collector/sources/data/car_parks.json`）
飲食店の近く（800m、歩いて約10分）の駐車場を出すために、68か所を入れてある。収集のたびに、表 `car_parks` をこのファイルの内容に置き換える。
- 公営の53か所: BODIK で公開されている京都府・京都市・宇治市・宮津市・舞鶴市・綾部市・木津川市・八幡市・長浜市・高槻市・摂津市・寝屋川市・朝来市・橿原市・茨木市の一覧（CC BY）
- 商業施設の15か所: 各施設の公式ページで料金と無料の条件を読んだ（2027-01-01）。位置は住所から求めた（国土交通省「街区レベル位置参照情報」）
- 載せていないもの: 役所に来た人だけの駐車場、月極、一覧の位置が粗すぎるもの
- 限り: **自治体の一覧には、お店の駐車場や提携の駐車場が書かれていない。** 1軒ずつ確かめたお店（上）だけ、「お店の駐車場」が出る。下のホットペッパーの検索なら、お店ごとの駐車場の説明が出る
- 直し方: JSON の値と、一覧の `as_of`（確かめた日）を直す

## 食べ放題・駐車場の検索（ホットペッパー グルメサーチAPI）
`/food/search`。無料のAPIキーを `.env` の `HOTPEPPER_API_KEY` に入れると使える（入れなければ、検索のページに「まだ使えません」と出るだけ）。
- キーの取り方: https://webservice.recruit.co.jp/register でメールアドレスを登録すると、メールで届く。無料で、カードの登録はない
- 規約に合わせたこと: クレジットを決められた形のまま出す。内容を書き換えない。データベースに保存しない（1時間だけ使い回す）。画像は使わない。キーは画面に出ない
- コード: `frontend/lib/hotpepper.ts`

## ライセンス / 帰属

- **OpenStreetMap (Overpass)**: 表示に「© OpenStreetMap contributors」を明記。ODbL のため
  派生データベースの配布時は条件を確認。各レコードに OSM 要素URLを `source_url` として保存。
- **Wikidata**: CC0。帰属義務はないが、`source_url` に item URL を保存して追跡可能にする。
- **自治体オープンデータ**: 多くは「政府標準利用規約」または CC-BY。利用時は各データセットの
  規約ページを確認し、必要なら帰属を表示。

## 設定（.env）

```env
# ネットワーク収集を止める（fixtureのみ）
COLLECTOR_DISABLE_NETWORK=1

# Overpass / Wikidata エンドポイント（通常は既定でよい）
OVERPASS_URL=https://overpass-api.de/api/interpreter
WIKIDATA_URL=https://query.wikidata.org/sparql

# 自治体等の公開データ（JSON配列を返すURLをカンマ区切り）
# 各要素は fixture と同じ項目: name(必須), lat, lng, prefecture_code,
#   category, subcategory, description, official_url, url, license_note
OPENDATA_JSON_URLS=https://example.jp/spots.json,https://city.example.jp/tourism.json

# RSS / YouTube
RSS_FEEDS=https://example.jp/feed.xml
YOUTUBE_API_KEY=...
```

## プリセットだけで動かす（URLを貼るだけ）

「推奨データセット（観光施設一覧）」標準列に準拠したCSVなら、**マッピング記述は不要**。
`.env` にURLを並べるだけで取り込めます。

```env
OPENDATA_PRESET_URLS=https://cityA.example.jp/kanko.csv,https://cityB.example.jp/spots.csv
OPENDATA_PRESET_ENCODING=utf-8-sig   # Shift_JIS の配布物は cp932
```

`都道府県名` 列から府県コードを自動判定し、名称/緯度/経度/説明/URL/住所を標準列名で取り込みます。
標準に準拠しない列名のデータは、後述の設定ファイルで `mapping` を指定してください。

## 更新機能（定期再収集・差分更新・削除検出）

collector コンテナは常駐し、`COLLECT_INTERVAL_SECONDS`（既定=日次）ごとに全ソースを再収集します。
1回だけ実行するには `RUN_MODE=once`（`./scripts/collect.sh`）。

再収集時の挙動:

| 事象 | 挙動 |
|---|---|
| 同一ソースの同一項目で**内容変化なし** | スキップ（`content_hash` 一致） |
| 同一ソースの同一項目で**内容が変化** | `(source_key, external_id)` で該当行を **UPDATE**（更新） |
| ソースから**消えた項目**（全件スナップショット系のみ） | `status='hidden'` に **ソフト削除**（12: 削除検出） |
| **人手で編集した項目**（Admin の override） | `locked=true` となり収集の更新対象外（人手編集を保護） |

- 更新/削除の件数は `collector_runs.updated` / `pruned` と Admin 画面「収集ジョブ」で確認できます。
- 削除検出は全件を返すソース（fixtures 等）のみ有効。部分取得で誤削除しないよう、
  ネットワーク系（Overpass/Wikidata/dataset URL/RSS/YouTube）は既定で prune しません。

### SNS・他サイトからの取り込み（更新で仕入れる）

更新ジョブは以下の**合法な**ソースからも情報を取り込みます（規約遵守が前提）:

- **他サイト（ニュース/観光協会など）**: `RSS_FEEDS` に RSS を設定（見出し+リンクのみ保存）
- **SNS**: 各プラットフォームの**公式APIのみ**（例: YouTube は `YOUTUBE_API_KEY`）。
  直接スクレイピングはしない（12: 「取得できる技術」と「利用してよいデータ」は別物）
- **自治体オープンデータ**: `OPENDATA_PRESET_URLS` / 設定ファイル

将来 X(Twitter)/Instagram 等を足す場合も、公式API・利用規約・データ利用条件を満たす方法だけを
アダプタとして追加してください（`collector/sources/*.py` に1ファイル追加→ `build_sources` に登録）。

## 自治体オープンデータの追加（列名マッピング）

実データは CSV（Shift_JIS/cp932 も可）や独自の日本語列名で提供されることが多い。
`collector/config/opendata_datasets.json` にデータセット記述を追加するだけで、
**コード変更なし**で取り込める（`opendata_datasets` ソース）。

### データセット記述の例

```jsonc
{
  "key": "osaka_kanko",
  "name": "大阪府 観光施設オープンデータ",
  "enabled": true,
  "url": "https://<配布元で確認した資源URL>.csv",  // ローカル検証は "path": "data/xxx.csv"
  "format": "csv",              // csv | json
  "encoding": "cp932",          // Shift_JIS は cp932 / utf-8-sig など
  "license_note": "CC BY 4.0（配布元で要確認）",
  "mapping_preset": "suishou_kanko",   // 「推奨データセット（観光施設一覧）」標準列に対応
  "mapping": {                          // 追加/上書き。候補列名の先頭一致で採用
    "name": ["名称", "施設名"],
    "lat": ["緯度"], "lng": ["経度"],
    "description": ["説明", "概要"],
    "official_url": ["URL"],
    "prefecture_name": ["都道府県名"],  // 名称→JISコードに自動変換（全47対応）
    "category": ["カテゴリ", "分類"]
  },
  "defaults": { "prefecture_code": "27", "category": "sightseeing" }
}
```

- `mapping_preset: "suishou_kanko"` はデジタル庁「推奨データセット（観光施設一覧）」の
  標準列名（都道府県名/名称/緯度/経度/説明/URL/住所…）に対応。準拠CSVならURLを足すだけ。
- `prefecture_name` 列があれば「大阪府」→ `27` のように**都道府県コードへ自動変換**。
  無ければ `defaults.prefecture_code` を使用。
- 住所しか無い場合は住所を説明にフォールバック。名称が無い行はスキップ。
- 既定の設定ファイルには**動作するローカルサンプル**（`data/sample_kanko.csv`, enabled）と、
  実データ用の雛形（enabled:false, URLを確認して有効化）を同梱。
- `map_rows` はオフライン単体テスト済み（`tests/test_datasets_mapping.py`）。

### 追加手順

1. 対象データセットの**資源URL**と**列名**・**文字コード**・**ライセンス**を配布元で確認。
2. `collector/config/opendata_datasets.json` に記述を追加し `enabled: true`。
3. `./scripts/collect.sh` を実行（`opendata_datasets` が取り込み、重複は自動抑制）。

> 別ファイルで管理したい場合は `.env` の `OPENDATA_CONFIG=/path/to/your.json` を指定。

## 実行

```bash
docker compose up -d --build
./scripts/seed.sh          # 参照データ + 少量seed
./scripts/collect.sh       # 全ソースを1回収集（osm_overpass / wikidata が実データを投入）
./scripts/analyze.sh       # 収集分を含めAI分析
./scripts/rank.sh          # スコア更新
```

`collector_runs` / `collection_errors` は `/api/v1/admin/collector-runs`・`/admin/errors`
または Admin 画面で確認できる。重複は content_hash / 公式URL / 名称+座標距離で抑制される。

## 注意（この開発環境について）

CI/サンドボックスによっては egress ポリシーで Overpass/Wikidata 等が 403 になる場合がある。
その場合ネットワークソースは自動的に degrade（`collection_errors` に記録）し、fixture ソース
だけで日次ジョブは成功する。実データ取得は通常の Docker 実行環境（外部到達可）で行うこと。

## イベント（自治体のオープンデータを自動収集）

多くの自治体が使うカタログ [BODIK](https://data.bodik.jp/) の検索APIで「イベント」のデータセットを探し、CSVを読み込む（`collector/sources/bodik_events.py`）。**設定もAPIキーも不要**で、新しい月のファイルや新しく公開した自治体も自動で対象になる。

| 設定（任意） | 内容 |
|---|---|
| `EVENT_PREFECTURES` | 対象の都道府県コード。空なら関西（25〜30） |
| `OPENDATA_EVENT_URLS` | BODIK 以外で公開しているイベントCSVのURL（標準の列名のもの）。利用条件は各自で確認 |

- **利用条件**: CC BY / CC0 / PDL のデータだけを使い、画面に出典を表示する。画像は、行にライセンスの記載があるものだけ使う。
- **取得の間隔**: 1件ごとに12秒空ける。BODIK は、ゆっくり取得しても一時的に 403 で断ることがあるため、断られたファイルは後回しにして最大3巡する。1回の収集に3〜10分ほどかかる。それでも取れないものは翌日の収集に回り、その間も登録済みのイベントは残る。
- **ふるい分け**: 健診・相談・講座・募集など旅行に関係しないものと、終了・中止のものは取り込まない。規則は `collector/event_rules.py`。
- **更新**: 毎回の収集で内容を更新し、一覧から消えたこれからのイベントは非表示にする（`status = 'removed'`）。戻れば再表示する。管理者が編集したもの（`locked`）は変えない。
- **読めないデータ**: 日付の列がない、または「4月頃」のような表記だけのデータは取り込まず、エラーログに残す（例: 寝屋川市）。
- **範囲**: 2026年12月時点で、関西で新しいデータを公開しているのは主に大阪府内の自治体。京都・奈良・和歌山・滋賀・兵庫は、最近更新されたCSVがほとんどない。

## 天気予報（スポット詳細）

[Open-Meteo](https://github.com/open-meteo/open-meteo) の予報APIを使用（APIキー不要、データは CC BY 4.0、画面に出典リンクを表示）。

- **公式ホストAPIの無料利用は非商用のみ**（1日1万回未満）。商用にする場合は自前ホストのURLを `WEATHER_API_URL` に指定するか、`off` で無効化する。
- 取得はサーバー側で1時間キャッシュ。座標は約1km単位に丸めて送る。利用者の情報は送らない。取得できないときは欄ごと表示しない。

## 採用したOSS

| OSS | ライセンス | 用途 |
|---|---|---|
| [Leaflet](https://github.com/Leaflet/Leaflet) 1.9.4 | BSD-2-Clause | 地図（CDNから同梱に変更） |
| [Leaflet.markercluster](https://github.com/Leaflet/Leaflet.markercluster) 1.5.3 | MIT | 地図の多数ピンをまとめて表示 |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) 3.14 | MIT | 収集時、同じ公式URLを持つスポットの名前比較 |
| [Open-Meteo](https://github.com/open-meteo/open-meteo) | API利用（データ CC BY 4.0） | 天気予報 |

見送り: pykakasi（GPL-3.0）、[PGroonga](https://pgroonga.github.io/) / [pg_bigm](https://github.com/pgbigm/pg_bigm)（2文字の日本語検索がさらに速くなるが、DBイメージの差し替えが必要）。

## 公式ページの見張り（`/admin/pages`）
手で確かめた値は、公式ページが変わると古くなる。収集プログラムが週に1度ページを読み、料金・時間・休みの行だけを前回と比べて、変わったものを管理画面の「公式ページ」に出す（`collector/pages.py`）。
- 対象: `checked.json` の `facts` のページと、これから60日以内に始まるイベントの公式ページ（最大60件）
- 保存するのは、料金・時間・休みの行の文字だけ。写真や本文は保存しない。`robots.txt` で断っているページは読まない。同じサイトには1ページずつ、2秒以上あけて尋ねる
- **値は自動では変えない。** 変わった理由が値上げか期間限定かは、プログラムには分からない。人が公式ページを開き、違っていれば「直す」で直して「確認した」を押す
- プログラムで読めないページ（`checked.json` の `unread`、読むのに失敗したページ）も同じ画面に並ぶ。名前を押すと公式ページが開く
- 「全部を今すぐ更新」: すべての情報源の収集と、公式ページの読み直しを、すぐに始める。1分以内に収集プログラムが受け取る
- イベントの日時や料金は、ふだんは毎日の収集で公開データの新しい内容に変わる。見張りは、公開データより先に公式ページが変わったときに気づくためのもの
