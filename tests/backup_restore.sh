#!/usr/bin/env bash
# Proves that backups can be restored, with the real containers (needs Docker
# and a .env). Uses its own project, volumes and folder: your data is not touched.
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=jtr-backup-test
BACKUP_DIR="$(mktemp -d)"
export BACKUP_DIR
trap 'docker compose down -v --remove-orphans >/dev/null 2>&1; rm -rf -- "${BACKUP_DIR:?}"' EXIT

ok() { echo "  ok: $*"; }
die() { echo "  FAILED: $*" >&2; exit 1; }
psql_db() { docker compose exec -T postgres sh -c 'psql -X -At -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" '"$1"; }
query() { psql_db "-c \"$1\""; }
# Everything a user could lose, plus something the old restore got wrong: rows
# that were changed rather than deleted.
contents() { query "SELECT md5(string_agg(t, '|' ORDER BY t)) FROM (SELECT s::text t FROM spots s UNION ALL SELECT u::text FROM users u UNION ALL SELECT f::text FROM user_favorites f) x"; }
damage() { query "DELETE FROM users; UPDATE spots SET name = 'damaged'; INSERT INTO users (email, password_hash) VALUES ('later@example.com', 'x')" >/dev/null; }
newest() { ls -1 "$BACKUP_DIR" | grep '\.dump$' | sort | tail -n 1; }

echo "== set up"
docker compose up -d --wait postgres >/dev/null 2>&1
for f in seed_kansai seed_events seed_observations; do psql_db "-q" < "database/seeds/$f.sql" >/dev/null; done
query "INSERT INTO users (email, password_hash) VALUES ('keep@example.com', 'x');
       INSERT INTO user_favorites (user_id, spot_id) SELECT u.id, s.id FROM users u, spots s" >/dev/null
before=$(contents)

echo "== back up"
./scripts/backup.sh 2>&1 | grep 'saved' || die "no backup was made"
file=$(newest)
[ "$(stat -c %a "$BACKUP_DIR/$file")" = 600 ] || die "backup is readable by others"
[ "$(query "SELECT status FROM backup_runs")" = ok ] || die "result not recorded"
ok "$file"

echo "== restore undoes deleted, changed and added rows"
damage
[ "$(contents)" != "$before" ] || die "test did not change anything"
./scripts/backup.sh restore "backups/$file" --yes >/dev/null 2>&1 || die "restore failed"
[ "$(contents)" = "$before" ] || die "data differs after the restore"
[ "$(query "SELECT count(*) FROM pg_database WHERE datname LIKE '%_before_restore_%'")" = 1 ] || die "previous data was not kept"
[ "$(query "SELECT PostGIS_Version() IS NOT NULL AND EXISTS (SELECT 1 FROM spots WHERE ST_DWithin(location, location, 1))")" = t ] || die "PostGIS does not work"
ok "identical to the backup; previous data kept"

echo "== a damaged file changes nothing"
bad="${file%-*}-000000.dump"
head -c 20000 "$BACKUP_DIR/$file" > "$BACKUP_DIR/$bad"
if ./scripts/backup.sh verify "$bad" >/dev/null 2>&1; then die "verify accepted a damaged file"; fi
if ./scripts/backup.sh restore "$bad" --yes >/dev/null 2>&1; then die "restore accepted a damaged file"; fi
[ "$(contents)" = "$before" ] || die "the damaged file changed the data"
rm -f -- "${BACKUP_DIR:?}/${bad:?}"
ok "rejected"

echo "== files from the first version of backup.sh"
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP_DIR/old-format.sql.gz"
damage
./scripts/backup.sh restore old-format.sql.gz --yes >/dev/null 2>&1 || die "restore failed"
[ "$(contents)" = "$before" ] || die "data differs after the restore"
ok "restored"

echo "== old backups are thinned out, other files are left alone"
db="${file%-????????-??????.dump}"
for days in 3 4 5 6 7 8 9 10 16 23 30 37 60 90; do
  : > "$BACKUP_DIR/$db-$(date -u -d "$days days ago" +%Y%m%d)-010000.dump"
  : > "$BACKUP_DIR/$db-$(date -u -d "$days days ago" +%Y%m%d)-020000.dump"
done
: > "$BACKUP_DIR/my-notes.txt"
./scripts/backup.sh >/dev/null 2>&1 || die "backup failed"
left=$(ls -1 "$BACKUP_DIR" | grep -c '\.dump$')
[ "$left" -ge 8 ] && [ "$left" -le 13 ] || die "$left backups left"
if ls "$BACKUP_DIR" | grep -q -- '-010000.dump'; then die "kept the older of two on one day"; fi
[ -e "$BACKUP_DIR/$file" ] || die "removed a backup from today"
[ -e "$BACKUP_DIR/my-notes.txt" ] && [ -e "$BACKUP_DIR/old-format.sql.gz" ] || die "removed a foreign file"
ok "$left left"

echo "== the service works on its own, and a failure is visible"
rm -f -- "${BACKUP_DIR:?}"/*.dump
docker compose up -d backup >/dev/null 2>&1
for _ in $(seq 30); do [ -n "$(newest)" ] && break; sleep 1; done
[ -n "$(newest)" ] || { docker compose logs backup; die "no automatic backup"; }
docker compose exec -T backup /scripts/tool.sh health || die "unhealthy after a backup"
kept=$(newest)
docker compose stop postgres >/dev/null 2>&1
if docker compose exec -T backup /scripts/tool.sh now >/dev/null 2>&1; then die "success reported without a database"; fi
[ "$(newest)" = "$kept" ] && [ ! -e "$BACKUP_DIR/in-progress.partial" ] || die "a failed run left something behind"
touch -d '3 days ago' "$BACKUP_DIR/$kept"
if docker compose exec -T backup /scripts/tool.sh health; then die "healthy without a recent backup"; fi
ok "automatic backup, failure reported, earlier backup kept"

echo "All backup checks passed."
