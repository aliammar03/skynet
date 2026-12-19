# aiostreams

- **Purpose:** AIOStreams, a Stremio addon that gathers streams from many sources (debrid, usenet,
  other addons) into one. Its built-in Usenet engine streams the household's Usenet results itself,
  from Ali's provider accounts: the video comes through this container.
- **URL:** https://aiostreams.aliammar.net (caddy-apps → `aiostreams:3000` on the `dmz` macvlan).
  Public through the tunnel: Stremio clients call the addon from anywhere. Through the tunnel the
  routes that take a password login answer 403 (caddy-apps' site): password sign-in, the
  dashboard, the proxy, WebDAV and the SABnzbd and qBittorrent APIs. So do the engine's streams
  (`/api/v1/engine`, `/api/v1/usenet`): Cloudflare's tunnel doesn't carry our own video. They work
  inside the lab and over Tailscale.
- **Auth mode:** oidc: sign-in through the apps' Authelia (client `aiostreams`), beside its own local
  login (`AIOSTREAMS_AUTH`). Groups map to permissions: `admins` → admin, `family` → createConfig.
  The addon's own URLs (the ones Stremio holds) carry their config and need no sign-in. The agent
  signs in locally as `skynet`, an admin (ADR-0023): it reads the dashboard and edits the
  household's configuration, saved to its account. The instance's settings change in compose.
  `household` has `service` only: the household configuration's AIOStreams service streams through
  the engine with it, and it opens nothing else.
- **Network:** only the `dmz` macvlan, at 10.10.100.65 (v1's address), so OPNsense rule 820
  (`ROLE_USENET_CLIENTS` → usenet 119/563) names it: the engine's provider connections (TLS, 563).
  Not on `edge`: a public app with a foot in both networks would reach every app on `edge` and
  every neighbour on the macvlan.
- **Data:** `/opt/appdata/aiostreams/data` → `/app/data`: the database (users, configs) and the
  engine's records (`engine/`) (backup class: data). Copied from v1. Its `cache/` (the engine's
  segment cache, 2 GB at most, and grabbed NZBs and torrents) is cache: not backed up.
- **Secrets:**
  - `secret.sops.env` (from v1): `SECRET_KEY` (encrypts stored configs: keep v1's, or every saved
    config is lost), `DATABASE_URI`, `AIOSTREAMS_AUTH` (with the agent's `skynet`, its password
    also in `hosts/ops/aiostreams.sops.yaml`), and v1's unused
    `AIOSTREAMS_OIDC_CLIENT_ID`/`_SECRET`;
  - `oidc.sops.env` (agent-generated): `AIOSTREAMS_OIDC_CLIENT_SECRET` for the apps' Authelia. It's
    listed after `secret.sops.env`, so it wins; the client ID is in compose.
  - `usenet.sops.env` (Ali types it): `USENET_PROVIDERS`, the engine's provider accounts, one JSON
    line (`{id, name, host, port, tls, username, password, maxConnections, priority, isBackup}`;
    the lowest `priority` first). Easynews first, Blocknews only for what it misses (`isBackup`).
    The same accounts serve SABnzbd (comics), so their connections add up against each plan's
    limit. Setting it locks the dashboard's provider list.
- **Upstream:** [AIOStreams](https://github.com/Viren070/AIOStreams) ·
  [SSO](https://github.com/Viren070/AIOStreams/blob/main/packages/docs/content/docs/guides/sso.mdx)

**Gotchas**
- Stable releases (`v<version>`). Since 2.35 it refuses a database migrated by a different build
  (its migrations' names must match), so it stays on one channel. v1's nightly database moved to
  stable cleanly: all its migrations are in the stable release under the same names.
- An older release won't start on a database a newer one migrated ("Database is at migration 59
  but this build only knows up to 49"). A rollback puts the data back too
  (`skynet-restore local aiostreams <snapshot>`), not only the revert.
- It calls its issuer (`login.aliammar.net`) and aiometadata from inside, through Technitium: both
  are .35, caddy-apps' address on the same macvlan.
- A variable in compose locks its dashboard setting. Two are pinned over what v1's database still
  holds: `LOG_LEVEL` (it says debug) and `REQUEST_URL_MAPPINGS` (it sends aiometadata to v1's
  10.10.40.66:3000, which no longer answers).
- A Usenet addon (Newznab, Easynews Search) with no Services chosen offers every service it can,
  TorBox included, whose Usenet needs its Pro plan: each one names the AIOStreams service.
- A metered block account goes into `USENET_PROVIDERS` as a backup (`isBackup`), or the engine
  spends it like the rest.
