#!/usr/bin/env bash
# 点検: このサイトが目的どおりに動いているかを調べ、足りないことの直し方を表示する。
# 表示された内容は、そのまま貼って相談に使える（鍵や個人情報は入らない）。
set -uo pipefail
cd "$(dirname "$0")/.."

if ! docker compose exec -T backend true 2>/dev/null; then
    echo "[要対応] サイトが動いていません"
    echo "    → docker compose up -d を実行してください"
    docker compose ps -a --format 'table {{.Service}}\t{{.Status}}' 2>/dev/null
    exit 1
fi
docker compose exec -T backend python -m app.checkup
