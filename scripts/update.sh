#!/usr/bin/env bash
# 最新版を反映する。これ1つで、取得・バックアップ・データベースの更新・再起動・点検まで行う。
#
#   ./scripts/update.sh
#
# 途中で失敗したら、そこで止まる。データを変える前に必ずバックアップを取る。
set -euo pipefail
cd "$(dirname "$0")/.."

step() { echo; echo "==> $*"; }
stop() { echo; echo "中止しました: $*" >&2; exit 1; }

# In a function, so that bash has read all of it before git replaces this file.
main() {
    [ -f .env ] || stop ".env がありません。README の「セットアップ」を先に行ってください"

    if [ "${1:-}" != "--pulled" ]; then
        step "1/5 最新版を取得"
        git pull --ff-only || stop "最新版を取得できませんでした。上の表示を確認してください（データは変わっていません）"
        exec ./scripts/update.sh --pulled # the rest as the new version does it
    fi

    step "2/5 新しいプログラムを準備（数分かかることがあります）"
    docker compose build || stop "準備に失敗しました。今までのサイトはそのまま動いています"

    step "3/5 バックアップ"
    docker compose up -d --wait postgres || stop "データベースが起動しません"
    ./scripts/backup.sh || stop "バックアップに失敗しました。データは変えていません"

    step "4/5 データベースを更新して再起動"
    ./scripts/migrate.sh >/dev/null || stop "データベースを更新できませんでした。今までのサイトはそのまま動いています"
    docker compose up -d
    docker compose up -d --wait backend || stop "起動を確認できませんでした。docker compose logs backend を見てください"

    step "5/5 点検"
    ./scripts/check.sh || true
    echo
    echo "反映しました。新しい情報の収集と順位の計算は、このあと裏で進みます（10分ほど）。"
    echo "終わったころに ./scripts/check.sh を実行すると、もう一度点検できます。"
}

main "$@"
exit
