# clu

- **Purpose:** Western comics, in one stack:
  - **CLU** (Comic Library Utilities) follows Ali's series (Metron) and finds their missing issues on
    Usenet (NZBGeek, downloaded by SABnzbd), then GetComics, whose search runs on a local index of
    GetComics' sitemap and scores every result against the wanted issue (with Download Packs on,
    the pack holding a missing issue is taken once and the rest of its range skipped). It unpacks,
    renames and files what it gets into series folders in its library, and has a pull list, bulk
    CBR→CBZ, a CBZ editor and ComicInfo tools. It tags from Metron and ComicVine, ComicVine first
    from a local copy of its database.
  - **SABnzbd** downloads CLU's NZBs from Easynews.
  - **JDownloader 2** is for Ali's own picks (a GetComics pack, a file-host link): it downloads
    through his Premiumize into CLU's downloads, and CLU processes and files the result.

  Manga stays in Uchiyomi: CLU tags manga but has no manga sources, and its scorer rejects
  volume-numbered releases (2026-10-30).
- **URL:** through caddy-apps, inside and over Tailscale, not public: https://clu.aliammar.net (→
  `clu:5577` on `door-clu`), https://sabnzbd.aliammar.net (→ `sabnzbd:8080` on the `dmz` macvlan),
  https://jdownloader.aliammar.net (→ `jdownloader:5800` on `door-jdownloader`: its desktop).
- **Auth mode:** forward, all three: the apps' Authelia, group `admins`, a password (`one_factor`).
  Their own logins stay off (CLU single-user has none): whoever passes Authelia runs them.
- **Network:**
  - CLU: `door-clu` (internal, with caddy-apps alone, from `hosts/docker-dmz`), the stack's `egress`
    (GetComics, MEGA, Pixeldrain, Metron, NZBGeek, ComicVine) and `backend` (`http://sabnzbd:8080`).
  - SABnzbd: on the `dmz` macvlan at 10.10.100.66, in OPNsense's `ROLE_USENET_CLIENTS` (rule 820:
    usenet ports 119/563), so it alone leaves on the usenet ports (`stacks/README.md` →
    Networks); and on the internal `backend`. caddy-apps reaches it on the macvlan by name, and it
    shows its pages to that address only: `local_ranges` 10.10.100.35, `inet_exposure` 3 (from
    anywhere else, its API with its key and nothing more), `verify_xff_header` 0 (the client in
    `X-Forwarded-For` is Ali's, not the door's). Easynews: `news.us.easynews.com`, port 119, no SSL;
    its US hosts, not its EU ones (0.25 MB/s from here against 17–25 MB/s).
    Ali's three block or fill accounts, each on another backbone than Easynews (Omicron), at
    priority 1, so SABnzbd asks them only for articles Easynews lacks: Thundernews
    (UsenetExpress, `news.thundernews.com`), Bulknews (Abavia, `news.bulknews.eu`) and Blocknews
    (NetNews, `eunews.blocknews.net`), all on 563 with SSL. They rescue articles a backbone has
    lost, not a post that was damaged when uploaded (malformed everywhere): that needs a repost.
  - JDownloader: `door-jdownloader` and `egress` (file hosts, Premiumize, its own updates).
- **Data:**
  - `/opt/appdata/clu/config` → CLU's `/config`: its database (settings, library index, wanted list,
    the Metron, ComicVine and NZBGeek keys) and its own backups of it (backup class: data);
  - `/opt/appdata/clu/sabnzbd` → SABnzbd's `/config`: its settings with Easynews' login and its API
    key, queue and history (data); `logs` (cache: `stacks/dmz/backup/excludes.txt`);
  - `/opt/appdata/clu/jdownloader` → JDownloader's `/config`: its settings with Premiumize's login,
    and the JDownloader it keeps updated (data); `logs` and `tmp` (cache);
  - on the host's ext4, outside `/opt/appdata`'s snapshots and the backup (`hosts/docker-dmz` makes
    them, `99:100`): `/var/cache/clu/thumbnails` → `/cache` (covers); `/var/cache/clu/comicvine` →
    `/comicvine` (`localcv.db`, ComicVine's data as one SQLite file, 3.2 GB, which CLU downloads
    from a public mirror every two weeks; a refresh holds about 7 GB for a few minutes: the old file,
    the zip and the new one. The mirror answers 404 since some time in November or December 2026, so
    the copy is 2026-10-30's); `/var/cache/clu/downloads` →
    CLU's `/downloads` (`temp/`, where downloads arrive, and `processed/`, before filing), its
    `temp/` also JDownloader's `/output`; `/var/cache/sabnzbd` → SABnzbd's `/downloads`; and
    `/var/cache/sabnzbd/clu` → `/usenet` in both CLU and SABnzbd: SABnzbd's `clu` category, where
    finished jobs wait for CLU (CLU looks for a job at the path SABnzbd reports, so the path is the
    same in both);
  - CLU's library `/data` = Unraid's `Books/Comics/clu` (`hosts/docker-dmz`: `/mnt/storage`), as
    `<publisher>/<series>/`. Files land there as `99:100` (Unraid's `nobody:users`, all_squash),
    the user CLU runs as (`PUID`/`PGID`).
- **Secrets:** none in git. Ali's Metron account, ComicVine and NZBGeek keys live in CLU's database,
  his Easynews, Thundernews, Bulknews and Blocknews logins in SABnzbd's settings, his Premiumize login in JDownloader's; SABnzbd's API key
  in SABnzbd's settings and CLU's database.
- **Setup:**
  - Ali: CLU → Settings → Metadata providers: Metron (its Wanted list, pull list and subscriptions
    need it) and the ComicVine key; → Download & API → Indexers: NZBGeek
    (`https://api.nzbgeek.info`, his API key). SABnzbd's wizard: the Easynews login; → Config →
    Servers: the three fill servers as above, with their logins. JDownloader →
    Settings → Account Manager → premiumize.me: the customer ID and API key.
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
    `DC Comics/Watchmen (1986)`. That one through `core.settings.set_setting` in the container and a
    restart: its Settings page saves every field at once, so a partial save resets the rest. WATCH
    `/downloads/temp` and TARGET `/downloads/processed`, saved (`POST /api/config/folder-paths`):
    unsaved, its monitor used them as defaults, but its path guard refused `processed/`, so no CBR
    was converted.
  - The agent, in SABnzbd: through its API, `sabnzbd.aliammar.net` in `host_whitelist`, folders
    `/downloads/incomplete` and `/downloads/complete`, the category `clu` → `/usenet`,
    `verify_xff_header` 0, the Easynews server above with 20 connections and 5 articles per request;
    in `sabnzbd.ini` while it's stopped (its API refuses these two), `local_ranges =
    10.10.100.35/32,` and `inet_exposure = 3`.
  - The agent, in JDownloader, after its first start and while it's stopped: archive extraction off
    (`cfg/org.jdownloader.extensions.extraction.ExtractionExtension.json`: `"enabled": false`), so
    CLU alone unpacks what lands in its `temp/`.
- **Patches:** `patches/apply.py` fixes eighteen things in CLU v7.0 at each start, before CLU's
  entrypoint (its `clu-patch:` lines in the log):
  - a Usenet download is filed once `temp/` empties, as a direct download is (CLU never filed one);
    a failed download's leftover there (`.part`, `.crdownload`) doesn't count, until CLU's hourly
    orphan cleanup removes it;
  - an issue with no on-sale date counts as out by its cover date (Metron lacks on-sale dates for
    many older issues, Watchmen #2–#12 among them, and CLU never searched for those);
  - among results with the same score the bigger post wins (CLU took the first: Watchmen #1 came as
    a 29 MB, 1280×1968 copy where a 90 MB, 1988×3056 one scored the same);
  - a filed issue is named from CLU's record of its series, the series' start year (CLU kept the
    release's year whenever it fetched no metadata, which it skips for a release that arrives
    tagged: Watchmen #5–#12 came as `(1987)`);
  - a hyphen is a space when a release's series name is matched (CLU scored Zone-Empire's digital
    "All-Star Superman" 0 against Metron's "All Star Superman" and took 2006 scans at 1280×1967);
  - when SABnzbd fails a post (articles missing or damaged), CLU grabs the next-best accepted post for the
    issue, until one completes or none is left, and never takes a failed post again (kept, as title
    and size, in `/config/skynet_failed_posts.json`); and a trailing "REPOST" no longer lowers a
    post's score (CLU stopped at a failed post for All Star Superman #1 and #4, while complete
    reposts at 1920×2951 scored 30);
  - a series' search aliases (its page → Search aliases) are searched on Usenet too, not only
    used to score (Metron's "TMNT: The Last Ronin" is posted as "Teenage Mutant Ninja Turtles -
    The Last Ronin": under the short name CLU found nothing for #2–#5, and took #1's Director's
    Cut, the one post named "TMNT");
  - filing waits (at most 10 minutes) while a CBR that just arrived in `processed/`, or a
    conversion's `.temp_` folder, is fresh: CLU converts after moving a download there, and
    filing that ran mid-conversion filed The Last Ronin #1 as its CBR and orphaned the CBZ;
  - a series' search aliases are filled from the local ComicVine copy, on subscribing and before
    the scheduled search (or a check of the series) first searches it: its volume's name when it
    differs from Metron's, and its aliases (ComicVine lists "Teenage Mutant Ninja Turtles: The
    Last Ronin" for Metron's "TMNT: The Last Ronin"). They show, and can be edited, on the series
    page; each name is offered once (kept in `/config/skynet_offered_aliases.json`), so one
    deleted there stays deleted;
  - an issue's search window searches and scores Usenet under the series' aliases too, as the
    scheduled search does (it searched "TMNT: The Last Ronin" alone and listed nothing posted
    under the long name, where a check of the series grabbed all five);
  - a format keyword (TPB, one-shot, omnibus, ...) counts only as a whole word in the
    collected-edition check, as CLU's title parser reads it: the "os" of one-shot inside "Lost
    Years" took 30 points off every post of The Last Ronin - The Lost Years, so CLU rejected the
    Usenet copies and fell back to GetComics, where three of the five downloads failed;
  - the scheduled search dates an issue by its cover year, the year posts carry: CLU used the
    on-sale year and took 30 points off any other, so an issue on sale in October to December was
    rejected (Ultimate Spider-Man (2000) #15: on sale 2001-11, cover 2002-01, posted as "(2002)");
  - a scene-style post name (`Absolute.Batman.001.2024.Webrip…`, `Ultimate.Spider-Man.064-000`)
    is read with spaces before scoring; a decimal issue (`001.5`) keeps its dot. CLU matched none;
  - a download that failed outright (every mirror dead or rate-limited, every post broken) leaves
    its issue to the next scheduled search: CLU held every queued issue off for seven days (The Lost
    Years #3–#5, failed at GetComics on 11-02, would have waited until 11-09). One that completed but
    wasn't filed is still held, CLU's guard against fetching it again every night;
  - another edition of an issue (a director's cut, a preview, a `digital-mobile` or DC W.I.P.
    reformat, a noir or facsimile edition) isn't the issue, unless the series is that edition: with
    the regular post absent CLU took The Last Ronin #1's Director's Cut and a preview of Absolute
    Batman #1;
  - a number later in a post's name isn't its issue when the issue slot (the number right after
    the series) holds another: "Mister Miracle 003 (2017) (2 covers)" read as #2 by its "2 covers",
    so CLU accepted #1 and #3–#10 for Mister Miracle (2017) #2 and took #3, the biggest;
  - a half issue is one number however it's written (Metron's "½", a download's "000.5", "1/2"):
    filing compared "½" with ".5" and never matched, so Ultimate Spider-Man (2000) #½ sat in
    `processed/`. A file named with "½" still counts, and a filed half issue is named `#000.5`,
    which sorts before #1 (CLU's own padding wrote `#00½`);
  - a read-only route, `GET /api/skynet/issue-dates`, lists each filed issue's file with Metron's
    cover date and the day it went on sale: an issue's ComicInfo holds only the cover month, and
    no route of CLU's gives the day. comics-tools' `comics/dates` sets Komga's release dates from it.

  A fix whose text CLU's code no longer has (after an update) is left out with a `clu-patch:` line,
  and that whole file runs as shipped, so one moved line in `usenet.py` drops its ten fixes. The test
  fails on that, in CI too, so an update merges only once `apply.py` fits it. On a CLU update or a
  change to `apply.py`: read those lines, drop each fix CLU now has, and run `patches/test/run.sh`
  (from ops). It runs CLU's matcher, patched, on
  `test/posts.json`: 517 real posts for 15 issues that tripped it, each labelled. It should still
  print 15/15 issues found, 15/15 best copy, 0 wrong picks, 44/49 right posts recognised, 0 wrong
  posts accepted, and 0/15 wrong grabs with the right post absent. Then CLU's filing match on file
  names like the ones that stuck (`test/filing.py`): "filing: 14/14 right".
- **Upstream:** [CLU](https://github.com/allaboutduncan/clu-comics) · [docs](https://clucomics.org) ·
  [SABnzbd](https://sabnzbd.org/wiki/) ·
  [JDownloader 2 image](https://github.com/jlesage/docker-jdownloader-2)

**Gotchas**
- CLU's entrypoint runs CLU as root (its *Container user* notice) when `/downloads/temp`,
  `/downloads/processed`, `/data` or `/cache` isn't writable by `PUID:PGID`, and makes a missing
  `temp/` or `processed/` as root itself: the host makes both as `99:100` first (`hosts/docker-dmz`).
- It files once a finished download has emptied its `temp/` (a Usenet one through the patch); a
  straggler waits in `processed/` until the next one, or `POST /api/scan-downloads`. It files only
  issues it still wants: a better copy of an issue it has (a digital release for a scan) stays in
  `processed/` until moved into the series folder by hand.
- An issue's Edit window unpacks it in place, as `<name>.zip` and `<name>_folder`; only Save packs
  it back, and closing the window leaves it unpacked. The comics agent's patrol puts an issue left
  so for a day back as it was (`comics/unpacked`: CLU's rename back to `.cbz`, the unpacked pages to
  its trash). Re-packing a CBZ whose pages sit in one subfolder can stop half-way with no error
  logged, leaving the same pair: grab another copy instead.
- A series page's "check for missing issues" is a real search and download, not a count.
- It names a download in `temp/` from the release's name, where `{volume_year}` can only be the year
  in that name (the cover year: `Watchmen (1987) #005`); the patch renames it at filing
  (`Watchmen (1986) #005`). A release's own ComicInfo may carry ComicVine's series id as its
  `Volume` (Marika-Empire's Watchmen: 3622), which CLU's rename from metadata would read as a year.
- With its GetComics index empty, its searches go live, several variants an issue: GetComics
  answered 429 (too many requests) 213 times in 20 minutes on 2026-10-30. Usenet first keeps that
  down; the index fills for followed series, 300 posts a night.
- Its scorer drops TPBs, annuals and other variants unless accepted, and once took same-named
  spin-offs (Ultimate Spider-Man – Infinity Comic #17 and Incursion #3 for Ultimate Spider-Man
  2000).
- SABnzbd refuses a host name it doesn't know ("Hostname verification failed"): its own hostname,
  `sabnzbd`, is admitted at its first start; the door's name is the agent's step above. A rebuilt
  config needs that step again.
- JDownloader's settings file, written before its first start, makes the image's setup fail; written
  while it runs, JDownloader overwrites it when it exits.
