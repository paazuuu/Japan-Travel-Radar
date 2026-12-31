# Findings & Decisions

## Requirements (00/03/13/17 由来)
- 対象は関西（大阪/京都/兵庫/奈良/滋賀/和歌山、必要に応じ三重）
- 全国展開を妨げないスキーマ（region_id / prefecture_id / city_id を保持）
- すべての重要データに source_url / source_type / collected_at 相当を持たせる
- MVP1 完了条件: 関西スポット登録 / 地理検索 / 近隣店舗検索 / 出典URL確認

## データモデル要点（03 / 17）
- 階層: regions → prefectures → cities →（spots / restaurants / events）
- spots.location / restaurants.location / events.location は **GEOGRAPHY(POINT, 4326)**
  （距離をメートルで扱えるため geometry ではなく geography を採用）
- spots: name(_en/_zh), description, category, subcategory, best_season,
  recommended_stay_minutes, estimated_budget_min/max, access_text, official_url,
  source_id, source_url, status, timestamps
- restaurants: category, price_min/max, fish/meat/vegetarian/vegan/local_specialty(bool),
  reservation_url, official_url, source_url
- sources: source_type, source_name, source_url, license_note, collection_method, last_collected_at
- events: name, location, start_at, end_at, category, official_url, source_url
- spot_tags(spot_id, tag), food_tags(restaurant_id, tag, confidence, source_url)
- 後続: trend_scores(MVP4), observations/recommendations(MVP3-4), travel_plans(MVP6)

## 必須インデックス（03）
- location GIST / prefecture_id / city_id / category / updated_at /（trend_score+score_date は MVP4）

## API（13）
- Base `/api/v1`。MVP1 対象: GET /spots, GET /spots/{id}, GET /spots/nearby,
  GET /restaurants, GET /restaurants/nearby, GET /search?q=

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| location は GEOGRAPHY(POINT,4326) | 仕様準拠。ST_DWithin/ST_Distance がメートルで扱え近傍検索が簡潔 |
| UUID 主キー (gen_random_uuid) | 仕様準拠。pgcrypto は PostGIS イメージに同梱 |
| city は当面 NULL 許容 | MVP1 は prefecture 単位で十分、city マスタは段階導入 |
| seed は実在の代表スポットを中心に投入 | 地理検索の動作実証を優先。100件到達は MVP2 collector / 追加投入で拡張 |

## Issues Encountered
| Issue | Resolution |
|-------|------------|
| 100件+ の実データ手入力は誤りが入りやすい | MVP1 は代表データで検索を実証、件数拡張は collector 側へ委譲 |

## Resources
- 仕様: 03_MVP1_DATABASE.md, 17_DATA_MODEL_DETAIL.md, 13_API_SPEC.md
- 既存: database/migrations/0001_init_postgis.sql（postgis, pg_trgm 有効化）

## 高速化で分かったこと（2026-12-24）
- `similarity(col, q) > x` は索引を使えない。`col % q` と `pg_trgm.similarity_threshold` なら使える。
- pg_trgm の部分一致索引は3文字以上でのみ有効。「京都」のような2文字は列の走査になる。
- 2テーブルにまたがる OR は索引を使えないので UNION に分ける。`ILIKE` は `LIKE` の約4倍遅い。
- `NEXT_PUBLIC_*` はビルド時に埋め込まれる。コンテナ起動時の環境変数では変わらない。
- Open-Meteo はサンドボックスから接続できず、モックで検証した。実APIでの表示確認は未実施。

## イベントのオープンデータ（2026-12-25）
- BODIK のファイル取得は、12秒間隔でも 403 が1〜2分続くことがある（理由は不明。間隔だけでは説明できない）。後回しにして取り直すと取れる。
- 自治体の「イベント一覧」には健診や講座が多く、そのままでは旅行に使えない。
- ID 列は空や振り直しがあるので、名前・開始日・会場から識別子を作る。
- 日付は 2026-12-01 / 2026/4/1 / 令和7年1月14日 / 4月頃 が混在。9999-12-31 は「なし」の意味。
- 大阪市（data.city.osaka.lg.jp）は、この環境から TLS 接続が途中で切れて確認できなかった。

## Next.js 15.5 と loading.tsx（2026-12-25）
- `app/loading.tsx` があると、検索条件だけが変わる移動（`?kind=…`）で、通信は成功しても画面が切り替わらないことがある（実測: 失敗 14/24、23/24）。外すと失敗は 165回中0回。**戻さないこと。**
- 地図のアニメーション中にピンを入れ替えると表示が欠ける（markercluster）。自動の移動は `animate: false` にする。
- 件数だけを見るテストでは、地図にピンが出ていないことに気づけない。表示範囲内の要素を数えるか、目で見る。

## 営業時間・料金・写真の実データ（2026-12-25）
- 以前の Wikidata の検索は**常に0件**だった。日本語ラベル（`"京都府"@ja`）を言語なしの文字列と `IN` で比べていたため。1回で全部を調べると60秒の制限にかかるので、場所→種類→詳細の3回に分ける。
- 以前の OSM の検索（`out center 120`）は、番号順の先頭120件を返すだけ。京都府は5,766件あり、先頭は石碑ばかり。寺社は対象外だった。
- 料金は OSM にほとんどない（京都府5,766件中6件）。自治体の「観光施設一覧」が頼り。京都府は1,631件中559件、大阪府は2,012件中268件で大人料金を読み取れた。
- 京都府の一覧は2022年4月のまま。古い料金があるので、3年より古い一覧は OSM より後回しにし、画面に「いつ時点か」を出す。
- 自治体の一覧の画像にはライセンスの記載がないので使わない。OSM の `image` タグも、写真共有サイトのページで使えない。
- `overpass-api.de` は、この環境からは接続が切られる。予備サーバーも混雑で 504 が多く、壊れた JSON が返ることもある。どちらも間を置いて再試行する。
- Wikimedia は、連絡先のない User-Agent を 403 で断る（公開の方針）。
- `tourism=attraction` には、遊園地の中の乗り物も含まれる（`attraction=*` が付く）。

## 地図の図と書体（2026-12-29）
- 府県の形は、npm の `jpn-atlas` に入っている元データ（地球地図日本 2.2）を mapshaper で切り出した。作り方は `frontend/scripts/build-map.mjs` の先頭にある。
- 日本語の書体は124個に分かれていて、画面に出る漢字の分だけ読み込む。初めて開くときはトップで約1.3MB、2回目からは保存済みのものを使う。

## 飲食店の実データ（2026-12-29）
- 自治体の「観光施設一覧」は寺・宿・店が混ざっていて種別の列がない。名前、品書きの料金、説明の書き出しで飲食店を見分ける。29件の一覧のうち、飲食店があったのは4件だけ。
- 京都府の一覧は、休みの曜日を「利用可能曜日」の列に「休日：水曜日」と書いている。
- `overpass.private.coffee` は混雑時に `Retry-After: 19511`（約5.4時間）を返す。長い待ち時間は守り、その回は聞かない。
- Geofabrik（download.geofabrik.de）は許可しても、この環境からは接続が切られる。

## 目的からの見直し（2026-12-30）
- 成功条件を毎回同じ言葉で試していたため、ほかの言葉が効かないことに気づけなかった。`scripts/check.sh` は成功条件を、テストはほかの言葉も試す。
- 1文字の規則（島・港・山・城）は地名に当たりやすい。規則を変えたら、変更前後の分類を全件で比べる。
- 検証用のデータでは清水寺が2件になるが、読み込みが重複の確認を通らないため。実際の収集では1件にまとまる。
- `git pull` は実行中のスクリプト自身も書き換える。`update.sh` は中身を関数に入れ、取得のあと新しい版で動き直す。

## 同梱の観光地（2026-12-30）
- 一覧の座標は、書き方が正しくても場所が違うことがある。府県の範囲に入るかをテストで確かめる。度分秒かどうかは、小数点の後の4桁が分・秒として読める行の割合で分かる（普通の一覧は約1割、堺市は96%）。
- 一覧の説明文には、お知らせや申込方法が混ざる。古い一覧の「当面の間」も残ったまま。

## 旅プランの近さ（2026-12-30）
- 有名さは、収集が進むと Wikipedia の言語数で最大60点増える。最初のデータだけで重みを決めると、使っているサイトでは効かない。知名度を足したデータでも測る。
- 「料金不明を避ける」を常に効かせると、料金の載っていない和歌山から遠くへ出てしまう。予算を超えそうなときだけにする。
- 測っている間に `git stash` をすると、新旧のコードが混ざる。順番に測る。

## 兵庫県のデータ（2026-12-31）
- BODIK で「観光施設一覧」があるのは福崎町と丹波市だけ。神戸市・姫路市は載っていない。
- 地図の施設は、閉園・長期休館しても長く残る。人の行く施設は、入れる前に休館と閉園を調べる。
- 使用中のサイトに「竹田城跡」と「竹田城」が並んでいたら、管理画面で片方を隠す。
- 収集を通しで再現するときは `find_photos` も外す。`COLLECTOR_DISABLE_NETWORK` では写真の検索は止まらない。

## 調べたが、まだサイトに載せていない場所（2026-12-31 時点）
位置（地図データ）が取れしだい `checked.json` に移し、ここから消す。興福寺の値は、公式サイトを安全に開けないため、検索に出た公式ページの内容。

| 場所 | 料金 | 営業時間 | 注意 |
|---|---|---|---|
| [興福寺](https://www.kohfukuji.com/info/info-guide/) | 中金堂・東金堂・国宝館の共通券 大人 1,600円、中高生 1,100円、小学生 600円。一つずつなら 大人は中金堂と東金堂が 500円、国宝館が 900円 | 09:00-17:00 | 受付は16:45まで |
| [元興寺](https://gangoji-tera.or.jp/about/) | 大人 700円、中高生 500円、小学生 300円。秋の特別展のときは100円ずつ高い | 09:00-17:00 | 受付は16:30まで |
| [三井寺](https://miidera1200.jp/information) | 大人 800円、中高生 500円、小学生 300円 | 09:00-16:30 | 受付は16:00まで |
| [石山寺](https://www.ishiyamadera.or.jp/guide/fee) | 大人 600円、中高生 350円、小学生 250円。本堂の内陣は別に 500円、豊浄殿（春と秋）は別に 300円 | 08:00-16:30 | 入山は16:00まで。本堂の内陣は9:00〜16:00で、1月1〜3日など休む日が多い |
| [日吉大社](https://hiyoshitaisha.jp/) | 大人 500円、中高生 300円、小学生以下 無料 | 09:00-16:00 | 開門は6:00（10〜3月は7:00） |
| [西明寺](https://saimyouji.com/information/) | 高校生以上 800円、中学生 500円、小学生 300円 | Mar 21-Dec 09 08:30-17:00; Dec 10-Mar 20 08:30-16:30; Dec 31 08:30-15:00 | 受付は30分前まで |
| [金剛輪寺](https://kongourinji.jp/precinct) | 高校生以上 800円、中学生 300円、小学生 200円 | 08:30-17:00 | 受付は16:30まで |
| [永源寺](https://eigenji-t.jp/2026/12/31/%e6%b0%b8%e6%ba%90%e5%af%ba%e5%b9%b4%e5%a7%8b%e3%81%ae%e3%81%94%e6%a1%88%e5%86%85/) | — | 09:00-16:00 | 紅葉の時期などは変わる |
| [熊野本宮大社](https://www.hongutaisha.jp/) | 参拝は無料。宝物殿は 大人 300円、小人 100円 | 07:00-17:00; 2027 Jan 01 00:00-17:00 | 宝物殿は土日と祝日の9:00〜12:00と13:30〜16:00だけ開く |
| [MIHO MUSEUM](https://www.miho.jp/en/information/) | 大人 1,300円、高校生・大学生 1,000円、小中学生 無料 | Tu-Su 10:00-17:00; Mo off "祝日なら翌平日"; PH 10:00-17:00; 2026 Dec 31-2027 Mar 12 off; 2027 Jun 14-2027 Dec 31 unknown "公式サイトの開館日程で確認" | 入館は16:00まで。月曜が祝日のときは開いて、次の平日が休み。展覧会のない期間は休み。次に開くのは2027年3月13日〜6月13日 |
| [熊野速玉大社](https://kumanohayatama.jp/) | — | 06:00-17:00 | 神宝館は9:00〜16:00 |
| [京都大学白浜水族館](https://www.seto.kyoto-u.ac.jp/shirahama_aqua/%e6%96%bd%e8%a8%ad%e6%83%85%e5%a0%b1/%e9%96%8b%e9%a4%a8%e6%99%82%e9%96%93%e3%83%bb%e5%85%a5%e9%a4%a8%e6%96%99/) | 高校生以上 600円、小中学生 200円 | 09:00-17:00 | 入館は16:30まで |
| [根来寺](https://www.negoroji.org/keidai-annai.html) | 中学生以上 500円、小学生以下 無料 | Apr-Oct 09:10-16:30; Nov-Mar 09:10-16:00 | 10月下旬は、大師堂・大塔・大伝法堂を見られないことがある。2027年1月1〜5日は入山無料（大塔・大伝法堂は 300円） |
| [高野山霊宝館](https://reihokan.or.jp/riyo/) | 一般 1,300円、高校生・大学生 800円、小中学生 600円 | 09:00-17:00; Dec 29-Jan 03 unknown "年末年始"; 2026 Dec 28-2026 Dec 31 off | 入館は16:30まで。展示替えの休みもある |
| [くじらの博物館](https://www.kujirakan.jp/use/) | 高校生以上 1,800円、小中学生 900円、70歳以上 1,700円 | 08:30-17:00 | 天気などで休むことがある |
| [南方熊楠記念館](https://www.minakatakumagusu-kinenkan.jp/how_to_use/open) | 高校生以上 700円、小中学生 300円 | Fr-We 09:00-17:00; Th off; Dec 31-Jan 01 off | 入館は16:30まで。春休み・夏休み・大型連休は木曜も開く |
| [三段壁](https://sandanbeki.com/cave/) | 見るだけなら無料。三段壁洞窟 中学生以上 1,500円、小学生 750円 | — | — |
| [道成寺](https://dojoji.com/info) | 境内は無料。宝仏殿と絵とき説法 中学生以上 700円、小学生 350円 | 09:00-17:00 | 絵とき説法は16:00まで |
| [串本海中公園](https://www.kushimoto.co.jp/guide_access.php) | — | 09:00-16:30; Jul 22-Aug 31 09:00-17:00 | 入館は30分前まで |
| [熊野那智大社](https://kumanonachitaisha.or.jp/pavilion/houmotsuden/) | 宝物殿 大人 300円、小人 200円 | 受付はおおむね 08:00-16:30 | 宝物殿は8:30〜15:30で水曜休み |
| [飛瀧神社（那智の滝の御瀧拝所舞台）](https://kumanonachitaisha.or.jp/pavilion/waterfall/) | 大人 500円、小中学生 200円 | 08:00-16:00 | 登録済みの「那智の滝」に使う |

- 閉まっている: 和歌山県立紀伊風土記の丘の資料館（新館の工事で 2028年ごろまで休館）、奈良県立民俗博物館（展示を休止）。どちらも載せない
- 公式ページをプログラムで読めない: 西教寺（古い通信方式）、百済寺（つながらない）、佐川美術館（自動の読み取りを断る。2026-07-01 に再開。料金は展覧会ごと）
