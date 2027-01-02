#!/usr/bin/env bash
# Does BookOrbit still order books the way the librarian counts on, and does the librarian get them right? Its pinned
# image, its Postgres and the seedbox's qBittorrent, beside pretend sources and a pretend SABnzbd (fake.py, paid.mjs,
# seeded.mjs), on a network with no way out: order.py orders old, free books whose text is made up, and looks at what
# becomes of each; then the librarian's own verbs do (stacks/dmz/comics-agent/test/books.py). For an update of
# BookOrbit or qBittorrent, or a change to how books are ordered.
#   run.sh           from ops, on docker-dmz
#   run.sh --local   with this machine's own Docker, as CI does
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd) stack=$(cd "$(dirname "$0")/.." && pwd) stacks=$(cd "$(dirname "$0")/../.." && pwd)
app=$(grep -m1 -oE 'ghcr\.io/bookorbit/bookorbit:[^ ]+' "$stack/compose.yaml")
db=$(grep -m1 -oE 'docker\.io/pgvector/pgvector:[^ ]+' "$stack/compose.yaml")
qb=$(grep -m1 -oE 'lscr\.io/linuxserver/qbittorrent:[^ ]+' "$stacks"/qbittorrent/compose.yaml)
if [ "${1:-}" = --local ]; then
  exec sh "$here/inside.sh" "$stacks" "$app" "$db" "$qb"
fi
tar -C "$stacks" --exclude=__pycache__ -czf - bookorbit/test comics-agent/test comics-agent/tools qbittorrent/qBittorrent.conf | ssh -o BatchMode=yes skynet@10.10.100.10 "sudo sh -c '
  d=\$(mktemp -d) && tar -xzf - -C \$d && chmod -R a+rX \$d
  sh \$d/bookorbit/test/inside.sh \$d $app $db $qb
  s=\$?; rm -rf \$d; exit \$s'"
