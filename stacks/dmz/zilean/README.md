# zilean

- **Purpose:** our own Zilean, an index of Debrid Media Manager's shared hashlists (the torrents
  people keep on their debrid accounts), for AIOStreams' built-in Zilean addon: it searches Zilean's
  Torznab API by IMDb id (`BUILTIN_ZILEAN_URL` in `stacks/dmz/aiostreams/compose.yaml`). Every hour
  Zilean pulls the hashlists from GitHub (`debridmediamanager/hashlists`) and parses the new ones;
  every 14 days it reloads IMDb's title list, which it matches each torrent against. Comet, StremThru
  Torz and Meteor read the same hashlists, so Zilean adds few torrents of its own: it is a local copy
  that doesn't time out or rate-limit.
- **URL:** https://zilean.aliammar.net (caddy-apps → `zilean:8181` on `door-zilean`), not public (no
  tunnel line). The door answers `/healthchecks/ping` and `/healthchecks/ready` to anyone (Gatus),
  the rest only to AIOStreams (10.10.100.65).
- **Auth mode:** none: Zilean has no login, so the door's address check stands in. (Its API key, in
  `settings.json`, guards only its admin endpoints, unused here.)
- **Network:** `door-zilean` (internal, shared with caddy-apps alone, from `hosts/docker-dmz`) and
  the stack's own `backend`: its Postgres, and its way out to GitHub and IMDb's datasets (:443).
- **Data:** `/opt/appdata/zilean` (backup class: cache: empty folders rebuild from GitHub and IMDb,
  Gotchas):
  - `data` → `/app/data` (owner 100:101, `hosts/docker-dmz`): the hashlists' clone, the copy of its
    pages that Zilean parses, IMDb's title list and `settings.json` (~4 GB);
  - `postgres` → `zilean-postgres` (owner 70; the image fixes it): the index.
- **Secrets:** `secret.sops.env`: `POSTGRES_PASSWORD` (agent-generated), read by both containers.
- **Upstream:** [h1n054ur/zilean](https://github.com/h1n054ur/zilean), the community fork that carries
  on [iPromKnight/zilean](https://github.com/iPromKnight/zilean).

**Gotchas**
- Each sync copies the clone's 16k pages over the copy Zilean parses. On btrfs .NET's copy shares
  the clone's blocks (a reflink: the 651 MiB copy takes no space of its own), so `/opt/appdata`'s
  snapshots keep only the pages that changed, and the git data a repack rewrites.
- v4.2.0, the newest image, decodes some hashlists wrong (the LZ-string case where a code names the
  entry being built), so it skips those lists. The fork's `main` has the fix (2026-10-29), not yet
  tagged; Renovate opens the PR when a tag comes.
- A first import (empty folders) loads IMDb's titles (~2 min), then every hashlist, at ~1 million
  new torrents an hour on 4 CPUs; a torrent already stored from another list is only checked. RTN's
  title parsing (Python, one thread) and the IMDb matching set that pace. Searches answer with what
  is in so far.
- IMDb matching runs on Lucene (`Zilean__Imdb__UseLucene`). The default matcher compares a torrent
  with every IMDb title of its years: ~15 torrents/s on 4 CPUs, days for a first import. Lucene is
  ~25 times faster and measured 520 MiB; Zilean's docs still say ~3 GB.
- Postgres 16, as in Zilean's own compose: a new major can't open the data directory, so Renovate
  keeps within 16 (`renovate.json`). Being a cache, it can also start again from an empty folder.
