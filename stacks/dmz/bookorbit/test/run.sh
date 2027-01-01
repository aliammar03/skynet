#!/usr/bin/env bash
# Does BookOrbit still order books the way the librarian counts on? Its pinned image and its Postgres, beside a
# pretend indexer and a pretend SABnzbd (fake.py), on a network with no way out: order.py orders old, free books
# whose text is made up, and looks at what becomes of each. For a BookOrbit update, or a change to how it orders.
#   run.sh           from ops, on docker-dmz
#   run.sh --local   with this machine's own Docker, as CI does
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd) stack=$(cd "$(dirname "$0")/.." && pwd)
app=$(grep -m1 -oE 'ghcr\.io/bookorbit/bookorbit:[^ ]+' "$stack/compose.yaml")
db=$(grep -m1 -oE 'docker\.io/pgvector/pgvector:[^ ]+' "$stack/compose.yaml")
py=$(grep -m1 -oE 'docker\.io/library/python:[^ ]+' "$stack/../comics-agent/tools/Dockerfile")
if [ "${1:-}" = --local ]; then
  exec sh "$here/inside.sh" "$here" "$app" "$db" "$py"
fi
tar -C "$here" -czf - . | ssh -o BatchMode=yes skynet@10.10.100.10 "sudo sh -c '
  d=\$(mktemp -d) && tar -xzf - -C \$d && chmod -R a+rX \$d
  sh \$d/inside.sh \$d $app $db $py
  s=\$?; rm -rf \$d; exit \$s'"
