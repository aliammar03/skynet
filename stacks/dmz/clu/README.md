# clu

- **Purpose:** Western comics, in one stack:
  - **CLU** (Comic Library Utilities) follows Ali's series (Metron) and finds their missing issues on
    Usenet (NZBGeek and altHUB, downloaded by SABnzbd), then GetComics, whose search runs on a local index of
    GetComics' sitemap and scores every result against the wanted issue (with Download Packs on,
    the pack holding a missing issue is taken once and the rest of its range skipped). It unpacks,
    renames and files what it gets into series folders in its library, and has a pull list, bulk
    CBR→CBZ, a CBZ editor and ComicInfo tools. It tags from Metron and ComicVine, ComicVine first
    from a local copy of its database.
  - **SABnzbd** downloads CLU's NZBs from Easynews, and BookOrbit's: the books (`stacks/dmz/bookorbit`).

  Manga is mangarr's: CLU tags manga but has no manga sources, and its scorer rejects
  volume-numbered releases (2026-10-30).
- **URL:** through caddy-apps, inside and over Tailscale, not public: https://clu.aliammar.net (→
  `clu:5577` on `door-clu`), https://sabnzbd.aliammar.net (→ `sabnzbd:8080` on the `dmz` macvlan).
- **Auth mode:** forward, both: the apps' Authelia, group `admins`, a password (`one_factor`).
  Their own logins stay off (CLU single-user has none): whoever passes Authelia runs them.
- **Network:**
  - CLU: `door-clu` (internal, with caddy-apps alone, from `hosts/docker-dmz`), the stack's `egress`
    (GetComics, MEGA, Pixeldrain, Metron, NZBGeek, ComicVine) and `backend` (`http://sabnzbd:8080`).
  - SABnzbd: on the `dmz` macvlan at 10.10.100.66, in OPNsense's `ROLE_USENET_CLIENTS` (rule 820:
    usenet ports 119/563), so it alone leaves on the usenet ports (`stacks/README.md` →
    Networks); on the internal `backend`; and on `door-sabnzbd` (internal, from `hosts/docker-dmz`)
    with BookOrbit alone, as CLU, on `backend`, has no login (ADR-0029). caddy-apps reaches it on the
    macvlan by name, and it
    shows its pages to that address only: `local_ranges` 10.10.100.35, `inet_exposure` 3 (from
    anywhere else, its API with its key and nothing more), `verify_xff_header` 0 (the client in
    `X-Forwarded-For` is Ali's, not the door's). Easynews: `news.us.easynews.com`, port 119, no SSL;
    its US hosts, not its EU ones (0.25 MB/s from here against 17–25 MB/s).
    Ali's three block or fill accounts, each on another backbone than Easynews (Omicron), at
    priority 1, so SABnzbd asks them only for articles Easynews lacks: Thundernews
    (UsenetExpress, `news.thundernews.com`), Bulknews (Abavia, `news.bulknews.eu`) and Blocknews
    (NetNews, `eunews.blocknews.net`), all on 563 with SSL. They rescue articles a backbone has
    lost, not a post that was damaged when uploaded (malformed everywhere): that needs a repost.
- **Data:**
  - `/opt/appdata/clu/config` → CLU's `/config`: its database (settings, library index, wanted list,
    the Metron, ComicVine and NZBGeek keys) and its own backups of it (backup class: data); `trash`,
    what it removed or swapped out, the last 5 GB (cache: `stacks/dmz/backup/excludes.txt`);
  - `/opt/appdata/clu/sabnzbd` → SABnzbd's `/config`: its settings with Easynews' login and its API
    key, queue and history (data); `logs` (cache);
  - on the host's ext4, outside `/opt/appdata`'s snapshots and the backup (`hosts/docker-dmz` makes
    them, `99:100`): `/var/cache/clu/thumbnails` → `/cache` (covers); `/var/cache/clu/comicvine` →
    `/comicvine` (`localcv.db`, ComicVine's data as one SQLite file, 3.2 GB, which CLU downloads
    from a public mirror every two weeks; a refresh holds about 7 GB for a few minutes: the old file,
    the zip and the new one. The mirror answers 404 since some time in November or December 2026, so
    the copy is 2026-10-30's); `/var/cache/clu/downloads` →
    CLU's `/downloads` (`temp/`, where downloads arrive, and `processed/`, before filing);
    `/var/cache/sabnzbd` → SABnzbd's `/downloads`, in it `books` and `audiobooks`, BookOrbit's
    categories: BookOrbit copies each book out, and the host empties both of what's older than 14 days;
    and `/var/cache/sabnzbd/clu` → `/usenet` in both CLU and SABnzbd: SABnzbd's `clu` category, where
    finished jobs wait for CLU (CLU looks for a job at the path SABnzbd reports, so the path is the
    same in both);
  - CLU's library `/data` = Unraid's `Books/Comics/clu` (`hosts/docker-dmz`: `/mnt/storage`), as
    `<publisher>/<series>/`. Files land there as `99:100` (Unraid's `nobody:users`, all_squash),
    the user CLU runs as (`PUID`/`PGID`).
- **Secrets:** none in git. Ali's Metron account, ComicVine, NZBGeek and altHUB keys live in CLU's database,
  his Easynews, Thundernews, Bulknews and Blocknews logins in SABnzbd's settings; SABnzbd's API key
  in SABnzbd's settings, CLU's database and BookOrbit's.
- **Setup:**
  - Ali: CLU → Settings → Metadata providers: Metron (its Wanted list, pull list and subscriptions
    need it) and the ComicVine key; → Download & API → Indexers: NZBGeek
    (`https://api.nzbgeek.info`) and altHUB, with his API keys. SABnzbd's wizard: the Easynews login; → Config →
    Servers: the three fill servers as above, with their logins.
  - The agent, as root on docker-dmz (ADR-0011), through CLU's API: Download Packs and CBR→CBZ on;
    timezone `5` (an hour offset);
    folder monitoring on; sources `usenet`, then `getcomics`; SABnzbd as its Usenet client
    (`sabnzbd`, 8080, SABnzbd's API key, category `clu`); the schedules (CLU takes UTC): the
    GetComics index at 00:30, the series sync at 03:00 (each followed series' issues from Metron
    again, then the creators Metron added since; off as CLU ships, and without it CLU never learns of
    an issue announced after a series was added), the auto-download at 03:30, the library index at
    04:30, Pakistan time;
    the local ComicVine database: its path `/comicvine/localcv.db`, its two-weekly refresh on, a
    first download (`POST /api/providers/comicvine_sqlite/update`); the library's metadata providers
    in the order Metron, ComicVine (local), ComicVine (its API, for issues newer than the copy);
    file names `{series_name} ({volume_year}) #{issue_number}`, the issue number padded to three digits (its default):
    `Ultimate Spider-Man (2000) #004.cbz`; series folders `{publisher}/{series_name} ({start_year})`
    (`CUSTOM_MOVE_PATTERN`), which the Subscribe dialog suggests:
    `DC Comics/Watchmen (1986)`; its trash on the app-data disk, 5 GB of it (`TRASH_DIR`
    `/config/trash`, `TRASH_MAX_SIZE_MB` 5120: the default, 1 GB in `/cache`, is on the system disk).
    Those through `core.settings.set_setting` in the container and a
    restart: its Settings page saves every field at once, so a partial save resets the rest. WATCH
    `/downloads/temp` and TARGET `/downloads/processed`, saved (`POST /api/config/folder-paths`):
    unsaved, its monitor used them as defaults, but its path guard refused `processed/`, so no CBR
    was converted.
  - The agent, in SABnzbd: through its API, `sabnzbd.aliammar.net` in `host_whitelist`, folders
    `/downloads/incomplete` and `/downloads/complete`, the categories `clu` → `/usenet`, `books` →
    `/downloads/books` and `audiobooks` → `/downloads/audiobooks`, completed jobs archived after 14 days
    (`history_retention_option` `days-archive`, `history_retention_number` 14: why, in
    `stacks/dmz/bookorbit/README.md` → Gotchas), `verify_xff_header` 0, the Easynews server above with
    20 connections and 5 articles per request;
    in `sabnzbd.ini` while it's stopped (its API refuses these two), `local_ranges =
    10.10.100.35/32,` and `inet_exposure = 3`.
- **Patches:** `patches/apply.py` fixes nineteen things in CLU v7.6 at each start, before CLU's
  entrypoint (its `clu-patch:` lines in the log). By name:
  - `bigger-post-wins-ties`: among results with the same score the bigger post wins (CLU takes the
    first: All Star Superman #1 came as a scan);
  - `search-undated-issues`: an issue with no on-sale date counts as out by its cover date (Metron
    lacks on-sale dates for many older issues, Watchmen #2–#12 among them, and CLU never searches for
    those);
  - `cover-year`: the nightly search dates an issue by its cover year, the year posts carry: CLU uses
    the on-sale year and rejects any other, so an issue on sale in October to December isn't found
    (Ultimate Spider-Man (2000) #15: on sale 2001-11, cover 2002-01, posted as "(2002)");
  - `name-from-series`: a filed issue is named from CLU's record of its series, the series' start year.
    CLU takes the year from the release's own tags, where it can be ComicVine's series id
    (Marika-Empire's Watchmen would be `(3622)`), or from its name;
  - `hyphen-is-space`: a hyphen is a space when a release's series name is matched (CLU scores
    Zone-Empire's digital "All-Star Superman" 0 against Metron's "All Star Superman" and takes the
    scans);
  - `post-names`: a scene-style post name (`Absolute.Batman.001.2024.Webrip…`,
    `Ultimate.Spider-Man.064-000`) is read with spaces, a decimal issue (`001.5`) keeping its dot, and
    a trailing "REPOST" is ignored. CLU matches none of them;
  - `other-editions`: another edition of an issue (a director's cut, a preview, a `digital-mobile` or DC
    W.I.P. reformat, a noir or facsimile edition), or one in another language, is never the issue,
    unless the series is that edition: with the regular post absent CLU takes The Last Ronin #1's
    Director's Cut, and it scores a French copy as high as the English one;
  - `failover`: when SABnzbd fails a post (articles missing or damaged), CLU grabs the next-best accepted
    one, until one completes or none is left, and never takes a failed post again (kept, as title and
    size, in `/config/skynet_failed_posts.json`);
  - `whole-history`: CLU asks SABnzbd for its last 200 finished downloads. SABnzbd tells of ten unless asked
    for more: when more end between two looks, as a big order's dead posts do, CLU shows the others as
    downloading until it restarts, and never files what came;
  - `quiet-search`: what CLU's own search downloads sends no alert, done or failed (an arc of 64 issues sent
    143): comics-tools tells what came, CLU's digest what it filed. A download started by hand still alerts;
  - `damaged-posts`: a finished download is read to its end before it's unpacked and filed, and one that's
    damaged is a failed post, so the next is taken. SABnzbd calls it complete (what was posted was
    damaged already), CLU can't unpack it, and the issue stays missing with a broken file in
    `processed/`;
  - `retry-failed-downloads`: a download that failed outright leaves its issue to the next nightly
    search: CLU holds every queued issue off for seven days. One that completed but wasn't filed is
    still held, CLU's guard against fetching it again every night;
  - `aliases-searched`: a series' search aliases (its page → Search aliases) are searched on Usenet too,
    not only used to score (Metron's "TMNT: The Last Ronin" is posted as "Teenage Mutant Ninja
    Turtles - The Last Ronin");
  - `aliases-in-search-window`: and in an issue's search window, which `comics/search` uses;
  - `aliases-from-comicvine`: a series' aliases are filled from the local ComicVine copy, on subscribing
    and before the nightly search (or a check of the series) first searches it: its volume's name when
    it differs from Metron's, and its aliases. They show, and can be edited, on the series page; each
    name is offered once (kept in `/config/skynet_offered_aliases.json`), so one deleted there stays
    deleted;
  - `half-issues`: a half issue is one number however it's written (Metron's "½", a download's "000.5",
    "1/2"), and is filed as `#000.5`, which sorts before #1. CLU never pairs "½" with ".5";
  - `issue-dates`: a read-only route, `GET /api/skynet/issue-dates`, lists each filed issue's file with its
    series and number, Metron's cover date, the day it went on sale and Metron's cover picture: an issue's
    ComicInfo holds only the cover month, and no route of CLU's gives the others for a series it doesn't
    follow. comics-tools sets Komga's release dates from it (`comics/dates`), checks a new comic's cover
    against it, and finds which issue a broken file is;
  - `arc-issues`: a read-only route, `GET /api/skynet/arc/<list|arc>/<id>`, gives the issues of a reading order
    or a story arc of Metron's, in order: each one's series, number and dates, and whether it's marked a tie-in.
    CLU makes a reading list of them, matched to files by name, and tells nobody which issues they were.
    `comics/arcs` reads it;
  - `trash-in-order`: a full trash gives up first what went into it first. CLU goes by each file's own
    date, so a comic from October, swapped out a minute ago, would go before others trashed weeks back,
    and `comics/undo` couldn't bring it back.

  A fix whose text CLU's code no longer has (after an update) is left out with a `clu-patch:` line,
  and that whole file runs as shipped, so one moved line in `usenet.py` drops its six fixes. The test
  fails on that, in CI too, so an update merges only once `apply.py` fits it. On a CLU update or a
  change to `apply.py`, from ops: `patches/test/run.sh --each`. It runs, with no network:
  - CLU's matcher on `test/posts.json`: 517 real posts for 15 issues that tripped it, each labelled. It
    has to find all 15, always the best copy, recognise 44 of the 49 right posts and take no wrong one;
  - its filing match on file names like ones that stuck;
  - CLU whole, on a made-up library: its nightly search, a post that fails or is damaged, its filing, its search
    window, an arc's issues, and what comics-tools leans on: a file it can't place, filed once it's renamed
    (`comics/get`), the swap of a library file (`comics/replace`) and its undoing (`comics/undo`);
  - then all of it again with each fix left out in turn. One that no test misses is CLU's own now: drop
    it.
- **Upstream:** [CLU](https://github.com/allaboutduncan/clu-comics) · [docs](https://clucomics.org) ·
  [SABnzbd](https://sabnzbd.org/wiki/)

**Gotchas**
- It goes on to GetComics only for an issue it finds no post of on Usenet. One whose posts all turn out
  dead, as an old comic's often do, gets there with the next search, which leaves those out. comics-tools
  asks for that one itself, within the same order.
- CLU's entrypoint runs CLU as root (its *Container user* notice) when `/downloads/temp`,
  `/downloads/processed`, `/data` or `/cache` isn't writable by `PUID:PGID`: the host makes them as
  `99:100` first (`hosts/docker-dmz`).
- It files once finished downloads have emptied its `temp/`; a straggler waits in `processed/` until
  the next one, or `POST /api/scan-downloads`. It files only issues it still wants: a better copy of an
  issue it has (a digital release for a scan) stays in `processed/` until comics-tools' `comics/replace`
  swaps it in. That is CLU's own swap (its Library Health page's), which tags nothing, so
  `comics/replace` has CLU tag the folder after it.
- Its trash loses a file it can't move there (a full disk): what it says it moved, check.
- An issue's Edit window unpacks it in place, as `<name>.zip` and `<name>_folder`; only Save packs
  it back, and closing the window leaves it unpacked. comics-tools puts an issue left so for a day back
  as it was (`comics/unpacked`: CLU's rename back to `.cbz`, the unpacked pages to its trash).
  Re-packing a CBZ whose pages sit in one subfolder can stop half-way with no error logged, leaving the
  same pair: grab another copy instead.
- A series page's "check for missing issues" is a real search and download, not a count.
- It names a download in `temp/` from the release's name, where `{volume_year}` can only be the year
  in that name (the cover year: `Watchmen (1987) #005`); `name-from-series` renames it at filing
  (`Watchmen (1986) #005`).
- With its GetComics index empty, its searches go live, several variants an issue: GetComics
  answered 429 (too many requests) 213 times in 20 minutes on 2026-10-30. Usenet first keeps that
  down; the index fills for followed series, 300 posts a night.
- Its scorer drops TPBs, annuals and other variants unless accepted, and once took same-named
  spin-offs (Ultimate Spider-Man – Infinity Comic #17 and Incursion #3 for Ultimate Spider-Man
  2000).
- SABnzbd refuses a host name it doesn't know ("Hostname verification failed"): its own hostname,
  `sabnzbd`, is admitted at its first start; the door's name is the agent's step above. A rebuilt
  config needs that step again.
