# skynet-window: the night's merge window (docs/plans/autonomy.md → Merges), run at 05:00 on ops by
# modules/window.nix. Every open PR goes through skynet-merge, oldest first, the backup jobs' stacks
# last, then skynet-verify all says how every stack and host is, then which host a new kernel would
# have rebooted. A dry run until step 6: skynet-merge merges nothing and nothing reboots, so the
# window looks at every PR and logs what it would have done; the morning digest reads the log.
# modules/window.nix sets STATE (the window's state and logs), GH_ENV (the bot's token, for gh
# alone), and for the reboot: METRICS, PBS (its SSH target), VMS (host=node:vmid), PVE
# (node=address), OPERATE (node=the operate token's header file) and CERTS (the nodes' CAs).

[ "$#" = 0 ] || {
  echo "usage: skynet-window   (the night's window; by hand too, as skynet)" >&2
  exit 2
}
# Paused by hand: `touch $STATE/paused` (the agent or Ali); `rm` resumes.
if [ -e "$STATE/paused" ]; then
  echo "skynet-window: paused ($STATE/paused)"
  exit 0
fi
mkdir -p "$STATE/log"
find "$STATE/log" -mindepth 1 -mtime +30 -delete
log=$STATE/log/$(date +%F).txt
exec > >(tee -a "$log") 2>&1

ghx() { (
  set -a
  # shellcheck disable=SC1090 # rendered by sops-nix
  [ -z "${GH_ENV:-}" ] || . "$GH_ENV"
  gh "$@"
); }

echo "# The window, $(date '+%F %H:%M') (a dry run: nothing merges)"
# Oldest first; a PR touching backup or pbs-offsite last, since their verify runs the job.
mapfile -t prs < <(ghx pr list --repo aliammar03/skynet --state open --limit 100 --json number,createdAt,files \
  --jq 'sort_by([any(.files[].path; test("^stacks/[a-z]+/(backup|pbs-offsite)/")), .createdAt]) | .[].number')
would=
for n in "${prs[@]}"; do
  if skynet-merge "$n"; then would="$would #$n"; fi
done
echo
echo "## Would merge:${would:- nothing}"
echo
echo "## Every stack and host, $(date +%H:%M)"
verified=0
skynet-verify all || verified=$?

# A new kernel waits for a reboot: comin's flag on the NixOS hosts; on PBS, a newer kernel installed
# than the one running. One host a night, so the two DNS servers never go down together; the
# canaries first and ops last (docs/plans/autonomy.md → Hosts). The guest's state is read with the
# operate token (ADR-0022), the one that will power it: a read it refuses would be a reboot refused.
reboots() {
  local -A vm=() node=() header=()
  local kv h need=() order=(docker-dmz technitium-network docker-admin technitium-core pbs ops)
  for kv in $VMS; do vm[${kv%%=*}]=${kv#*=}; done
  for kv in $PVE; do node[${kv%%=*}]=${kv#*=}; done
  for kv in $OPERATE; do header[${kv%%=*}]=${kv#*=}; done
  mapfile -t need < <(curl -fsS "$METRICS/api/v1/query" --data-urlencode 'query=comin_need_to_reboot == 1' |
    jq -r '.data.result[].metric.instance')
  # shellcheck disable=SC2016 # expanded on PBS
  if ssh -n -o BatchMode=yes -o ConnectTimeout=15 "$PBS" \
    'test -e /var/run/reboot-required || [ "$(ls /boot/vmlinuz-* | sed "s#.*/vmlinuz-##" | sort -V | tail -n1)" != "$(uname -r)" ]'; then
    need+=(pbs)
  fi
  if [ "${#need[@]}" = 0 ]; then
    echo "none: every host runs its newest kernel"
    return
  fi
  for h in "${order[@]}"; do
    [[ " ${need[*]} " == *" $h "* ]] || continue
    local n=${vm[$h]%%:*} id=${vm[$h]#*:} out status rest
    if out=$(curl -sS --connect-timeout 10 --max-time 30 -w '\n%{http_code}' --cacert "$CERTS/proxmox-$n.pem" \
      -H @"${header[$n]}" "https://${node[$n]}:8006/api2/json/nodes/server-proxmox-$n/qemu/$id/status/current" 2>&1); then
      case "${out##*$'\n'}" in
      200) status="$(jq -r '.data.status' <<<"${out%$'\n'*}") by the operate token" ;;
      *) status="the operate token refused (HTTP ${out##*$'\n'})" ;;
      esac
    else
      status="node unreachable: ${out%%$'\n'*}"
    fi
    rest=$(printf '%s\n' "${need[@]}" | grep -vx "$h" | tr '\n' ' ')
    echo "would reboot $h (VM $id on server-proxmox-$n, $status; a dry run until step 6)"
    echo "waiting for another night: ${rest:-none}"
    return
  done
  echo "needs a reboot, but isn't one the window reboots: ${need[*]}"
}
echo
echo "## A reboot for a new kernel"
reboots || echo "the reboot check failed: exit $?"
echo
echo "# Done $(date +%H:%M): would merge${would:- nothing}; skynet-verify all exit $verified"
