# スキル

## 画面づくり

[ibelick/skills](https://github.com/ibelick/skills)（コミット `301548b`、MIT、`LICENSE` を参照）から、このサイトの画面づくりに関係する6つをそのまま入れています。
動画・写真・デザイン探し用のスキルは使わないので入れていません。

このプロジェクトでは、先に [`DESIGN.md`](../../DESIGN.md) に従います。次の点はスキルの指示と違います。

- Tailwind CSS や部品ライブラリは使わず、`frontend/app/globals.css` の素の CSS で書く（`baseline-ui` の Stack の項は対象外）
- 府県の6色は飾りではなく地図の凡例なので、「強調色は1つ」の数に入れない

## 考え方（問題さがしと優先順位）

[paazuuu/nuwa-skill](https://github.com/paazuuu/nuwa-skill)（コミット `9ea3fb2`、元は alchaincyf/nuwa-skill、MIT）から、次の3つを中身を変えずに入れています。

| フォルダ | 使うとき |
|---|---|
| `huashu-nuwa` | 人や分野の考え方を調べて、新しいスキルを作る |
| `steve-jobs-perspective` | 画面や機能を見直し、いちばん先に直すものを決める |
| `munger-perspective` | 「どうすれば必ず失敗するか」から逆に考えて、弱い所を探す |

- ほかの見本（12人分）と、調査の下書き（`references/research/`）は入れていない。スキルの文中にある下書きへの案内は、元のリポジトリを見る。
- 公開された発言をもとにした視点で、本人の意見ではない。このサイトの画面や文章に、本人の言葉として載せない。
- `huashu-nuwa` で新しく作るときは、検索を何度も行い、費用と時間がかかる。始める前に必ず確認する（このプロジェクトは課金しない）。
- 新しい版の自動確認は止めてある（`.last-update-check` が `off`）。
- 決めごとは `00_README.md`、`12_DATA_GOVERNANCE.md`、`DESIGN.md` が先。
