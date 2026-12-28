# mangarr

- **Purpose:** manga (ADR-0026): it follows a series on several sites at once, finds each new chapter, and
  files it as a CBZ on Unraid, where Komga reads it. It reads the sites itself, so it needs neither an
  extension engine nor a browser beside it. The comics agent runs it day to day
  (`stacks/dmz/comics-agent`); its page is there for Ali too.
- **URL:** https://mangarr.aliammar.net (caddy-apps → `mangarr:8787` on `door-mangarr`). Inside and
  over Tailscale; not public.
- **Auth mode:** forward (the apps' Authelia, `admins`). Its own login is off
  (`MANGARR_AUTH_DISABLED`): whoever passes Authelia runs it, and so does whatever shares a network
  with it.
- **Network:** `door-mangarr` (internal, from `hosts/docker-dmz`), shared with caddy-apps and
  `comics-tools` alone, and the stack's `egress`, its way out to the sites and AniList.
- **Library:** `Books/Manga/mangarr` on Unraid's `Storage` (`hosts/docker-dmz`: `/mnt/storage`) →
  `/data/manga`, as `<series>/<series> Ch.NNNN.cbz`, in Komga's Manga library (`stacks/dmz/komga`).
  A chapter carries a ComicInfo; a series, a `cover.jpg`, which Komga shows until Komf brings one. No
  `series.json` (`compose.yaml`): Komga would put its title, summary and genres over Komf's.
  - Uchiyomi's chapters (to 2026-12-27) are among them, byte for byte: all of 20th Century Boys, Goodnight
    Punpun, Pokémon Adventures and Vagabond so far, and Omniscient Reader’s Viewpoint but for #125 to #315.
    mangarr knows them as files without a site, and doesn't follow them, so only the official translation
    takes their place by itself.
  - One Piece's #1200.5 is a file beside its own chapters: no site of its lists it.
- **Which copy it takes:** the first of the series' sites that has the chapter, in the series' own
  order; there, the profile's group before another (TCB; Asura for webtoons), then the earliest. A copy
  mostly narrower than the profile wants (1000 px; 800 for webtoons, which are made that wide) is
  passed over while another site has the chapter: where every site's is, the last site's is kept, so a
  series with such chapters gets the profile without that rule. A copy that ranks higher and comes later
  takes the file's place, and the old one stays in the recycle bin for a week. It ranks by this order
  alone, never by how sharp the pages are: the comics agent compares them when it adds a series, and sets
  the order.
- **The official translation** takes the fans' place once it's out at full size. Of a weekly manga it's out
  within days, but small (784 px, on Shueisha's own site too), and the profile passes that over for the
  fans'; the book's pages (1200 px) are at Weeb Central some weeks after the volume is out in English (for
  One Piece, 16 to 20 months after the chapter). They take the place of the chapter's old ones there, at the
  same address, and the chapter gets a mark in the series' list (`/series/<id>/full-chapter-list`).
  `comics-tools` reads the marks each day, and has mangarr fetch what has become official (`official` in
  `stacks/dmz/comics-agent/tools/comics_tools.py`).
- **Setup (once, the agent's, as root on docker-dmz through its API, `/api/v1/…` on port 8787 of the
  container's own address; ADR-0026):**
  - the 19 other sites it ships on, off: `PUT catalogs`, each as `"2:<id>": {"enabled": false}`;
  - the profile, `PUT profiles/1`: `config.lowRes` `{"width": 1000, "action": "retry"}`,
    `config.allowUpgrades` `true`, `config.preferredScanlators` `["TCB"]`;
  - two more, `POST profiles`, each the first one's record with `id` 0 and its own name: `Webtoon`, for a
    series read as one long strip (`lowRes.width` 800, `preferredScanlators` `["Asura"]`), and `Narrow`,
    for one with chapters no site has that wide (`lowRes.action` `"keep"`, `preferredScanlators`
    `["TCB", "Asura"]`). `comics-tools` picks among the three by name when it adds a series: by its kind,
    and by what `manga/compare` measured.
- **Sites are Ali's:** Ali names one, and the agent turns it on. On: MangaDot, Atsumaru, Weeb Central,
  MangaDex. Licensed series come from their publishers' apps, or as bought DRM-free files in the library.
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
  copy again.
- It goes by a chapter's address: pages a site has changed behind one it doesn't see, nor asks for again when
  its own copy came from there. To a link made new (`POST series/<id>/sources/<link>/replace` with the same
  address) all of a site's copies are new; it then fetches every chapter it follows whose copy came by the
  old one.
- MangaFire answers it with 404 and OniSaga is behind Cloudflare, which it would need a solver for:
  both are off.
- A site that doesn't answer is asked again for ever, and the chapter waits. A copy that fails three times
  is ruled out, and the next site's taken; once every site's is, the chapter is given up. `comics-tools`
  has it try them all again after six hours, and tells the agent after a day.
- A chapter's site can count otherwise than the others (Pokémon Adventures' volumes, everywhere but at Weeb
  Central): such a site stays out of the series, or its chapters are filed as others.
- Files of ours can be taken in as they are: laid in the recycle bin
  (`/opt/appdata/mangarr/config/recycle/<series>/<name>.cbz`), found by `POST recycle-bin/rescan`, and put in
  place by `POST recycle-bin/restore`. A file laid straight into its library it doesn't see.
- It reads the container's memory limit at start and lets its heap grow to half of it. A lower limit
  set while it runs (`docker update`) gets it killed.
- An update changes its database for good: going back to the old version needs
  `/opt/appdata/mangarr` from before it too (`runbooks/restore.md`).
