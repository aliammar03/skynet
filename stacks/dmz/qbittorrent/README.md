# qbittorrent

- **Purpose:** the household's seedbox (`runbooks/own-release.md`). It seeds our own private
  torrents from Unraid, so TorBox fetches our releases and AIOStreams' Library addon offers them. It
  seeds nothing else: anything else would leave from the house's IP, and waits for a decision
  record (a VPN, gluetun).
- **URL:** https://torrent.aliammar.net (caddy-apps → `qbittorrent:8080` on the `dmz` macvlan).
  Inside only: no tunnel line.
- **Auth mode:** forward: the apps' Authelia, group `admins`. qBittorrent skips its own login for
  the door (10.10.100.35) and for localhost; anyone else meets a password nobody keeps (Settings).
- **Network:** only the `dmz` macvlan, at 10.10.100.67, in OPNsense's `ROLE_TORRENT_CLIENTS` (rule
  840: TCP and UDP out to any address and port; rule 700 above it still blocks the private ranges).
  Outbound only, no port forward: it dials TorBox's clients, which accept incoming connections.
- **Data:**
  - `/opt/appdata/qbittorrent/config` → `/config`: its settings and its torrents (backup class:
    data).
  - Unraid's `Storage/Media/Releases` → `/releases`, read-only: one folder per release, its
    `.torrent` beside it. The releases' only copy: Unraid's own protection, not this host's backup.
- **Secrets:** none.
- **Settings:** `qBittorrent.conf` is its first start's; linuxserver copies
  `/defaults/qBittorrent.conf` into an empty `/config`, and from then on qBittorrent keeps them
  there:
  - save path `/releases`, no temp path: it seeds what's there, and a download fails on the
    read-only mount;
  - queueing off, no ratio or seeding-time limit: every torrent seeds, for good;
  - port 6881; UPnP and NAT-PMP off;
  - TCP only (`BTProtocol`): a μTP connection to TorBox can stall, sending nothing yet never
    dropping. A setting changed after the first start goes in through the API
    (`app/setPreferences`) and here too;
  - no login for the door's address and for localhost (`AuthSubnetWhitelist`, `LocalHostAuth`):
    Authelia is the one login, and the agent's calls from inside the container need no credential.
  - The agent, after a first start: a random WebUI password nobody keeps, so qBittorrent stops
    printing a temporary one at each start:
    `docker exec qbittorrent sh -c 'pw=$(head -c 24 /dev/urandom | base64 | tr -d "/+="); curl -fsS --data-urlencode "json={\"web_ui_password\":\"$pw\"}" http://127.0.0.1:8080/api/v2/app/setPreferences'`
- **Adding a release** (the agent, root on docker-dmz): its folder and `.torrent` go in
  `/mnt/storage/Media/Releases/`, then
  `docker exec qbittorrent curl -fsS -F torrents=@/releases/<release>.torrent -F savepath=/releases http://127.0.0.1:8080/api/v2/torrents/add`.
  qBittorrent checks the files and seeds: `/api/v2/torrents/info` shows it `stalledUP` at
  progress 1 until a peer connects.
- **Upstream:** [qBittorrent](https://github.com/qbittorrent/qBittorrent/wiki) ·
  [WebUI API](https://github.com/qbittorrent/qBittorrent/wiki/WebUI-API-(qBittorrent-5.0)) ·
  [the image](https://docs.linuxserver.io/images/docker-qbittorrent/)

**Gotchas**
- A first start prints a temporary WebUI password to the log, until the step above.
- DHT, PEX and LSD stay on, qBittorrent's defaults: libtorrent turns them off for a private
  torrent, and it holds no other kind.
- A torrent whose files aren't all in `/releases` stops at `missingFiles` or `error` (read-only),
  rather than downloading.
