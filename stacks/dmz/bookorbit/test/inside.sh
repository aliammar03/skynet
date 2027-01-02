#!/bin/sh
# run.sh's containers, on the machine with Docker; nothing of them stays.   inside.sh <the stacks' folder> <BookOrbit> <Postgres> <qBittorrent>
set -eu
s=$1 app=$2 db=$3 qb=$4
t=$s/bookorbit/test py=ct-books-tools # comics-tools' own image: Python, and Pillow for the covers
d=$(mktemp -d)
# The label keeps doco-cd from taking them for a live stack's (stacks/README.md).
run() { docker run --label com.docker.compose.project=ct-test --init "$@"; }
away() {
  docker rm -f ct-order ct-librarian ct-books ct-books-db ct-books-fake ct-books-torrents >/dev/null 2>&1 || true
  docker network rm ct-books >/dev/null 2>&1 || true
  run --rm -v "$d:/d" "$py" sh -c 'rm -rf /d/*' || true
  docker rmi "$py" >/dev/null 2>&1 || true
  rm -rf "$d" "$d.librarian"
}
trap away EXIT
secret() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }
pw=$(secret) setup=$(secret) webui=$(secret)
docker build -q -t "$py" "$s/comics-agent/tools" >/dev/null
# Addresses kept for documentation, used nowhere: BookOrbit fetches a source's file from no private one.
docker network create --internal --subnet 203.0.113.0/24 ct-books >/dev/null
run --rm -v "$d:/d" -v "$t/fake.py:/fake.py:ro" "$py" python3 -I /fake.py folders
run -d --name ct-books-db --network ct-books --tmpfs /var/lib/postgresql -e POSTGRES_USER=bookorbit -e POSTGRES_DB=bookorbit \
  -e "POSTGRES_PASSWORD=$pw" "$db" >/dev/null
run -d --name ct-books-fake --network ct-books -u 99:100 -v "$t/fake.py:/fake.py:ro" -v "$d/downloads:/downloads" "$py" \
  python3 -I /fake.py >/dev/null
# The seedbox as it's set up (stacks/dmz/qbittorrent), but for its address. Its image has an init of its own.
sed 's/=10\.10\.100\.67$/=203.0.113.67/' "$s/qbittorrent/qBittorrent.conf" >"$d/qBittorrent.conf"
run -d --init=false --name ct-books-torrents --network ct-books --ip 203.0.113.67 --memory 512m -e PUID=99 -e PGID=100 \
  -v "$d/qBittorrent.conf:/defaults/qBittorrent.conf:ro" -v "$d/torrents:/torrents" "$qb" >/dev/null
until docker exec ct-books-db pg_isready -q -h 127.0.0.1 -U bookorbit -d bookorbit; do sleep 1; done
# `bookorbit`: its name on the live network too, which the librarian calls it by.
run -d --name ct-books --network ct-books --network-alias bookorbit --read-only --tmpfs /tmp --tmpfs /data --memory 1g \
  -v "$d/calibre:/books/calibre:ro" -v "$d/own:/books/own" -v "$d/downloads:/downloads:ro" \
  -v "$d/torrents:/torrents:ro" \
  -e POSTGRES_HOST=ct-books-db -e POSTGRES_USER=bookorbit -e POSTGRES_DB=bookorbit -e "POSTGRES_PASSWORD=$pw" \
  -e LIBRARY_BROWSE_ROOT=/books -e "SETUP_BOOTSTRAP_TOKEN=$setup" -e "JWT_SECRET=$(secret)" \
  -e "BOOK_REQUEST_ENCRYPTION_KEY=$(secret)" "$app" >/dev/null
torrents() { docker exec ct-books-torrents curl -fsS "$@"; }
until torrents -o /dev/null http://127.0.0.1:8080/api/v2/app/version 2>/dev/null; do sleep 1; done
for c in books audiobooks; do torrents -d "category=$c" -d "savePath=/torrents/$c" http://127.0.0.1:8080/api/v2/torrents/createCategory; done
torrents --data-urlencode "json={\"web_ui_password\":\"$webui\"}" http://127.0.0.1:8080/api/v2/app/setPreferences
try() { run --rm --network ct-books -v "$d/own:/books/own:ro" "$@" || { docker logs ct-books 2>&1 | grep '"level":[45]0' | tail -15 | cut -c1-400; return 1; }; }
# Both at once, each with books of its own; the second waits until the first has set BookOrbit up.
try --name ct-librarian --memory 256m --tmpfs /state -v "$s:/s:ro" "$py" python3 -I /s/comics-agent/test/books.py >"$d.librarian" 2>&1 &
librarian=$!
try --name ct-order -e "SETUP=$setup" -e "WEBUI=$webui" -v "$t:/t:ro" "$py" python3 -I /t/order.py || bad=1
wait "$librarian" || bad=1
echo "the librarian's verbs"
cat "$d.librarian"
[ -z "${bad:-}" ]
