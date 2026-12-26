#!/bin/sh
# Inside CLU's image (run.sh): apply.py, then the three tests; exits 1 when one fails. With --each, once
# more without each fix in turn, which has to make one of them fail.
set -u
cp -a /app /app.shipped

tests() { # their own lines, not CLU's log; the ones that failed in $failed
  failed=
  for t in matcher filing whole; do
    (cd /tmp && python3 "/patches/test/$t.py") >/tmp/out 2>/dev/null || failed="$failed $t"
    grep -E '^(  |issue found|filing:|whole:)' /tmp/out
  done
}

python3 -I /patches/apply.py --strict || exit 1
tests
[ -z "$failed" ] || exit 1
[ "${1:-}" = --each ] || exit 0
echo
needless=0
for fix in $(python3 -I /patches/apply.py --names); do
  cp -a /app.shipped/. /app/
  rm -rf /config /data/* /downloads/temp/* /downloads/processed/* /cache/trash /tmp/cv.db
  python3 -I /patches/apply.py --strict --without "$fix" >/dev/null || exit 1
  tests >/dev/null
  if [ -n "$failed" ]; then
    echo "$fix: needed:$failed fails without it"
  else
    needless=1
    echo "$fix: NOT NEEDED: every test passes without it"
  fi
done
exit $needless
