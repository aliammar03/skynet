# caddy-admin

- **Purpose:** the admin door. One wildcard site `*.aliammar.net` (cert via Cloudflare DNS-01) in
  front of the lab's admin UIs; unknown names get 404.
- **URL:** every admin name, `https://<name>.aliammar.net` (the sites below), at 10.10.60.60.
- **DNS-01 without a propagation check** (the site's `tls` block): inside the lab Technitium answers
  for `aliammar.net` itself (`dns/README.md`), so Caddy can't see its challenge record. It waits 60 s,
  then Let's Encrypt checks Cloudflare. A failed renewal retries; Gatus's door row alerts within 7
  days of expiry.
- **Where:** macvlan `adm60`, 10.10.60.60, in OPNsense alias `HOST_PROXY_ADMIN` (rules 210 admin
  clients + ops → :443, 230 → admin targets, 830 → DNS; 810 web egress). Also on `edge` for apps.
- **Auth mode:** `forward`: every site except `auth` passes an Authelia login first, then the
  upstream's own login. Direct IPs bypass Caddy and stay the break-glass path.
- **Files:** `conf/` is mounted at `/etc/caddy` (no secrets in it): `Caddyfile` and
  `sites/<name>.conf` (one per name). A route edit reloads in place (`recreate.ignore` + `--watch`),
  within 5 minutes at the latest: the healthcheck loads what's on disk, and fails on a broken file.
  `certs/` (the upstreams' public certs) is mounted at `/etc/caddy-certs`; a change there
  recreates the container, because `--watch` only reacts to config changes. The exporters check
  the Proxmox nodes, PBS and OPNsense against the same files (`stacks/admin/metrics`,
  `stacks/admin/exporters`).
- **Access log** (the `access_log` snippet, as on caddy-apps): one JSON line per request on stdout,
  so in VictoriaLogs (`CONTAINER_NAME:=caddy-admin`): host, method, status, duration, size, and the
  URI's first path segment only; no headers, query or client address. A failed request's own line is
  cut the same way, but keeps the client's address.
- **Data:** `/opt/appdata/caddy-admin/{data,config}`: certs and ACME account. Re-issuable; no backup
  needed.
- **Secrets:** `secret.sops.env`: `CLOUDFLARE_API_TOKEN` (Zone → DNS → Edit, `aliammar.net` only).
- **Upstream:** [caddybuilds/caddy-cloudflare](https://github.com/caddybuilds/caddy-cloudflare) ·
  [Caddy reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)

| Site | Upstream | TLS to upstream |
|---|---|---|
| opnsense | https://10.10.50.1 | pinned self-signed `certs/opnsense.pem`, name `OPNsense.internal` |
| proxmox-core / -network | https://10.10.50.11:8006 / .10:8006 | each node's `pve-root-ca.pem` |
| pbs | https://10.10.20.40:8007 | pinned self-signed `certs/pbs.pem`, name `pbs.aliammar.net` |
| omada | https://10.10.50.25:8043 | pinned self-signed `certs/omada.pem`, name `Omada` |
| technitium-core / -network | http://10.10.70.51:5380 / .50:5380 | none |
| unraid | http://10.10.20.20 | none |
| auth / status | authelia:9091 / gatus:8080 (`edge`) | none |
| metrics / logs / alerts | victoriametrics:8428 / victorialogs:9428 / alertmanager:9093 (`edge`); `/mcp` on metrics and logs: mcp-victoriametrics:8080 / mcp-victorialogs:8081 | none |
| grafana | grafana:3000 (`edge`) | none |

**Gotchas**
- A regenerated appliance cert (OPNsense, PBS or Omada after a reset or an update) breaks its site
  with a TLS error in the log. Re-pin with
  `openssl s_client -connect <ip:port> </dev/null | openssl x509 > certs/<name>.pem` (PR). A new
  `pbs.pem` also changes pbs-exporter's `skynet.pinned-cert` label in that PR
  (`stacks/admin/metrics/compose.yaml`).
- OPNsense rejects proxied logins unless System → Settings → Administration → Alternate Hostnames
  lists `opnsense.aliammar.net` and `auth.aliammar.net`: after an Authelia login, the first
  request's Referer is `auth`.
- Unraid redirects to absolute `http://` URLs; `header_down Location` rewrites them to https.
- `gw_priority` puts the default route on `adm60`. Without it, replies to clients could leave via
  Docker's bridge and be NATed to the host's IP.
