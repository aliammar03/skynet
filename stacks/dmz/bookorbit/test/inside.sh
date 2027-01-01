#!/bin/sh
# run.sh's containers, on the machine with Docker; nothing of them stays.   inside.sh <this folder> <BookOrbit> <Postgres> <Python>
set -eu
t=$1 app=$2 db=$3 py=$4
d=$(mktemp -d)
# The label keeps doco-cd from taking them for a live stack's (stacks/README.md).
run() { docker run --label com.docker.compose.project=ct-test --init "$@"; }
away() {
  docker rm -f ct-order ct-books ct-books-db ct-books-fake >/dev/null 2>&1 || true
  docker network rm ct-books >/dev/null 2>&1 || true
  run --rm -v "$d:/d" "$py" sh -c 'rm -rf /d/*' || true
  rm -rf "$d"
}
trap away EXIT
secret() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }
pw=$(secret) setup=$(secret)
docker network create --internal ct-books >/dev/null
run --rm -v "$d:/d" -v "$t/fake.py:/fake.py:ro" "$py" python3 -I /fake.py folders
run -d --name ct-books-db --network ct-books --tmpfs /var/lib/postgresql -e POSTGRES_USER=bookorbit -e POSTGRES_DB=bookorbit \
  -e "POSTGRES_PASSWORD=$pw" "$db" >/dev/null
run -d --name ct-books-fake --network ct-books -u 99:100 -v "$t/fake.py:/fake.py:ro" -v "$d/downloads:/downloads" "$py" \
  python3 -I /fake.py >/dev/null
until docker exec ct-books-db pg_isready -q -h 127.0.0.1 -U bookorbit -d bookorbit; do sleep 1; done
run -d --name ct-books --network ct-books --read-only --tmpfs /tmp --tmpfs /data --memory 1g \
  -v "$d/calibre:/books/calibre:ro" -v "$d/own:/books/own" -v "$d/downloads:/downloads:ro" \
  -e POSTGRES_HOST=ct-books-db -e POSTGRES_USER=bookorbit -e POSTGRES_DB=bookorbit -e "POSTGRES_PASSWORD=$pw" \
  -e LIBRARY_BROWSE_ROOT=/books -e "SETUP_BOOTSTRAP_TOKEN=$setup" -e "JWT_SECRET=$(secret)" \
  -e "BOOK_REQUEST_ENCRYPTION_KEY=$(secret)" "$app" >/dev/null
run --rm --name ct-order --network ct-books -e "SETUP=$setup" -v "$t:/t:ro" -v "$d/own:/books/own:ro" "$py" \
  python3 -I /t/order.py || { docker logs ct-books 2>&1 | grep '"level":[45]0' | tail -15 | cut -c1-400; exit 1; }
