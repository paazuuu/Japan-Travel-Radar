---
version: alpha
name: Travel Radar
description: 関西の旅先を探し、比べ、回り方を決めるためのサイト。
colors:
  bg: "#ffffff"
  wash: "#f3f3ef"
  line: "#cdcdc6"
  control: "#85857d"
  ink: "#161616"
  muted: "#55554f"
  blue: "#00539b"
  blue-deep: "#003d73"
  red: "#b3261e"
  shiga: "#17797c"
  kyoto: "#5f4390"
  osaka: "#c0302a"
  hyogo: "#0b61a0"
  nara: "#96650b"
  wakayama: "#36713a"
typography:
  body:
    fontFamily: BIZ UDPGothic
    fontSize: 1rem
    lineHeight: 1.75
  h1:
    fontFamily: BIZ UDPGothic
    fontSize: 2.1rem
    lineHeight: 1.35
    fontWeight: 700
  h2:
    fontFamily: BIZ UDPGothic
    fontSize: 1.45rem
    lineHeight: 1.35
    fontWeight: 700
  name:
    fontFamily: BIZ UDPGothic
    fontSize: 1.1rem
    lineHeight: 1.45
    fontWeight: 700
rounded:
  base: 3px
---

## Overview

関西の旅先を探し、比べ、回り方を決めるためのサイト。画面の主役は、実際の地図と、料金・時間・距離などの事実。値は `frontend/app/globals.css` と `frontend/scripts/build-map.mjs` にある。

## Colors

- 府県の6色は地図の凡例。同じ府県には、どの画面でも同じ色を使い、ほかの意味には使わない。色だけに頼らず、府県名も必ず文字で出す。
- 青は押せるもの、赤は間違い・注意・お気に入りだけに使う。それ以外は黒と灰色にする。

## Typography

- 文字は16px以上にする。例外はスマホ下部のメニュー名だけ。
- 寸法は rem で書く。利用者がブラウザで文字を大きくしたとき、一緒に大きくなるようにするため。

## Layout

- 一覧は、角丸のカードではなく線で区切った行にする。
- 一覧の形は、比べたいことに合わせる。順位なら番号、日帰りなら距離、食事なら値段、イベントなら日付を一番大きくする。
- ボタンとリンクは、縦横とも44px以上にする。文章の途中のリンクは除く。

## Components

- 場所の写真があれば写真を、なければ府県の形にその場所の点を打った図を出す。
- 旅プランの番号は、時刻表と地図で同じものを使う。

## Do's and Don'ts

- 実物ではない絵や、作った風景のイラストを場所の画像として出さない。
- 絵文字と、飾りのためのアイコンを使わない。
- 影、グラデーション、ぼかしを使わない。
- 「今、行く価値のある」のような宣伝文句を書かない。件数・更新の頻度・分からないことを、そのまま書く。
- 点数が参考値のとき、AIが書いた要約のときは、そうと分かるように書く。
