#!/usr/bin/env bash
# Our fixes (../apply.py) against CLU's pinned image, in a throwaway container with no network: CLU's
# matcher on real posts (matcher.py), its filing match on file names (filing.py), and CLU whole on a
# made-up library (whole.py). For a CLU update or a change to apply.py (README → Patches).
#   run.sh           from ops, on docker-dmz
#   run.sh --local   with this machine's own Docker: CI does, when the stack changes
#                    (.github/workflows/clu-patches.yml), so a CLU update is tested before it merges
#   run.sh --each    and again with each fix left out: one that no test misses is CLU's own now
set -euo pipefail
patches=$(cd "$(dirname "$0")/.." && pwd)
image=$(grep -m1 -oE 'docker\.io/allaboutduncan/comic-utils-web:[^ ]+' "$patches/../compose.yaml")
local='' each=''
for a in "$@"; do
  case "$a" in
  --local) local=1 ;;
  --each) each=--each ;;
  *) echo "usage: run.sh [--local] [--each]" >&2 && exit 2 ;;
  esac
done
if [ -n "$local" ]; then
  exec docker run --rm --network none -v "$patches:/patches:ro" --entrypoint sh "$image" /patches/test/inside.sh $each
fi
tar -C "$patches" -czf - apply.py test | ssh -o BatchMode=yes skynet@10.10.100.10 "sudo sh -c '
  d=\$(mktemp -d) && tar -xzf - -C \$d && chmod -R a+rX \$d
  docker run --rm --network none --memory 1g -v \$d:/patches:ro --entrypoint sh $image /patches/test/inside.sh $each
  s=\$?; rm -rf \$d; exit \$s'"
