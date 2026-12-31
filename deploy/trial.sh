#!/usr/bin/env bash
# TEST ONLY, for CI: the whole life of a server, from docs/DEPLOYMENT.md, on a machine that is
# thrown away. It refuses to run where an installation exists. All cases are fictional.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[ "${CI:-}" = "true" ] || { echo "Only for CI: it uses ports 80 and 443 and makes commits."; exit 1; }
if [ -e .env ] || [ -e .releases ]; then echo "There is an installation here. Refused."; exit 1; fi
if docker volume inspect deadlock_database > /dev/null 2>&1; then
  echo "There is a database here. Refused."; exit 1
fi

WORK=$(mktemp -d)
SITE=https://localhost
CA=$WORK/ca.crt
at() { echo; echo "### $*"; }
wrong() { echo "FAILED: $*" >&2; exit 1; }
set_to() { sed -i "s|^$1=.*|$1=$2|" .env; }
value() { sed -n "s/^$1=//p" .env; }
compose() { RELEASE=$(tail -n 1 .releases) docker compose --env-file .env --file compose.yml "$@"; }
web() { curl --silent --show-error --cacert "$CA" --max-time 70 "$@"; }
code() { web --output /dev/null --write-out '%{http_code}' "$@"; }
is() { [ "$2" = "$3" ] || wrong "$1: $2 instead of $3"; echo "ok      $1"; }
owner() { compose run --rm --no-TTY tools psql --tuples-only --no-align --command "$1"; }
listeners() { sudo ss --listening --tcp --numeric --processes | grep -E ':(80|443) ' || echo "nothing"; }
ended() {
  local result=$?
  if [ $result -ne 0 ] && [ -s .env ]; then
    echo "On ports 80 and 443:"; listeners
    docker compose --env-file .env --file compose.yml ps --all || true
    docker compose --env-file .env --file compose.yml logs --no-color --no-log-prefix --tail 90 backend frontend proxy || true
    docker inspect --format '{{.Name}} {{json .State.Health.Log}}' deadlock-backend-1 || true
  fi
  exit $result
}
trap ended EXIT

echo "On ports 80 and 443 before the start:"; listeners
at "Install"
grep "init" <<< "$(./deadlock.sh start 2>&1 || true)" || wrong "it started without settings"
./deadlock.sh init
is "Settings are private" "$(stat -c %a .env)" 600
if grep -q CHANGE_ME .env; then wrong "a password was not replaced"; fi
set_to SITE_ADDRESS localhost
set_to BACKUP_FOLDER "$WORK/backups"
./deadlock.sh start
if ./deadlock.sh init 2> /dev/null; then wrong "init replaced the settings"; fi
compose cp proxy:/data/caddy/pki/authorities/local/root.crt "$CA"
chmod 644 "$CA"

at "The website works from outside"
./deadlock.sh smoke --ca "$CA"
./deadlock.sh status

at "Only the proxy can be reached"
is "Published ports" \
  "$(docker ps --format '{{.Ports}}' | grep -o '0\.0\.0\.0:[0-9]*' | cut -d: -f2 | sort -n | xargs)" "80 443"
for port in 3000 5432 8000 8080 2019; do
  if curl --silent --max-time 3 "http://localhost:$port/" > /dev/null; then wrong "port $port is open"; fi
done
is "A foreign name gets nothing of the website" \
  "$(web --header 'Host: other.example' "$SITE/" | grep -c DEADLOCK || true)" 0

at "The images and containers"
for service in backend frontend; do
  [ "$(compose exec --no-TTY $service id -u)" != 0 ] || wrong "$service runs as root"
  if compose exec --no-TTY $service sh -c 'touch /x' 2> /dev/null; then wrong "$service can write"; fi
done
release=$(tail -n 1 .releases)
for image in "backend:$release" "frontend:$release" "tools:$release"; do
  found=$(docker run --rm --user 0 --entrypoint find "deadlock-$image" /srv -name '.env*' -not -path '*/node_modules/*')
  is "deadlock-$image contains no settings" "$found" ""
  history=$(docker history --no-trunc "deadlock-$image"; docker inspect "deadlock-$image")
  for name in OWNER_PASSWORD APP_PASSWORD; do
    if grep -qF "$(value $name)" <<< "$history"; then wrong "$image contains a password"; fi
  done
done
docker images --format 'table {{.Repository}}\t{{.Size}}' | grep deadlock

at "The server's own role cannot change history or tables"
try() {
  compose exec --no-TTY backend python - "$1" <<'PY'
import sys
from sqlalchemy import text
from app.db.session import DatabaseError, get_database
try:
    with get_database().transaction() as db:
        db.execute(text(sys.argv[1]))
    print("allowed")
except DatabaseError:
    print("refused")
PY
}
is "It can read" "$(try 'SELECT 1 FROM plans')" allowed
for statement in "UPDATE plans SET outcome = 'x'" "DELETE FROM plans" "DROP TABLE plans" "CREATE TABLE x (y int)"; do
  is "$statement" "$(try "$statement")" refused
done

at "The check before going public notices a bad configuration"
if compose run --rm --no-TTY --no-deps -e CORS_ORIGINS=http://localhost:3000 -e TRUSTED_PROXY_HOPS=0 \
  backend python -m app.check_production > "$WORK/check.txt"; then wrong "it found nothing"; fi
grep "MUST FIX" "$WORK/check.txt"

at "A saved case outlives a restart"
api=$SITE/api/v1
jar=(--cookie "$WORK/jar" --cookie-jar "$WORK/jar" --header "Origin: $SITE" --header "Content-Type: application/json")
is "Key" "$(code "${jar[@]}" --request POST "$api/sessions/key")" 204
web "$api/scenarios/flood" | jq --arg id "$(cat /proc/sys/kernel/random/uuid)" \
  '{case, preferences, request_id: $id}' > "$WORK/case.json"
case_id=$(web "${jar[@]}" --data "@$WORK/case.json" "$api/sessions" | jq -r .id)
is "Saved" "$(code "${jar[@]}" "$api/sessions/$case_id")" 200
key=$(awk '/__Host-deadlock_key/ {print $7}' "$WORK/jar")
[ ${#key} -ge 40 ] || wrong "no key was found in the cookie"
mine() { code --header "Cookie: __Host-deadlock_key=$key" "$api/sessions/$case_id"; }
./deadlock.sh stop
compose down
./deadlock.sh start
is "Still there" "$(code "${jar[@]}" "$api/sessions/$case_id")" 200

at "Backup, encrypted, and restored next to the database in use"
docker run --rm --network none "deadlock-tools:$release" age-keygen > "$WORK/private.txt" 2> /dev/null
set_to BACKUP_RECIPIENT "$(sed -n 's/^# public key: //p' "$WORK/private.txt")"
./deadlock.sh backup
folder() { docker run --rm --user 0 --network none --volume "$WORK:/work" "deadlock-tools:$release" "$@"; }
is "One file, encrypted" "$(folder ls /work/backups | sed 's/deadlock-.*Z//' | xargs)" .dump.age
file=$(folder ls /work/backups)
folder sh -c "age --decrypt --identity /work/private.txt --output /work/backups/${file%.age} /work/backups/$file && chown 10001 /work/backups/*"
if ./deadlock.sh restore "${file%.age}" deadlock 2> /dev/null; then wrong "it restored over a database"; fi
./deadlock.sh restore "${file%.age}" deadlock_restored
is "Deleted after the backup" "$(code "${jar[@]}" --request DELETE "$api/sessions/$case_id")" 204
set_to DATABASE_NAME deadlock_restored
./deadlock.sh start
./deadlock.sh clean
is "The restored case opens with its old key" "$(mine)" 200

at "Update and rollback"
is "Before" "$(owner 'SELECT count(*) FROM recovery_sessions')" 1
git -c user.name=CI -c user.email=ci@example.invalid commit --quiet --allow-empty --message "A newer version"
./deadlock.sh update
is "Versions" "$(wc -l < .releases)" 2
./deadlock.sh smoke --ca "$CA"
./deadlock.sh rollback
is "Version after the rollback" "$(tail -n 1 .releases)" "$release"
is "The case is still there" "$(owner 'SELECT count(*) FROM recovery_sessions')" 1
is "And opens" "$(mine)" 200

at "In a real browser"
(cd ../frontend && SITE_URL=$SITE BROWSER_ARGS="--ignore-certificate-errors" node e2e/run.mjs)

at "Limits of the proxy and behind it"
head -c 70000 /dev/zero | tr '\0' ' ' > "$WORK/large"
is "A large body" "$(code --header 'Content-Type: application/json' --data-binary "@$WORK/large" "$api/plan")" 413
last=
for i in $(seq 400); do
  last=$(code --ipv4 --header "X-Forwarded-For: 9.9.9.$((i % 250))" "$api/health")
  [ "$last" = 200 ] || break
done
is "Many requests, with invented addresses" "$last" 429
is "A visitor with IPv6 at the same time" "$(code --ipv6 "$api/health")" 200
is "Somebody else at the same time" "$(docker run --rm --network deadlock_edge "deadlock-tools:$release" \
  python -c 'import ssl, socket, http.client as h
c = ssl._create_unverified_context()
s = c.wrap_socket(socket.create_connection(("proxy", 443)), server_hostname="localhost")
s.sendall(b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
r = h.HTTPResponse(s); r.begin(); print(r.status)')" 200

at "Logs name nobody"
compose logs > "$WORK/logs.txt" 2>&1
grep -q "route=/api/v1/sessions/{case_id}" "$WORK/logs.txt" || wrong "the logs do not cover the saved case"
for private in "$case_id" "$(value OWNER_PASSWORD)" "$(value APP_PASSWORD)" "9.9.9." "$key"; do
  [ -n "$private" ] || wrong "nothing to look for"
  if grep -qF -- "$private" "$WORK/logs.txt"; then wrong "a private value is in the logs"; fi
done
echo "ok      $(wc -l < "$WORK/logs.txt") lines"

at "Stopping keeps the database"
./deadlock.sh stop
docker volume inspect deadlock_database > /dev/null

at "The image for Render: the last stage, with a tenth of a processor and 512 MB"
docker build --quiet --file backend.Dockerfile --tag deadlock-render ..
secret=only-for-ci-only-for-ci-only-for-ci
started=$(date +%s)
docker run --detach --name render --publish 127.0.0.1:10000:10000 --memory 512m --memory-swap 512m \
  --cpus 0.1 --env PORT=10000 --env CORS_ORIGINS=https://site.example --env MAX_CONCURRENT_PLANS=1 \
  --env "API_PROXY_SECRET=$secret" deadlock-render > /dev/null
render=http://127.0.0.1:10000
until curl --silent --fail --max-time 5 --output /dev/null $render/health/live; do
  [ $(($(date +%s) - started)) -lt 300 ] || { docker logs render; wrong "it did not start"; }
  sleep 1
done
echo "ok      Started after $(($(date +%s) - started)) seconds"
asks() { curl --silent --max-time 70 --output "$WORK/render.json" --write-out '%{http_code}' "$@"; }
is "Without the secret" "$(asks $render/api/v1/health)" 403
proof=(--header "X-Deadlock-Proxy: $secret" --header "X-Deadlock-Visitor: 192.0.2.1")
is "With it" "$(asks "${proof[@]}" $render/api/v1/scenarios/flood)" 200
jq '{case, preferences}' "$WORK/render.json" > "$WORK/render-case.json"
is "It plans" "$(asks "${proof[@]}" --header 'Content-Type: application/json' \
  --data "@$WORK/render-case.json" $render/api/v1/plan)" 200
is "The plan" "$(jq -r .result.outcome "$WORK/render.json")" complete
docker stats --no-stream --format 'ok      Memory: {{.MemUsage}}' render
is "Ended for lack of memory" "$(docker inspect --format '{{.State.OOMKilled}}' render)" false
docker rm --force render > /dev/null

echo; echo "The trial worked."
