#!/usr/bin/env bash
# Database backups. Runs inside the `backup` container (same PostgreSQL version
# as the server); use ./scripts/backup.sh from the host.
#
#   schedule          back up whenever the newest backup is a day old (default)
#   now               back up once
#   list              show the backups
#   verify FILE       prove that a backup can be restored
#   restore FILE      replace the database with a backup
#   health            exit 0 if there is a recent backup
#
# Connection: the usual PGHOST / PGUSER / PGPASSWORD / PGDATABASE.
set -euo pipefail
umask 077 # backups hold e-mail addresses and password hashes

DIR="${BACKUP_PATH:-/backups}"
DB="${PGDATABASE:?}"
INTERVAL_HOURS="${BACKUP_INTERVAL_HOURS:-24}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-7}"
KEEP_WEEKS="${BACKUP_KEEP_WEEKS:-5}"

log() { echo "[backup] $*"; }
fail() { echo "[backup] ERROR: $*" >&2; exit 1; }
sql() { psql -X -q -v ON_ERROR_STOP=1 "$@"; }

# Newest first. Only files this tool names, so nothing else is ever removed.
backups() { find "$DIR" -maxdepth 1 -type f -name "$DB-????????-??????.dump" -printf '%f\n' | sort -r; }

resolve() { # accept "x.dump" as well as "backups/x.dump"
    local file="$DIR/${1##*/}"
    [ -f "$file" ] || fail "no such backup: ${1##*/} (see: list)"
    echo "$file"
}

# Fill database $2 (created here, empty) from backup file $1.
load_into() {
    dropdb --if-exists --force "$2" && createdb --template=template0 "$2" || return 1
    case "$1" in
        # Files made by the first version of scripts/backup.sh.
        *.sql.gz) gunzip -c "$1" | sql -d "$2" -o /dev/null ;;
        *) pg_restore --exit-on-error --no-owner -d "$2" "$1" ;;
    esac
}

# Restore $1 into a throwaway database and print what is in it. With "fresh",
# also fail if a table has data now but none in the backup.
verify() {
    local check="${DB}_restore_check" table live restored summary="" problem=""
    load_into "$1" "$check" || { dropdb --if-exists --force "$check"; return 1; }
    for table in spots users user_favorites travel_plans; do
        restored=$(sql -At -d "$check" -c "SELECT count(*) FROM $table" 2>/dev/null || echo 0)
        summary+="$table=$restored "
        if [ "${2:-}" = fresh ] && [ "$restored" = 0 ]; then
            live=$(sql -At -c "SELECT EXISTS (SELECT 1 FROM $table)" 2>/dev/null || echo f)
            [ "$live" = f ] || problem="$table is empty in the backup but not in the database"
        fi
    done
    dropdb --force "$check"
    [ -z "$problem" ] || { echo "$problem"; return 1; }
    echo "$summary"
}

# Shown on the admin page. Never stops a backup: the table may not exist yet.
record() { # status file size message
    sql -v status="$1" -v file="$2" -v size="$3" -v message="$4" >/dev/null 2>&1 <<'SQL' ||
INSERT INTO backup_runs (status, file, size_bytes, message)
VALUES (:'status', NULLIF(:'file', ''), NULLIF(:'size', '')::bigint, NULLIF(:'message', ''));
DELETE FROM backup_runs WHERE finished_at < now() - interval '90 days';
SQL
        log "could not record the result in the database (run ./scripts/migrate.sh?)"
}

# Keep everything from the last two days, then the newest of each day and week.
prune() {
    local name stamp day week keep two_days_ago
    declare -A days=() weeks=()
    two_days_ago=$(date -u -d '2 days ago' +%Y%m%d%H%M%S)
    while read -r name; do
        stamp="${name#"$DB"-}"; stamp="${stamp%.dump}"
        day="${stamp%-*}"
        week=$(date -u -d "$day" +%G-%V)
        keep=no
        [[ "${stamp/-/}" > "$two_days_ago" ]] && keep=yes
        if [ -z "${days[$day]:-}" ] && [ "${#days[@]}" -lt "$KEEP_DAYS" ]; then days[$day]=1; keep=yes; fi
        if [ -z "${weeks[$week]:-}" ] && [ "${#weeks[@]}" -lt "$KEEP_WEEKS" ]; then weeks[$week]=1; keep=yes; fi
        if [ "$keep" = no ]; then
            rm -f -- "${DIR:?}/${name:?}"
            log "removed old backup $name"
        fi
    done < <(backups)
}

backup() {
    local name file partial size result
    exec 9>"$DIR/.lock"
    flock -n 9 || fail "another backup is running"
    name="$DB-$(date -u +%Y%m%d-%H%M%S).dump"
    file="$DIR/$name"
    # Only becomes a backup once it has been restored successfully. One fixed
    # name, so an interrupted run leaves a single file that the next replaces.
    partial="$DIR/in-progress.partial"
    if ! result=$(pg_dump --format=custom --file="$partial" 2>&1); then
        result="pg_dump failed: ${result:0:500}"
    elif ! result=$(verify "$partial" fresh 2>&1); then
        result="restore check failed: ${result:0:500}"
    else
        result=$(tail -n 1 <<<"$result")
        size=$(stat -c %s "$partial")
        mv -- "$partial" "$file"
        chown --reference="$DIR" "$file" 2>/dev/null || true
        log "saved $name ($((size / 1024)) KB), restore check passed: $result"
        record ok "$name" "$size" "$result"
        prune
        return 0
    fi
    rm -f -- "${partial:?}"
    record failed "" "" "$result"
    echo "[backup] ERROR: $result" >&2
    return 1
}

restore() {
    local file new="${DB}_restoring" old
    file=$(resolve "$1")
    old="${DB}_before_restore_$(date -u +%Y%m%d%H%M%S)"
    log "restoring ${file##*/} into a new database"
    load_into "$file" "$new" || {
        dropdb --if-exists --force "$new"
        fail "restore failed; the current database is unchanged"
    }
    # Swap only now that the restore is complete.
    sql -d postgres -o /dev/null -c \
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('$DB', '$new')"
    sql -d postgres -c "ALTER DATABASE \"$DB\" RENAME TO \"$old\"" || {
        dropdb --if-exists --force "$new"
        fail "the database is still in use; it is unchanged"
    }
    sql -d postgres -c "ALTER DATABASE \"$new\" RENAME TO \"$DB\"" || {
        sql -d postgres -c "ALTER DATABASE \"$old\" RENAME TO \"$DB\""
        fail "could not switch databases; the previous one is back in place"
    }
    log "restored. The previous data is kept in the database: $old"
}

# Age of the newest backup in seconds (huge if there is none).
age() {
    local newest
    newest=$(backups | head -n 1)
    [ -n "$newest" ] || { echo 999999999; return; }
    echo $(($(date +%s) - $(stat -c %Y "$DIR/$newest")))
}

schedule() {
    log "every ${INTERVAL_HOURS}h into $DIR; keeping $KEEP_DAYS daily and $KEEP_WEEKS weekly backups"
    trap 'exit 0' TERM INT
    while true; do
        # Comparing ages, not clock times, catches up after the server was off.
        if [ "$(age)" -ge $((INTERVAL_HOURS * 3600)) ] && ! "$0" now; then
            log "trying again in an hour"
            sleep 3600 & wait $!
        else
            sleep 600 & wait $!
        fi
    done
}

case "${1:-schedule}" in
    schedule) schedule ;;
    now) backup ;;
    list) backups | while read -r f; do printf '%8s KB  %s\n' "$(($(stat -c %s "$DIR/$f") / 1024))" "$f"; done ;;
    verify)
        file=$(resolve "${2:?file}")
        result=$(verify "$file") || fail "this backup cannot be restored"
        log "restore check passed: $result"
        ;;
    restore) restore "${2:?file}" ;;
    health) [ "$(age)" -lt $((INTERVAL_HOURS * 3600 * 2)) ] ;;
    *) fail "unknown command: $1" ;;
esac
