# mangarr

- **Purpose:** on trial beside Uchiyomi (#209), to see whether it can take its place: it follows
  manga, finds each new chapter on the sites Ali allows, and files it as a CBZ on Unraid. It reads
  the sites itself, so it needs neither an extension engine nor a browser beside it.
- **URL:** https://mangarr.aliammar.net (caddy-apps → `mangarr:8787` on `door-mangarr`). Inside and
  over Tailscale; not public.
- **Auth mode:** forward (the apps' Authelia, `admins`). Its own login is off
  (`MANGARR_AUTH_DISABLED`): whoever passes Authelia runs it.
- **Network:** `door-mangarr` (internal, shared with caddy-apps alone, from `hosts/docker-dmz`) and
  the stack's `egress`, its way out to the sites and AniList.
- **Library:** `Books/mangarr` on Unraid's `Storage` (`hosts/docker-dmz`: `/mnt/storage`) →
  `/data/manga`, as `<series>/<series> Ch.NNNN.cbz`. Neither Komga nor Uchiyomi reads that folder, so
  nothing shows twice in KMReader; mangarr's own page has a reader.
- **Which copy it takes:** the first of its sites that has the chapter, in the order MangaDot,
  Atsumaru, Weeb Central, MangaDex (`compose.yaml`; an added series gets all four that have it);
  there, the profile's group before another (TCB; Asura for webtoons), then the earliest. A copy
  mostly narrower than the profile wants (1000 px; 800 for webtoons, which are made that wide) is
  passed over while another site has the chapter. A copy that ranks higher and comes later takes the
  file's place, and the old one stays in the recycle bin for a week. It ranks by this order alone,
  never by how sharp the pages are.
- **Setup (once, the agent's, as root on docker-dmz through its API, `/api/v1/…` on port 8787 of the
  container's own address):**
  - the 19 other sites it ships on, off: `PUT catalogs`, each as `"2:<id>": {"enabled": false}`;
  - the profile, `PUT profiles/1`: `config.lowRes` `{"width": 1000, "action": "retry"}`,
    `config.allowUpgrades` `true`, `config.preferredScanlators` `["TCB"]`;
  - a second one, `Webtoon`, for a series read as one long strip, `POST profiles`: the first one's
    record with `id` 0, `lowRes.width` 800 and `preferredScanlators` `["Asura"]`;
  - the series Ali reads, each from its latest chapters on: One Piece from #1199, Omniscient Reader
    from #319 (`Webtoon`), Goodnight Punpun from #145, and Pokémon Adventures from volume 62, on Weeb
    Central alone (the others mix its volumes with chapters). Another is added in its page, or by the
    agent.
- **Data:** `/opt/appdata/mangarr/config` → `/config` (owner 99:100, `hosts/docker-dmz`): its
  database, its nightly backups of it (7 kept), logs and the recycle bin (backup class: data);
  `cache`, the covers (cache: `stacks/dmz/backup/excludes.txt`).
- **Secrets:** none.
- **Upstream:** [mangarr](https://github.com/Asion001/mangarr) ·
  [setup](https://github.com/Asion001/mangarr/blob/main/docs/setup.md) ·
  [settings](https://github.com/Asion001/mangarr/blob/main/docs/configuration.md); its API is at
  `/api/docs`.

**Gotchas**
- As it ships, 23 sites are on and it never replaces a file.
- After a burst of downloads (some 30 chapters), Atsumaru answers with its page lists shuffled.
  mangarr notices, by a chapter whose order it knows, and takes the next site; it never asks for that
  copy again. So a long series is better not fetched all at once.
- MangaFire answers it with 404 and OniSaga is behind Cloudflare, which it would need a solver for:
  both are off.
- It reads the container's memory limit at start and lets its heap grow to half of it. A lower limit
  set while it runs (`docker update`) gets it killed.
- An update changes its database for good: going back to the old version needs
  `/opt/appdata/mangarr` from before it too (`runbooks/restore.md`).
