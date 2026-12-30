#!/usr/bin/env bash
# Proves that ./scripts/update.sh brings a running site to the newest version,
# with the real containers (needs Docker and a .env). Works on a copy with its own
# project, volumes and folder; uses ports 3000 and 8000.
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=jtr-update-test
WORK="$(mktemp -d)"
BACKUP_DIR="$WORK/backups"
export BACKUP_DIR
trap '(cd "$WORK/site" && docker compose down -v --remove-orphans) >/dev/null 2>&1; rm -rf -- "${WORK:?}"' EXIT

ok() { echo "  ok: $*"; }
die() { echo "  FAILED: $*" >&2; tail -n 40 "$WORK/log" >&2 || true; exit 1; }
query() { (cd "$WORK/site" && docker compose exec -T postgres sh -c "psql -X -At -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c \"$1\""); }
commit() { git -C "$1" add -A && git -C "$1" -c user.name=test -c user.email=test@example.com commit -qm "$2"; }

echo "== a site that is one version behind"
mkdir -p "$BACKUP_DIR"
git clone -q --bare . "$WORK/remote.git"
git -C "$WORK/remote.git" branch -f release HEAD
git clone -q -b release "$WORK/remote.git" "$WORK/site"
git clone -q -b release "$WORK/remote.git" "$WORK/new"
{ cat .env; echo "COLLECTOR_DISABLE_NETWORK=1"; } > "$WORK/site/.env"
(cd "$WORK/site" && docker compose up -d --wait postgres) >"$WORK/log" 2>&1 || die "database did not start"
query "INSERT INTO users (email, password_hash) VALUES ('keep@example.com', 'x')" >/dev/null
echo "CREATE TABLE IF NOT EXISTS update_worked (id int);" > "$WORK/new/database/migrations/9999_test.sql"
commit "$WORK/new" "new version" && git -C "$WORK/new" push -q origin release

echo "== update"
"$WORK/site/scripts/update.sh" >"$WORK/log" 2>&1 || die "update.sh failed"
[ "$(query "SELECT to_regclass('update_worked')")" = update_worked ] || die "the new migration was not applied"
[ "$(query "SELECT count(*) FROM users")" = 1 ] || die "data was lost"
ls "$BACKUP_DIR" | grep -q '\.dump$' || die "no backup was made first"
grep -q 'の点検結果' "$WORK/log" || die "no checkup at the end"
curl -fsS http://localhost:8000/health >/dev/null || die "the API does not answer"
curl -fsS --retry 10 --retry-delay 2 --retry-all-errors http://localhost:3000/ >/dev/null || die "the site does not answer"
sed -n '/の点検結果/,$p' "$WORK/log"
ok "updated, backed up, checked"

echo "== an update that cannot be taken changes nothing"
echo x > "$WORK/site/local.txt" && commit "$WORK/site" "local change"
echo y > "$WORK/new/other.txt" && commit "$WORK/new" "newer version" && git -C "$WORK/new" push -q origin release
if "$WORK/site/scripts/update.sh" >"$WORK/log" 2>&1; then die "it should have stopped"; fi
grep -q '中止しました' "$WORK/log" || die "no explanation was given"
[ ! -e "$WORK/site/other.txt" ] || die "files were changed"
ok "stopped with an explanation"
