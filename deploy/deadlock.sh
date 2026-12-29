#!/usr/bin/env bash
# Runs DEADLOCK on one Linux server with Docker. Guide: docs/DEPLOYMENT.md
#
#   ./deadlock.sh init                 make deploy/.env with new passwords, once
#   ./deadlock.sh start                build this version, migrate, start, check
#   ./deadlock.sh update               the same for a newer version, with a backup first
#   ./deadlock.sh rollback             back to the version before the last update
#   ./deadlock.sh check                is the configuration fit for the internet?
#   ./deadlock.sh smoke [--ca FILE]    does the website work, seen from outside?
#   ./deadlock.sh status | logs [name] | stop
#   ./deadlock.sh clean                delete expired cases now
#   ./deadlock.sh backup               one encrypted, tested backup
#   ./deadlock.sh restore NAME INTO    into a new database, never over an existing one
#
# Nothing here deletes the database. It prints no password.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
HISTORY=.releases # One line for each version that was started here, the newest last.

fail() { echo "Not done: $*" >&2; exit 1; }
say() { echo "== $*"; }
compose() { docker compose --env-file .env --file compose.yml "$@"; }
tools() { compose run --rm --no-TTY tools "$@"; }

# One value of .env, without running the file as a program.
setting() { sed -n "s/^$1=//p" .env | tail -n 1; }

settings_exist() {
  [ -f .env ] || fail "there is no deploy/.env. Run: ./deadlock.sh init"
  [ "$(setting SITE_ADDRESS)" != "" ] || fail "set SITE_ADDRESS in deploy/.env"
}

version_of_files() { git rev-parse --short=12 HEAD; }
running_version() {
  [ -s "$HISTORY" ] || fail "nothing was started yet"
  tail -n 1 "$HISTORY"
}
use_running() { settings_exist; RELEASE=$(running_version); export RELEASE; }

init() {
  [ ! -e .env ] || fail "deploy/.env exists already, and nothing was changed"
  local content secret
  content=$(cat .env.example)
  for name in OWNER_PASSWORD APP_PASSWORD; do
    secret=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
    content=${content/"$name=CHANGE_ME"/"$name=$secret"}
  done
  (umask 077; printf '%s\n' "$content" > .env)
  say "Made deploy/.env, readable only by you. Now set SITE_ADDRESS in it."
}

build() {
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    say "WARNING: files differ from the commit $RELEASE"
  fi
  say "Building $RELEASE"
  compose --profile tools build
}

prepare_backup_folder() {
  local folder
  folder=$(setting BACKUP_FOLDER)
  # Only the user of the tools may look into it. Docker creates a missing folder.
  docker run --rm --user 0 --network none --volume "${folder:-/var/backups/deadlock}:/backups" \
    "deadlock-tools:$RELEASE" sh -c 'chown 10001 /backups && chmod 700 /backups'
}

bring_up() {
  say "Database"
  compose up --detach --wait --quiet-pull database
  tools python -m alembic upgrade head
  tools psql --quiet --file ops/app_role.sql
  say "Everything else"
  compose up --detach --wait --quiet-pull --remove-orphans
}

remember() {
  if [ ! -s "$HISTORY" ] || [ "$(tail -n 1 "$HISTORY")" != "$1" ]; then
    echo "$1" >> "$HISTORY"
  fi
}

start() {
  settings_exist
  RELEASE=$(version_of_files); export RELEASE
  if [ -s "$HISTORY" ] && [ "$(running_version)" != "$RELEASE" ]; then
    fail "another version was started before. Use: ./deadlock.sh update"
  fi
  build
  prepare_backup_folder
  bring_up
  remember "$RELEASE"
  check
}

check() {
  use_running
  compose exec --no-TTY backend python -m app.check_production
}

status() {
  use_running
  echo "Version $RELEASE"
  compose ps
  compose exec --no-TTY backend python -c \
    "from urllib.request import urlopen as u; print(u('http://127.0.0.1:8000/health/ready').read().decode())"
}

smoke() {
  use_running
  local site options=()
  site=$(setting SITE_ADDRESS)
  if [ "${1:-}" = "--ca" ]; then
    options=(--volume "$(realpath "$2"):/ca.crt:ro")
    set -- --ca /ca.crt
  fi
  docker run --rm --network host "${options[@]}" "deadlock-tools:$RELEASE" \
    python -m app.smoke_test "https://$site" "$@"
}

backup() {
  use_running
  tools sh ops/backup.sh
}

update() {
  use_running
  local before=$RELEASE
  RELEASE=$(version_of_files)
  [ "$before" != "$RELEASE" ] || fail "these files are the running version. First: git checkout <release>"
  build
  say "Backup before the update, by the old version"
  RELEASE=$before tools sh ops/backup.sh
  bring_up
  remember "$RELEASE"
  check
}

rollback() {
  use_running
  local before
  before=$(tail -n 2 "$HISTORY" | head -n 1)
  [ "$before" != "$RELEASE" ] || fail "there is no version before this one"
  docker image inspect "deadlock-backend:$before" "deadlock-frontend:$before" > /dev/null \
    || fail "the images of $before are gone. Check out that version and use: ./deadlock.sh update"
  RELEASE=$before; export RELEASE
  say "Back to $RELEASE. The tables stay as they are."
  compose up --detach --wait --remove-orphans
  sed -i '$d' "$HISTORY"
  status
}

restore() {
  [ $# -eq 2 ] || fail "use: ./deadlock.sh restore FILE_NAME NEW_DATABASE"
  use_running
  case $1 in *.age) fail "decrypt it first: see docs/DEPLOYMENT.md" ;; */*) fail "give only the name" ;; esac
  tools python -m app.backup restore "/backups/$1" --into "$2"
  tools env PGDATABASE="$2" psql --quiet --file ops/app_role.sql
  say "Restored next to the database in use. To switch to it: docs/DEPLOYMENT.md"
}

command=${1:-help}
[ $# -eq 0 ] || shift
case $command in
  init | start | update | rollback | check | smoke | status | backup | restore) "$command" "$@" ;;
  clean) use_running; compose exec --no-TTY backend python -m app.cleanup_sessions "$@" ;;
  logs) use_running; compose logs --tail 200 "$@" ;;
  stop) use_running; compose stop ;;
  *) sed -n '2,16s/^# \{0,1\}//p' "$(basename "${BASH_SOURCE[0]}")" ;;
esac
