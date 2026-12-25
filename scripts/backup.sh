#!/usr/bin/env bash
# PostgreSQL backups (15). The `backup` service already makes one every day;
# this is for doing things by hand.
#
#   ./scripts/backup.sh                 back up now
#   ./scripts/backup.sh list            show the backups
#   ./scripts/backup.sh verify FILE     prove that a backup can be restored
#   ./scripts/backup.sh restore FILE    replace the database with a backup
set -euo pipefail
cd "$(dirname "$0")/.."

tool() { docker compose run --rm -T backup "$@"; }

cmd="${1:-backup}"
case "$cmd" in
  backup) tool now ;;
  list) tool list ;;
  verify) tool verify "${2:?usage: $0 verify FILE}" ;;
  restore)
    file="${2:?usage: $0 restore FILE}"
    echo "This replaces the current database with: ${file##*/}"
    echo "Changes made since that backup will no longer be visible. The current"
    echo "data is kept in a separate database, so this can be undone."
    if [ "${3:-}" != "--yes" ]; then
      read -r -p "Type 'restore' to continue: " answer
      [ "$answer" = restore ] || { echo "Cancelled. Nothing was changed."; exit 1; }
    fi
    # Restart exactly what was running, whatever happens.
    mapfile -t running < <(docker compose ps --services --status running | grep -xE 'backend|collector|worker' || true)
    if [ "${#running[@]}" -gt 0 ]; then
      trap 'docker compose start "${running[@]}"' EXIT
      docker compose stop "${running[@]}"
    fi
    tool restore "$file"
    echo "==> Bringing an older backup up to the current schema"
    ./scripts/migrate.sh
    echo "==> Restore complete"
    ;;
  *) sed -n '2,9p' "$0" >&2; exit 1 ;;
esac
