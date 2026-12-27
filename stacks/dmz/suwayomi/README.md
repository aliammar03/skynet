# suwayomi

- **Purpose:** a manga web page of Ali's own: Suwayomi runs Mihon's extensions, with its own library,
  downloads and reader. Nothing else in the lab uses it: mangarr follows the manga the comics agent
  looks after (`stacks/dmz/mangarr`). It and its solver take 1.4 GB of memory for this page alone (the
  week to 2026-12-27); Ali keeps it (2026-12-26).
- **URL:** https://suwayomi.aliammar.net (caddy-apps → `suwayomi:4567` on `door-suwayomi`). Inside and
  over Tailscale; not public.
- **Auth mode:** forward (the apps' Authelia, `admins`). Its own login is off.
- **Services:** `suwayomi`; `suwayomi-flaresolverr`, the Cloudflare solver (a headless Chrome), for the
  sites behind Cloudflare.
- **Network:** `door-suwayomi` (internal, shared with caddy-apps alone, from `hosts/docker-dmz`), and
  `backend`, the stack's own network with the solver and its way out.
- **Library:** on Unraid's `Storage` (`hosts/docker-dmz`: `/mnt/storage`), as
  `mangas/<source>/<series>/`: `Books/Manga/suwayomi`, each comic source's folder mounted over from
  `Books/Comics/suwayomi/<source>` (one compose line per comic extension: BatCave, ComicHubFree, Read
  Comics Online, XOXO Comics). Komga reads both. It downloads the new chapters of the series followed on
  its page by itself.
- **Data:** `/opt/appdata/suwayomi/engine`: its extensions, database and settings (owner 1000, from
  `hosts/docker-dmz`; backup class: data); its `cache/` (cache: `stacks/dmz/backup/excludes.txt`).
- **Secrets:** none.
- **Upstream:** [Suwayomi-Server](https://github.com/Suwayomi/Suwayomi-Server) ·
  [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr)

**Gotchas**
- An update changes its database for good: going back to the old version needs `/opt/appdata/suwayomi`
  from before it too (`runbooks/restore.md`).
- FlareSolverr's Chromium logs D-Bus errors at start; they're harmless.
- The library folders are `create_host_path: false`: with Unraid down, it doesn't start (doco-cd retries
  it) rather than download onto docker-dmz's own disk.
- A new comic extension: its folder in `Books/Comics/suwayomi/` and its line in compose (PR), or its
  downloads land in Manga.
