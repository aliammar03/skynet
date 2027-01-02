# qbittorrent

- **Purpose:** the household's seedbox, for two things. It seeds our own private torrents from
  Unraid, so TorBox fetches our releases and AIOStreams' Library addon offers them
  (`docs/plans/own-releases.md`). And it downloads what BookOrbit orders from MyAnonamouse, a private
  tracker for books, and seeds that on (ADR-0031). Nothing else: anything else would leave from the
  house's IP, and waits for a decision record (a VPN, gluetun).
- **URL:** https://torrent.aliammar.net (caddy-apps → `qbittorrent:8080` on the `dmz` macvlan).
  Inside only: no tunnel line.
- **Auth mode:** forward: the apps' Authelia, group `admins`. qBittorrent skips its own login for
  the door (10.10.100.35) and for localhost; anyone else needs its password, which BookOrbit has
  (Settings).
- **Network:** the `dmz` macvlan, at 10.10.100.67, in OPNsense's `ROLE_TORRENT_CLIENTS` (rule 840:
  TCP and UDP out to any address and port; rule 700 above it still blocks the private ranges).
  Outbound only, no port forward: it dials whoever accepts incoming connections, as TorBox's clients
  do. And `door-qbittorrent` (internal, from `hosts/docker-dmz`), with BookOrbit alone.
- **Data:**
  - `/opt/appdata/qbittorrent/config` → `/config`: its settings and its torrents (backup class:
    data).
  - `/opt/appdata/qbittorrent/torrents` → `/torrents`: what it downloaded, in `books` and
    `audiobooks` (backup class: data; `hosts/docker-dmz` makes them). BookOrbit copies each into its
    library; the one here is for seeding, which the tracker wants for three days, and stays until
    Ali takes the torrent out.
  - Unraid's `Storage/Media/Releases` → `/releases`, read-only: one folder per release, its
    `.torrent` beside it. The releases' only copy: Unraid's own protection, not this host's backup.
- **Secrets:** none in git; its password is under Settings.
- **Settings:** `qBittorrent.conf` is its first start's; linuxserver copies
  `/defaults/qBittorrent.conf` into an empty `/config`, and from then on qBittorrent keeps them
  there:
  - save path `/releases`, no temp path: it seeds what's there, and a download fails on the
    read-only mount. A torrent that has a category goes to the category's own folder;
  - queueing off, no ratio or seeding-time limit: every torrent seeds, for good;
  - port 45731, as some private trackers turn away BitTorrent's usual ones, 6881 and up; on
    10.10.100.67 alone, so never on BookOrbit's network; UPnP and NAT-PMP off;
  - no login for the door's address and for localhost (`AuthSubnetWhitelist`, `LocalHostAuth`):
    Authelia is the one login, and the agent's calls from inside the container need no credential.
  - The agent, after a first start:
    - BookOrbit's two categories:
      `docker exec qbittorrent sh -c 'for c in books audiobooks; do curl -fsS -d category=$c --data-urlencode savePath=/torrents/$c http://127.0.0.1:8080/api/v2/torrents/createCategory; done'`
    - a random password for `admin`, the same here (`web_ui_password`, through `app/setPreferences`) and
      in BookOrbit's *Download clients*, and kept nowhere else. Until it has one, qBittorrent prints
      a temporary one at each start.
- **Adding a release** (the agent, root on docker-dmz): its folder and `.torrent` go in
  `/mnt/storage/Media/Releases/`, then
  `docker exec qbittorrent curl -fsS -F torrents=@/releases/<release>.torrent -F savepath=/releases http://127.0.0.1:8080/api/v2/torrents/add`.
  qBittorrent checks the files and seeds: `/api/v2/torrents/info` shows it `stalledUP` at
  progress 1 until a peer connects.
- **Upstream:** [qBittorrent](https://github.com/qbittorrent/qBittorrent/wiki) ·
  [WebUI API](https://github.com/qbittorrent/qBittorrent/wiki/WebUI-API-(qBittorrent-5.0)) ·
  [the image](https://docs.linuxserver.io/images/docker-qbittorrent/)

**Gotchas**
- A category without its folder would put BookOrbit's torrents in `/releases`, where they fail: both
  have to be there before it orders.
- DHT, PEX and LSD stay on, qBittorrent's defaults: libtorrent turns them off for a private
  torrent, and it holds no other kind.
- One of our own torrents whose files aren't all in `/releases` stops at `missingFiles` or `error`
  (read-only), rather than downloading.
