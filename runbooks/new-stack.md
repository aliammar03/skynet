# New stack on a Docker host: one PR

Every host with `modules/docker-host.nix` runs doco-cd. It deploys each folder in `stacks/<target>/`
that has a `compose.yaml` (`.doco-cd.<target>.yml`, depth 1) within about a minute of the merge.
**One PR holds everything:** the stack folder (sections 1, 2, 5 and 6), its route and DNS record (3)
and its Gatus row (4). Ali adds his secret values on the branch before merging. Removing the folder
(another PR) removes the stack.

## Values per Docker host

| | docker-admin | docker-dmz |
|---|---|---|
| doco-cd target · stack folder | `admin` · `stacks/admin/` | `dmz` · `stacks/dmz/` |
| Door (Caddy) · IP | `caddy-admin` · 10.10.60.60 | `caddy-apps` · 10.10.100.35 |
| Door sites · pinned upstream certs | `stacks/admin/caddy-admin/conf/sites/` · `stacks/admin/caddy-admin/certs/` (`/etc/caddy-certs/`) | `stacks/dmz/caddy-apps/conf/sites/` · none yet |
| Its Authelia (`import authelia`, access rules, OIDC clients) | `stacks/admin/authelia/` · portal `auth` | `stacks/dmz/authelia/` · portal `login` |
| Public (internet) | never | a line in `stacks/dmz/cloudflared/config.yml` |
| Host (agent logs: `ssh skynet@<ip>`) | 10.10.50.40 | 10.10.100.10 |
| doco-cd MCP server | `doco-admin` | `doco-dmz` |

A new Docker host adds its column (`runbooks/new-vm.md` → Docker host). `.sops.yaml` encrypts
`stacks/<target>/**/*.sops.*` for Ali plus that host. Gatus runs on docker-admin and checks every
host (`stacks/admin/gatus/config/admin.yaml`).

## 1. `stacks/<target>/<name>/compose.yaml`

```yaml
services:
  <name>:
    container_name: <name>
    image: <registry>/<image>:<tag>@sha256:<digest>   # nix run nixpkgs#crane -- digest <image>:<tag>
    restart: unless-stopped
    env_file: secret.sops.env        # only if it has secrets
    mem_limit: 512m                  # its measured peak, rounded up: a leak restarts it, not the host
    volumes:
      - ./config.yml:/config/config.yml:ro   # single files, or a subfolder with no *.sops.* files
      - /opt/appdata/<name>:/data            # state; its backup class goes in the README
    networks: [edge]
    healthcheck:
      test: [CMD, wget, -qO-, http://127.0.0.1:<port>/health]
      interval: 30s
      timeout: 5s
      retries: 3
networks:
  edge:
    external: true
```

- **Room:** the host must hold the app at its balloon floor. Its size (upstream's figure, else a
  trial's `container_memory_working_set_bytes`) has to fit in the host's lowest memory left last
  week, `min_over_time(node_memory_MemAvailable_bytes{instance="<host>"}[7d])`, less 10% of its
  memory (`MemoryLow`'s line). If it doesn't fit, it waits: another stack goes, or the node gets RAM.
- **Networks:** Docker's own address ranges hold 31 bridges a host, and an app with a door network and
  its own way out takes two. Count them (`sudo docker network ls -q --filter driver=bridge | wc -l`).
  At 31 a deploy fails (`all predefined address pools have been fully subnetted`), so a wider range
  comes first: `default-address-pools` in `virtualisation.docker.daemon.settings`
  (`modules/docker-host.nix`), which restarts Docker and every container on the host.
- **Never mount the stack folder itself.** doco-cd decrypts `secret.sops.env` into it on deploy.
- Use the image's own healthcheck if it has one
  (`nix run nixpkgs#skopeo -- inspect --config --raw docker://<image>@sha256:<digest>` →
  `.config.Healthcheck`), and say so in a comment. An exec-form check needs its tool (`wget`,
  `curl`) in the image. An image with neither can't have one: say why in
  `x-no-healthcheck: <why>` on the service, and cover it with Gatus. CI fails a long-running service
  with none of the three (`.github/check-health.sh`).
- Write `$$VAR` for a variable the container's shell reads at run time; `$VAR` is compose's.
- **tmpfs:** give each one an explicit mode (`"/path:mode=1777"`). Docker 29 creates a plain tmpfs
  as `1777`, but brings it back as `755 root` after a stop and start, a crash restart included. A
  non-root app then can't write it, and crash-loops.
- No published ports. The door reaches the container by name on `edge`. Only doors join the host's
  macvlan (a fixed `ipv4_address`, and `gw_priority: 1` beside `edge`), plus an app that a firewall
  rule must name, which joins only the macvlan, with a fixed `ipv4_address` (`stacks/README.md`
  → Networks).
- An app with no login of its own (auth mode `forward`) stays off `edge`. On the macvlan, it admits
  only the door's address. Otherwise add `door-<name>` to the host's `skynet.docker.doorNetworks`
  and join it from the app and the door. doco-cd can't deploy a stack whose network doesn't exist
  yet, so merge the host change first (or the agent creates it by hand on the host, with the same
  `docker network create --internal`, ADR-0011).

## 2. Secrets: `stacks/<target>/<name>/secret.sops.env`

A changed value recreates the container on the next deploy. Order matters:
1. Random values first (agent), all in one command. It can only create the file whole, never add
   to it, and the values are never shown:
   `python3 -c 'import secrets; print("MY_SECRET=" + secrets.token_hex(32))' | sops encrypt --filename-override stacks/<target>/<name>/secret.sops.env --input-type dotenv --output-type dotenv /dev/stdin > stacks/<target>/<name>/secret.sops.env`
2. Then Ali's values, on the PR's branch, one command a value, typed at a hidden prompt
   (`AGENTS.md`, rule 3): `nix run .#secret -- stacks/<target>/<name>/secret.sops.env <KEY>`. It
   adds to a file that exists. A file with no random values he makes with its first value:
   `nix shell nixpkgs#sops -c sops stacks/<target>/<name>/secret.sops.env`.
   The PR gives him every command in order, the `git` ones included (`AGENTS.md` → Ali's steps are
   exact commands).

## 3. Route (if it has a UI): a site file in the door's sites folder, `<name>.conf`

```
@<name> host <name>.aliammar.net
handle @<name> {
	import authelia
	reverse_proxy <name>:<port>
}
```

- The door reloads it in place. A new pinned cert restarts the door instead.
- Leave out `import authelia` (the door's forward-auth snippet) only for something that must be
  reachable without a login. With it, the app's access rule goes in that door's Authelia
  (`configuration.yml`, above its catch-all deny on docker-dmz).
- Public (docker-dmz only): its ingress line in `stacks/dmz/cloudflared/config.yml`, before the 404,
  with `originServerName: <name>.aliammar.net`. Check it with
  `nix run nixpkgs#cloudflared -- tunnel --config stacks/dmz/cloudflared/config.yml ingress validate`.
- DNS: `<name>` A → the door's IP, as a line in `dns/aliammar.net.zone` in the same PR.
- docker-dmz: if another container there calls the app by its name (an OIDC issuer, an addon), add
  the name to caddy-apps' `edge` aliases. The host can't reach its own macvlan IPs, so Technitium's
  .35 fails from `edge`. A container on the macvlan reaches .35 directly.
- An upstream with a self-signed cert: pin it in the door's certs folder and use
  `tls_trust_pool file /etc/caddy-certs/<name>.pem` (see caddy-admin's `sites/pbs.conf`).

## 4. Monitoring: a row in `stacks/admin/gatus/config/admin.yaml`

- A stack on docker-admin: by container name, since Gatus shares its `edge`
  (`{ <<: *service, name: <name>, url: tcp://<name>:<port> }`, or HTTP on its health URL).
- A stack on another host: through its door, `https://<name>.aliammar.net`, expecting `302` behind
  Authelia. That resolves through Technitium to the door's IP and crosses OPNsense, so docker-admin
  needs a rule to that door on :443. Rule 235 covers the doors in `ROLE_ADMIN_TARGETS`.
- CI fails a site file with no row: one whose URL's host is the site's host or its upstream
  (`.github/check-layout.sh`).

## 5. A scheduled job instead of a service

Labels `cd.doco.job.enabled: "true"`, `cd.doco.job.schedule: "@every 5m"` and
`cd.doco.job.notify_on: failure`. No `restart` and no healthcheck, because doco-cd starts it on
schedule. Add `.doco-cd.yml` with `reconciliation: false` in the folder: otherwise the stopped
container counts as missing and is redeployed, with an `#alerts` post, every poll. See
`stacks/admin/heartbeat/`.

## 6. `README.md`

The labels of `stacks/README.md` → The README, spelled and ordered as there; CI checks them.

The backup class takes effect in the host's backup stack (`stacks/<target>/backup/`, same PR):
- `data`: nothing to do. The nightly backup copies a snapshot of `/opt/appdata`, every file at one
  instant, so a database is caught as after a power cut, which it restarts from;
- `cache`: the path joins `excludes.txt`. Everything else in `/opt/appdata` is backed up.

Also in the PR, where they apply (`retire.md` takes the same lines out):
- `docs/credentials.md`: a row for a credential the stack holds (a third-party token, an OIDC
  client, an account of its own);
- `docs/lab.md`: its address, for an app on the macvlan;
- `hosts/<host>/default.nix`: a `systemd.tmpfiles` rule for a folder its image can't make itself
  (`stacks/README.md` → Data).

## 7. Check before the PR (agent)

- `nix run nixpkgs#docker-compose -- -f stacks/<target>/<name>/compose.yaml config -q`. Run it in a
  temp copy with an empty `secret.sops.env` if the real one isn't there yet.
- A site change: adapt a temp copy of the door's config, then list the site hosts it ends up with.
  `adapt` exits 0 even when an unclosed brace swallows the sites after it, so compare the list with
  the files in `sites/` (one host each):
  ```sh
  door=stacks/<target>/<door>; d=$(mktemp -d); cp -r "$door/conf" "$d/"
  sed -i "s#/etc/caddy-certs#$PWD/$door/certs#g; s#/etc/caddy#$d/conf#g; /^\ttls {/,/^\t}/d" "$d"/conf/Caddyfile "$d"/conf/sites/*.conf
  nix run nixpkgs#caddy -- adapt --config "$d/conf/Caddyfile" | nix run nixpkgs#jq -- -c '[.apps.http.servers[].routes[].handle[].routes[]?.match[0].host[0] // empty]'
  ```

## 8. After the merge (agent)

- The host's doco-cd MCP shows the deploy (`list_deployment_runs`, `get_project`), and `#alerts`
  gets "Deployment completed". doco-cd logs only warnings and errors (`LOG_LEVEL=warn`, JSON):
  `ssh skynet@<host ip> 'journalctl CONTAINER_NAME=doco-cd --since -10min -o cat'` shows no
  `deployment failed`.
- `ssh skynet@<host ip> 'journalctl CONTAINER_NAME=<name> -n 50 -o cat'`
- The Gatus row turns green.

## Gotchas

- `container_name` is unique on the host, and the stack's name doesn't begin with another stack's
  name followed by `-`, `_` or `.`, and no other stack's begins with its own that way
  (`stacks/README.md` → The folder; CI checks it).
- Renovate opens a PR when the pinned image has an update. Merging it deploys it.
- Deleting the folder (PR) removes the containers, and `/opt/appdata/<name>` stays: `retire.md`.
