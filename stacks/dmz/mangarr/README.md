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
  order; there, the group the series' profile puts first, then the earliest. A copy mostly narrower than
  the profile wants is passed over while another site has the chapter; where every site's is, the last
  site's is kept. A copy that ranks higher and comes later takes the file's place, and the old one stays in
  the recycle bin for a week; in Komga a read chapter stays read, and one only begun goes back to its first
  page if the new copy has another number of them. It ranks by this order alone, never by how sharp the pages are: the comics
  agent compares them when it adds a series, and sets the order.
- **Its profiles** are `comics-tools`' (`PROFILES` in `stacks/dmz/comics-agent/tools/comics_tools.py`): it makes
  them, picks one when it adds a series, and puts them back each day, so a change made on mangarr's page
  doesn't last.

  | Profile | For | Pages at least | First |
  |---|---|---|---|
  | `Default` | a manga | 750 px | the publisher's own copy, then TCB |
  | `Sharp` | one whose fans' pages Ali keeps till the book's are out | 1000 px | TCB, then any other fans' |
  | `Webtoon` | a series read as one long strip, made 800 px wide | 800 px | Asura |
  | `Narrow` | a manga with chapters no site has that wide | any | as `Default`, then Asura |

- **The official translation** takes the fans' place, in two steps:
  - within days of a weekly chapter the publisher's own copy is out, small (784 px, on Shueisha's own site
    too). MangaDot lists it under its translator's name (MANGA Plus, VIZ Media, Official), beside the fans'.
    mangarr swaps the chapters it follows by itself, and `comics-tools` has it fetch the others;
  - the book's pages (1200 px) are at Weeb Central some weeks after the volume is out in English (for One
    Piece, 16 to 20 months after the chapter). They take the place of the chapter's old ones there, at the
    same address, and the chapter gets a mark in the series' list (`/series/<id>/full-chapter-list`).
    `comics-tools` reads the marks each day, and has mangarr fetch what has become official (`official`).
- **Setup (once, the agent's, as root on docker-dmz through its API, `/api/v1/…` on port 8787 of the
  container's own address; ADR-0026):** the 19 other sites it ships on, off: `PUT catalogs`, each as
  `"2:<id>": {"enabled": false}`.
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
- A site added to a series is read in a job of its own, seconds later; what only that site has is unknown till
  then, and comes by itself after it. `POST series/<id>/refresh` answers the job that's running, which leaves
  out a site added since it began. `comics-tools` waits for it (`manga/sources`).
- A chapter's site can count otherwise than the others (Pokémon Adventures' volumes, everywhere but at Weeb
  Central): such a site stays out of the series, or its chapters are filed as others.
- Files of ours can be taken in as they are: laid in the recycle bin
  (`/opt/appdata/mangarr/config/recycle/<series>/<name>.cbz`), found by `POST recycle-bin/rescan`, and put in
  place by `POST recycle-bin/restore`. A file laid straight into its library it doesn't see.
- It reads the container's memory limit at start and lets its heap grow to half of it. A lower limit
  set while it runs (`docker update`) gets it killed.
- An update changes its database for good: going back to the old version needs
  `/opt/appdata/mangarr` from before it too (`runbooks/restore.md`).
