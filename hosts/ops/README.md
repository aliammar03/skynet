# ops

The agent's VM: Claude Code as user `skynet` (no sudo), reachable from Discord `#skynet` and the
Claude app. VMID 9091 · 10.10.90.91 · VLAN 90 · server-proxmox-core · 4 vCPU / 6 GB (3 guaranteed;
8 and 6 until `proxmox.sh`'s `qm set` runs) / 64 GB.

- **Sessions:** `skynet-agent` (tmux `skynet`: the persistent Discord + Remote Control conversation)
  and `skynet-spawn` (tmux `spawn`: on-demand sessions from the Claude app, one git worktree each).
  Each runs in its own tmux server. Watch or drive: `skynet-attach` (or `skynet-attach spawn`);
  detach with **F12**.
- **Interactive sessions:** `skynet-claude <name>` (a-z, 0-9, -) attaches to the agent's session
  `<name>`, or starts it: one tmux session (server `claude`, as `skynet`) and one git worktree
  (`.claude/worktrees/<name>`) per name, with Remote Control on under that name. A name whose worktree
  holds a conversation (after `/exit` or a reboot) continues it; a new name starts with a blank
  prompt. `skynet-claude` alone lists the running ones. Run it from a plain shell, not inside tmux.
- **tmux, mouse:** drag to highlight, right-click to copy to the workstation's clipboard, Ctrl+click
  a link (Ctrl+Shift+click if tmux takes it). tmux passes the clipboard (OSC 52) and links (OSC 8) to
  the terminal, so this works over SSH in Windows Terminal; sessions set `FORCE_HYPERLINK=1` so Claude
  Code prints real links.
- **Antigravity sessions (ADR-0025):** `skynet-agy <name>`, the same for Google's Antigravity CLI
  (`agy`): tmux server `agy`, worktree `~/agy/<name>`, on `origin/main` with no branch until it makes
  one. Only Ali starts them.
  - The first session prints a Google sign-in link and takes the code it answers. The login stays in a
    file in skynet's home (ops has no keyring). Each new name asks once whether to trust its folder.
  - Remote control is on: the session prints its link, which opens with the same Google account.
  - Each start adds `.claude/settings.json`'s deny rules to `~/.gemini/antigravity-cli/settings.json`.
    They hold in every mode, `--dangerously-skip-permissions` included.
  - `agy` updates with the `nixpkgs-unstable` lock; its own updater is off.
- **Secrets:** `hosts/ops/secret.sops.yaml` → `discord_bot_token`, `github_token` (aliammar-skynet
  PAT). `GH_TOKEN` reaches the sessions via their environment. The Discord token is written by
  `skynet-discord-token` to `~/.claude/channels/discord/.env`, the file the plugin reads, because
  Claude doesn't pass the session environment to plugin servers.
- **Read-only lab APIs:** `pve_core_read_token`, `pve_network_read_token` (`skynet@pve!read`,
  PVEAuditor on `/`, one per standalone node) and `opnsense_read_key` / `opnsense_read_secret`
  (user `skynet-read`, config writes denied). sops-nix renders them into files under
  `/run/secrets/rendered/` (owner `skynet`, 0400) that curl reads itself:
  - `curl -sS --cacert stacks/admin/caddy-admin/certs/proxmox-core.pem -H @/run/secrets/rendered/pve-core.header https://10.10.50.11:8006/api2/json/…`
    (`pve-network.header` and `proxmox-network.pem` → `10.10.50.10`): the nodes' own CAs, pinned in
    caddy-admin for the browser path; their certs name the IPs;
  - `curl -sk --netrc-file /run/secrets/rendered/opnsense.netrc https://10.10.50.1/api/…`: `-k`,
    because its pinned cert names a host, not the IP.
- **Power over its guests (ADR-0022):** `pve_core_operate_token`, `pve_network_operate_token`
  (`skynet@pve!operate`, role `SkynetPower`: VM.PowerMgmt and VM.Audit on pool `skynet`, which
  holds ops, docker-dmz, technitium-core and PBS on core, docker-admin and technitium-network on
  network). Rendered as `pve-core-operate.header` and `pve-network-operate.header`, used like the
  read ones; for the window's reboots alone.
- **The smoke checks' Authelia account** `skynet-smoke`: `authelia_smoke_password`
  (`hosts/ops/authelia-smoke.sops.yaml`), rendered whole as `authelia-smoke.json`, the body of
  `POST /api/firstfactor` that `stacks/<target>/authelia/smoke.sh` sends. Each Authelia denies it
  every site.
- **Komga (ADR-0026):** `komga_password` (`hosts/ops/komga.sops.yaml`), the agent's admin account, through
  caddy-apps like any visitor:
  `curl --netrc-file /run/secrets/rendered/komga.netrc https://komga.aliammar.net/api/…` (HTTP Basic as
  `skynet@aliammar.net`); the claim, once:
  `curl -X POST -H @/run/secrets/rendered/komga-claim.header https://komga.aliammar.net/api/v1/claim`.
  mangarr, the other app it administers there, has no login: the agent asks it from docker-dmz, at its
  container's own address (`stacks/dmz/mangarr/README.md` → Setup).
- **BookOrbit (ADR-0028):** `bookorbit_password` (`hosts/ops/bookorbit.sops.yaml`), the agent's
  administrator account `skynet`, through caddy-apps like any visitor:
  - `bookorbit-login.json` is the body of `POST https://bookorbit.aliammar.net/api/v1/auth/login`, at
    most five a minute. It answers `accessToken`, good for 15 minutes, which each call sends as
    `Authorization: Bearer` from a 0600 file (`curl -H @file`), and sets the cookies (`curl -c`) that
    `POST /auth/logout` ends the session with.
  - Ali makes the account, as an administrator (`POST /users`, `PUT /users/<id>/superuser`), and its
    invitation (`POST /users/<id>/reset-password`) takes this password (`POST /auth/reset-password`).
- **Omada (ADR-0020):** `omada_password` (`hosts/ops/omada.sops.yaml`, typed by Ali, who made the
  account), the agent's administrator account `skynet`, straight to the controller:
  - `omada-login.json` is the body of `POST https://Omada:8043/<omadacId>/api/v2/login`, with
    `--cacert stacks/admin/caddy-admin/certs/omada.pem --resolve Omada:8043:10.10.50.25`. The
    omadacId comes from `GET /api/info`.
  - The login answers a token and a session cookie, `TPOMADA_SESSIONID`. Each call sends both as
    headers, `Csrf-Token` and `Cookie`, from 0600 files (`curl -H @file`); curl's cookie file won't
    do, since loading it drops a cookie for the one-label host `Omada`. Each call also sends
    `Accept: application/json` and `X-Requested-With: XMLHttpRequest`, without which the
    controller answers 302. The Open API (`/openapi/v1/<omadacId>/sites/<siteId>/…`) takes the
    same session with `Omada-Request-Source: web-local`.
  - Responses go through jq filters, never whole: `loginStatus` echoes the token, and WLAN settings
    carry the Wi-Fi passwords. A session that leaks ends with `POST /<omadacId>/api/v2/logout`.
- **AIOStreams (ADR-0023):** `aiostreams_password` (`hosts/ops/aiostreams.sops.yaml`,
  agent-generated, the same value in AIOStreams' `AIOSTREAMS_AUTH`), the agent's login `skynet`, an
  admin, through caddy-apps like any visitor:
  - `aiostreams-login.json` is the body of `POST https://aiostreams.aliammar.net/api/v1/auth/login`.
    It answers the `aiostreams.session` cookie: keep it in a 0600 file, never in a transcript.
  - With the session, `POST /api/v1/profiles/<id>/open` gives a saved configuration's UUID and
    password, `GET /api/v1/user?raw=true` (HTTP Basic, UUID and password) reads it, and
    `PUT /api/v1/user` saves it. Without the session a save is refused (`ADDON_PASSWORD_INVALID`).
  - A configuration holds the household's service keys: read it only inside the process that changes
    and saves it, never into a transcript or a file. `GET /api/v1/search` shows what a change did.
  - The dashboard's API, `/api/v1/dashboard/…` with the session, is for reading: its settings (secret
    ones come back blank), analytics, logs, streams. An instance setting changes in the stack's
    compose, by PR; in the dashboard only what changes nothing lasting, such as running a task now.
- **aiometadata (ADR-0024):** `aiometadata_uuid`, `aiometadata_password` and
  `aiometadata_admin_key` (`hosts/ops/aiometadata.sops.yaml`, which Ali types in; the key is a copy of
  the stack's `ADMIN_KEY`), the household's configuration, through caddy-apps like any visitor:
  - `aiometadata-config.json` holds all three (`uuid`, `password`, `adminKey`). Every call carries
    `x-admin-key: <adminKey>`, which passes the sign-in gate. `POST
    https://aiometadata.aliammar.net/api/config/load/<uuid>` with `{"password": …}` reads the
    configuration; `PUT /api/config/update/<uuid>` with `{"config": …, "password": …}` saves it.
  - The key is an instance admin: use it for the household configuration only, never the dashboard
    or another configuration.
  - The configuration holds the household's API keys: read it only inside the process that changes
    and saves it, never into a transcript or a file. Per-show episode orders are
    `tvdbEpisodeOrders` (TVDB id → order).
- **doco-cd MCP (`doco-admin`, `doco-dmz` in `.mcp.json`):** `doco_<target>_api_key` (= that Docker
  host's `doco_api_secret`) is rendered to `/run/secrets/rendered/doco-<target>.headers.json`, which
  Claude Code's `headersHelper` prints as the `x-api-key` header. For each server,
  `.claude/settings.json` allows the list/get tools (not `list_stacks`/`get_stack`: Swarm only),
  `trigger_poll`, and the operate lane's `control_project`, `control_stack`, `trigger_scheduled_job`
  and `compact_mirrors` (ADR-0011), and asks Ali before `destroy_project` and `remove_stack`. A session
  picks up `.mcp.json` and these rules when it starts.
- **PBS drift check:** `pbs-drift` (daily 07:00, `modules/pbs-drift.nix`) reads PBS's config over
  the agent's SSH key and compares it with `hosts/pbs/etc/` as deployed here. A difference, or a
  failed read, goes to `#alerts` (`discord_alerts_webhook`, passed as a systemd credential).
- **Unattended runs** (`modules/agent-runs.nix`):
  - `skynet-incident`, each minute, hands each new alert group in Alertmanager to a headless run, at
    most 8 a day. Groups that start within 10 minutes of each other share one run, which waits
    until the first is 5 minutes old. `skynet-digest` (08:00) and `skynet-report` (Mondays 08:30) post the morning
    digest and the weekly report.
  - Each is a `skynet-run`: `claude -p --restricted` with AGENTS.md, its runbook
    (`runbooks/incident.md`, `digest.md`, `report.md`) and its data. It only reads: the repo,
    VictoriaMetrics, VictoriaLogs, and doco-cd's list and get tools.
  - `skynet-post` posts the answer to `#skynet` as the bot. Its token is `discord-bot.header`, a
    sops template curl reads.
  - State is in `/var/lib/skynet-runs`, with the reports kept 14 days.
  - By hand, as skynet: `DRY_RUN=1 skynet-digest` prints instead of posting, and
    `touch /var/lib/skynet-runs/paused` stops the incident runs.
- **The merge window** (`modules/window.nix`, ADR-0021), a dry run until `docs/plans/autonomy.md`
  step 6: it merges nothing.
  - `skynet-review` (19:00) reviews up to 6 open PRs a night that the window could take
    (Renovate's and the agent's, tier A or B), each once per commit (`runbooks/review.md`). It
    pulls a stack's new images on its host first, then posts the run's answer on the PR, marked
    with the commit and its verdict. Until step 6 it then removes those images again.
  - `skynet-window` (05:00) puts every open PR through `skynet-merge` and logs what would merge,
    then `skynet-verify all`, then the host a new kernel would have it reboot: one a night, from
    comin's `comin_need_to_reboot` and PBS's installed kernels, its guest read with the PVE
    `operate` token (ADR-0022). The log is `/var/lib/skynet-window/log/<date>.txt`, kept 30 days,
    and the morning digest reads it.
  - By hand, as skynet: `skynet-verify stack dmz/komga --now`, `skynet-verify host docker-dmz`,
    `skynet-merge <pr>`, `skynet-review <pr>` (with `DRY_RUN=1`, it prints instead of posting).
    `touch /var/lib/skynet-window/paused` stops the window.
- **LAN Nix cache:** harmonia on :5000 (`modules/nix-cache.nix`) serves ops's store to every other host
  (they're clients via `base.nix`). ops admits 10.10.0.0/16, and the OPNsense alias
  `ROLE_NIX_CACHE_CLIENTS` decides which hosts get through: a new host needs adding there. `nix-cache-key` generates the signing key once
  in `/var/lib/nix-cache-key/`. Its public half is `hosts/ops/cache.pub`, which switches the clients
  on. A rebuilt ops gets a new key, so update `cache.pub`.
- **Tailscale:** on Ali's tailnet as `tag:ops` (ADR-0014), userspace, so ops's own routes and DNS
  are unchanged. `ssh <machine>.<tailnet>.ts.net` goes through `tailscale nc` (`programs.ssh`, `Host
  *.ts.net`); what `tag:ops` may reach is set in the tailnet policy (Ali's admin console).
  `tailscale_authkey` (`hosts/ops/secret.sops.yaml`, tagged `tag:ops`) serves the first login only;
  the node key then stays in `/var/lib/tailscale`. A rebuilt ops needs a fresh key.
- **Permissions:** both sessions run in Claude Code **auto mode**: a classifier approves routine
  actions and sends anything risky to Ali as a Discord prompt. `.claude/settings.json` deny rules
  (merge, force-push, sudo on ops) and ask rules (doco-dmz's destroy and remove) apply in every mode.
- **Updates:** comin pulls `main` every 60 s.
- **Rebuild** (not drilled; restoring the guest from PBS is the quicker way back,
  `runbooks/restore.md`, case 4). ops is the one host the agent can't install, since it runs there:
  1. **Ali**, on the core node: the NixOS ISO,
     `wget -P /var/lib/vz/template/iso https://channels.nixos.org/nixos-26.05/latest-nixos-minimal-x86_64-linux.iso`,
     then `proxmox.sh`.
  2. **Ali**, in the VM's console: `sudo -i`, `ip -br link`, then
     `ip addr add 10.10.90.91/24 dev <if>; ip route add default via 10.10.90.1; echo nameserver 10.10.70.51 > /etc/resolv.conf`,
     and the installing machine's public key into `~/.ssh/authorized_keys`.
  3. From that machine, on VLAN 90 or the workstation:
     `nix run github:nix-community/nixos-anywhere -- --flake .#ops --target-host root@10.10.90.91 --generate-hardware-config nixos-generate-config hosts/ops/hardware.nix`.
     The new `hardware.nix`, the new recipient (`ssh-keyscan -t ed25519 10.10.90.91 | ssh-to-age`
     in `.sops.yaml`) and the new `agent.pub` and `cache.pub` go in a PR; Ali re-encrypts
     `hosts/ops/*.sops.yaml` for the new key and puts the new agent key on PBS (`runbooks/restore.md`,
     case 3).
  4. **Ali**, in the agent's session (`ssh aliammar@10.10.90.91`, then `skynet-attach`):
     `/login` (the Claude subscription), trust `~/skynet`, accept Remote Control,
     `/plugin install discord@claude-plugins-official`; DM the bot, then `/discord:access pair <code>`
     and `/discord:access policy allowlist`; then `claude remote-control` once, interactively, to
     accept its prompt.
- **The Discord bot** "Skynet" (Ali's Developer Portal app): Message Content Intent on, invited to
  the server with View Channels, Send Messages, Send in Threads, Read Message History, Attach Files
  and Add Reactions.
- **State worth keeping:** `/home/skynet/.claude` (logins, plugin, memory) and `/home/skynet/.gemini`
  (Antigravity's login and conversations), covered by PBS.
